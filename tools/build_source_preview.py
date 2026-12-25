"""Build the named public Source Preview ZIP from a reviewed clean checkout.

Usage: python -B tools/build_source_preview.py --output-dir <outside-checkout>
No live install, local private data or untracked files are copied.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "SIRIUS-LOCAL-AI-BETA-v6.3.0-Windows-Source-Preview"
DENIED = {".git", "private-data", "heldout-private-data", "backups", "__pycache__", ".venv", "vault", "ipc_data", "exports", "cookbook-test-data"}
BAD_SUFFIX = {".pyc", ".pyo", ".log", ".bak", ".jsonl", ".claim"}
BAD_NAMES = {"recipes.json", "gama-bridge.json", "professor_relationship_proposals.json", "envoy_quarantine.json", "responses.json", "confirm.json", "proposals.json"}
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1,10)), *(f"LPT{i}" for i in range(1,10))}

def validate_name(rel):
    q = PurePosixPath(rel)
    if q.is_absolute() or str(q) != rel or not q.parts:
        raise ValueError(f"Unsafe manifest path: {rel}")
    for part in q.parts:
        if part in {".", ".."} or part.endswith((".", " ")) or any(c in part for c in '<>:"|?*\\\\') or part.split(".")[0].upper() in RESERVED or (part.casefold() in DENIED and rel != "COLNIK-6.x/exports/__init__.py"):
            raise ValueError(f"Unsafe path component: {rel}")
    if q.suffix.casefold() in BAD_SUFFIX or q.name.casefold() in BAD_NAMES:
        raise ValueError(f"Operational data not permitted: {rel}")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def build(output):
    output = output.resolve()
    if output.is_relative_to(ROOT):
        raise ValueError("Output directory must be outside the source checkout")
    tracked = set(subprocess.check_output(["git","-C",str(ROOT),"ls-files","-z"]).decode("utf-8").split("\0"))
    manifest_bytes = (ROOT / "MANIFEST-SHA256.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    if "MANIFEST-SHA256.json" in manifest:
        raise ValueError("Manifest cannot hash itself")
    entries = {}
    seen = set()
    for rel, expected in sorted(manifest.items()):
        validate_name(rel)
        if rel.casefold() in seen:
            raise ValueError(f"Case-insensitive duplicate: {rel}")
        seen.add(rel.casefold())
        if rel not in tracked:
            raise ValueError(f"Not tracked by Git: {rel}")
        path = ROOT / rel
        if not path.resolve().is_relative_to(ROOT) or path.is_symlink() or not path.is_file():
            raise ValueError(f"Invalid source file: {rel}")
        data = path.read_bytes()
        if rel == "COLNIK-6.x/exports/__init__.py" and data:
            raise ValueError("Export package marker must be empty")
        if digest(data) != expected:
            raise ValueError(f"SHA-256 mismatch: {rel}")
        entries[rel] = data
    for required in ("SPUSTIT-SIRIUS.cmd", "PRECITAJ-MA.txt", "autosave_kg.json", "autosave_kg_en.json", "LICENSE", "docs/RELEASE-v6.3.0.md"):
        if required not in entries:
            raise ValueError(f"Missing package requirement: {required}")
    entries["MANIFEST-SHA256.json"] = manifest_bytes
    output.mkdir(parents=True, exist_ok=True)
    asset = output / f"{NAME}.zip"
    checksum = output / f"{NAME}.zip.sha256"
    # Refuse to replace an existing release artifact.
    if asset.exists() or checksum.exists():
        raise FileExistsError("Output already exists; choose a fresh directory")
    with zipfile.ZipFile(asset, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel, data in sorted(entries.items()):
            info = zipfile.ZipInfo(NAME + "/" + rel, (2026,12,25,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(asset) as z:
        if z.testzip() is not None or len(z.namelist()) != len(entries):
            raise ValueError("Invalid archive")
        for rel, data in entries.items():
            if z.read(NAME + "/" + rel) != data:
                raise ValueError(f"Archive mismatch: {rel}")
    sha = digest(asset.read_bytes())
    checksum.write_bytes(f"{sha}  {asset.name}\n".encode("ascii"))
    print(f"{len(entries)} files, {asset.stat().st_size} bytes, SHA-256 {sha}")
    print(asset)
    return asset

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    build(parser.parse_args().output_dir)
