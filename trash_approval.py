"""Native confirmation and a scoped executor for files in the SIRIUS Trash."""
import errno
import hashlib
from shutil import copyfile
import json
import os
import stat
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from uuid import uuid4


def item_in_trash(path, root):
    path = Path(path)
    if (not path.is_absolute() or ":" in path.name or path.is_reserved()
            or path.parent.resolve(strict=True) != root.resolve(strict=True)):
        raise ValueError("Subor musi byt priamo v kosi SIRIUS.")
    source = path.parent.resolve(strict=True) / path.name
    return source, checked_item(source)


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def write_manifest(path, data):
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
            temporary = Path(out.name)
            json.dump(data, out, ensure_ascii=False, indent=2)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def restore_file(source, destination, expected_hash):
    try:
        os.rename(source, destination)
        return
    except OSError as error:
        if error.errno != errno.EXDEV and getattr(error, 'winerror', None) != 17:
            raise

    temporary = None
    try:
        original = source.stat()
        with NamedTemporaryFile(dir=destination.parent, prefix='.sirius-restore-', delete=False) as stream:
            temporary = Path(stream.name)
        copyfile(source, temporary)
        os.utime(temporary, ns=(original.st_atime_ns, original.st_mtime_ns))
        if file_hash(temporary) != expected_hash or file_hash(source) != expected_hash:
            raise ValueError('Kontrola obsahu pri obnoveni medzi diskami zlyhala.')
        os.rename(temporary, destination)
        try:
            if file_hash(source) != expected_hash:
                raise ValueError('Zdrojovy subor sa zmenil.')
            source.unlink()
        except (OSError, ValueError) as error:
            raise ValueError('Overena kopia je v cieli. Zdroj v kosi sa nepodarilo odstranit.') from error
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def checked_item(path):
    info = path.lstat()
    if (stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or path.resolve(strict=True) != path):
        raise ValueError("Odkazy a presmerovane priecinky nie su podporovane.")
    if stat.S_ISDIR(info.st_mode):
        return "directory"
    if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
        return "file"
    raise ValueError("Nepodporovany typ polozky v kosi.")


def tree_snapshot(root):
    entries = {}
    stack = [root]
    while stack:
        parent = stack.pop()
        if checked_item(parent) != "directory":
            raise ValueError("Priecinok sa zmenil.")
        for path in parent.iterdir():
            kind = checked_item(path)
            key = path.relative_to(root).as_posix()
            if kind == "directory":
                entries[key] = None
                stack.append(path)
            else:
                entries[key] = file_hash(path)
    return entries


def item_hash(source, kind):
    if kind == "file":
        return file_hash(source)
    data = json.dumps(tree_snapshot(source), sort_keys=True).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def remove_directory(root, entries):
    for name, expected in sorted(entries.items(), key=lambda entry: entry[0].count("/"), reverse=True):
        path = root / name
        kind = checked_item(path)
        if expected is None and kind == "directory":
            path.rmdir()
        elif expected is not None and kind == "file" and file_hash(path) == expected:
            path.unlink()
        else:
            raise ValueError("Obsah priecinka sa zmenil.")
    if checked_item(root) != "directory":
        raise ValueError("Priecinok sa zmenil.")
    root.rmdir()


def restore_directory(source, destination, expected_hash):
    try:
        os.rename(source, destination)
        return
    except OSError as error:
        if error.errno != errno.EXDEV and getattr(error, "winerror", None) != 17:
            raise

    entries = tree_snapshot(source)
    with TemporaryDirectory(dir=destination.parent, prefix=".sirius-restore-") as temporary:
        staging = Path(temporary).resolve() / "folder"
        staging.mkdir()
        for name, expected in sorted(entries.items(), key=lambda entry: entry[0].count("/")):
            origin, target = source / name, staging / name
            kind = checked_item(origin)
            if expected is None and kind == "directory":
                target.mkdir()
            elif expected is not None and kind == "file":
                copyfile(origin, target)
            else:
                raise ValueError("Obsah priecinka sa zmenil.")
        if item_hash(staging, "directory") != expected_hash or item_hash(source, "directory") != expected_hash:
            raise ValueError("Kontrola obsahu kopie priecinka zlyhala.")
        os.rename(staging, destination)
    try:
        remove_directory(source, entries)
    except (OSError, ValueError) as error:
        raise ValueError("Overena kopia je v cieli. Odstranenie priecinka z kosa zlyhalo.") from error


def execute_confirmed_file(decision, root):
    if decision.get("status") != "APPROVED" or decision.get("action") not in ("MOVE", "DELETE"):
        raise ValueError("Akcia kosa nema schvalenie.")
    params = decision["params"]
    source, kind = item_in_trash(params["source_file"], root)
    expected = params["file_hash"]
    if kind != params.get("trash_kind", "file") or item_hash(source, kind) != expected:
        raise ValueError("Obsah polozky v kosi sa zmenil.")
    if decision["action"] == "DELETE":
        if kind == "directory":
            entries = tree_snapshot(source)
            data = json.dumps(entries, sort_keys=True).encode("utf-8")
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("Obsah priecinka sa zmenil.")
            remove_directory(source, entries)
        else:
            source.unlink()
        return
    destination = Path(params["restore_path"])
    if not destination.is_absolute() or destination.name in ("", ".", "..") or ":" in destination.name or destination.is_reserved():
        raise ValueError("Neplatna cesta obnovenia.")
    parent = destination.parent.resolve(strict=True)
    destination = parent / destination.name
    if parent.is_relative_to(root.resolve(strict=True)):
        raise ValueError("Ciel obnovenia musi byt mimo kosa.")
    if os.name != "nt":
        raise ValueError("Obnovenie je pripravene pre Windows.")
    # Windows rename fails if the exact destination exists or is on another volume.
    if kind == "directory":
        restore_directory(source, destination, expected)
    else:
        restore_file(source, destination, expected)


def handle_trash_file(colnik, window, trash_dir, manifest_file, item_key, command, language):
    english = language.startswith("EN")
    result = {"request_id": str(uuid4()), "success": False, "action": command, "item": item_key}
    manifest_path = Path(manifest_file)
    root = Path(trash_dir)

    def read_manifest():
        data = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("Neplatny manifest kosa.")
        return data

    try:
        if not isinstance(item_key, str) or command not in ("KEEP", "DELETE"):
            raise ValueError("Neplatna poziadavka na kos.")
        manifest = read_manifest()
        info = manifest.get(item_key)
        if not isinstance(info, dict):
            raise ValueError("Polozka sa v kosi nenasla.")
        source, kind = item_in_trash(info["trash_path"], root)
        expected = item_hash(source, kind)
        payload = {"source_file": str(source), "file_hash": expected, "trash_kind": kind}
        action = "DELETE"
        message = str(source)
        if command == "KEEP":
            action = "MOVE"
            restore = Path(info["original_path"])
            if not restore.is_absolute() or restore.name in ("", ".", "..") or ":" in restore.name or restore.is_reserved():
                raise ValueError("Neplatna cesta obnovenia.")
            parent = restore.parent.resolve(strict=True)
            restore = parent / restore.name
            if parent.is_relative_to(root.resolve(strict=True)):
                raise ValueError("Ciel obnovenia musi byt mimo kosa.")
            if os.path.lexists(restore):
                raise ValueError("Na povodnej ceste uz existuje polozka.")
            payload.update(destination=str(parent), restore_path=str(restore))
            message = f"{source}\n\n{restore}"
        request = dict(request_id=result["request_id"], origin="USER", action=action,
                       target=str(source), requires_confirmation=True, payload=payload)
        pending = colnik.begin_confirmation(request, route="trash")
        if pending.get("status") != "WAITING_CONFIRMATION":
            raise ValueError("Colnik zamietol akciu kosa.")
        approval_id = pending["approval_id"]
        title = (("Restore file" if english else "Obnovit subor") if command == "KEEP"
                 else ("Permanently delete file" if english else "Natrvalo zmazat subor"))
        if kind == "directory":
            title = (("Restore folder" if english else "Obnovit priecinok") if command == "KEEP"
                     else ("Permanently delete folder" if english else "Natrvalo zmazat priecinok"))
        if window is None or window.create_confirmation_dialog(title, message) is not True:
            colnik.finish_confirmation(request, approval_id, False)
            result["message"] = "Cancelled." if english else "Zrusene."
            return result
        manifest = read_manifest()
        if manifest.get(item_key) != info:
            colnik.finish_confirmation(request, approval_id, False)
            raise ValueError("Polozka kosa sa medzicasom zmenila.")
        approved = colnik.finish_confirmation(request, approval_id, True)
        if approved.get("status") != "APPROVED":
            raise ValueError("Colnik zamietol akciu kosa.")
        colnik.executor.execute_trash_file(approved, root)
        del manifest[item_key]
        try:
            write_manifest(manifest_path, manifest)
        except OSError as error:
            print(f"[TRASH] Operation completed but manifest update failed: {error}")
            result["message"] = ("File operation completed. Trash list update failed." if english
                                 else "Akcia so suborom prebehla. Aktualizacia zoznamu kosa zlyhala.")
            return result
        result.update(success=True, message="Completed." if english else "Hotovo.")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"[TRASH] {error}")
        result["message"] = "Trash action failed. See the console." if english else str(error)
    return result
