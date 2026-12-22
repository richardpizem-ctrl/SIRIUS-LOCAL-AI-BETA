"""Resolve a single-file MOVE from the local proposal queue."""
import hashlib
import json
from pathlib import Path


def _matches(proposal, request_id):
    return isinstance(proposal, dict) and request_id in (
        proposal.get("proposal_id"), proposal.get("request_id")
    )


def _digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _claim_path(colnik, request_id):
    key = hashlib.sha256(request_id.encode("utf-8")).hexdigest()
    return Path(colnik.responses_path).parent / "move_decisions" / (key + ".json")


def _claimed(colnik, proposal):
    if not isinstance(proposal, dict) or proposal.get("action") != "MOVE":
        return False
    ids = (proposal.get("proposal_id"), proposal.get("request_id"))
    return any(isinstance(value, str) and _claim_path(colnik, value).is_file() for value in ids)


def visible_proposals(colnik, proposals):
    if not isinstance(proposals, list):
        return []
    return [proposal for proposal in proposals if not _claimed(colnik, proposal)]


def resolve_move(colnik, window, proposal_file, choice, language):
    if not isinstance(choice, dict):
        return {"success": False, "message": "Invalid proposal decision."}
    request_id = choice.get("request_id")
    decision = choice.get("decision")
    if not isinstance(request_id, str) or not request_id.strip():
        return {"success": False, "message": "Missing proposal ID."}
    if decision not in ("APPROVE", "REJECT"):
        return {"success": False, "message": "Invalid decision."}
    if proposal_file is None:
        return {"success": False, "message": "Proposal queue unavailable."}

    english = language.startswith("EN")

    def result(success, sk, en):
        return {"success": success, "request_id": request_id, "message": en if english else sk}

    def load():
        data = json.loads(Path(proposal_file).read_text(encoding="utf-8-sig"))
        proposals = data.get("proposals") if isinstance(data, dict) else data
        if not isinstance(proposals, list):
            raise ValueError("Invalid proposal queue.")
        return [item for item in proposals if _matches(item, request_id)]

    try:
        matches = load()
        if len(matches) != 1:
            return result(False, "Navrh chyba alebo jeho ID nie je jedinecne.", "Proposal missing or ID is ambiguous.")
        proposal = matches[0]
        if proposal.get("action") != "MOVE":
            return None  # Existing non-MOVE panel handler.
        if _claimed(colnik, proposal):
            return result(False, "Navrh uz bol spracovany.", "Proposal already processed.")
        canonical_id = proposal.get("request_id") or request_id
        if not isinstance(canonical_id, str) or not canonical_id.strip():
            return result(False, "Neplatne ID navrhu.", "Invalid proposal ID.")
        claim = _claim_path(colnik, canonical_id)

        def record():
            claim.parent.mkdir(parents=True, exist_ok=True)
            with claim.open("x", encoding="utf-8") as stream:
                json.dump({"request_id": canonical_id, "decision": decision}, stream)

        if decision == "REJECT":
            record()
            return result(True, "Presun zamietnuty.", "Move rejected.")

        request = dict(proposal, request_id=canonical_id)
        pending = colnik.process(request)
        if pending.get("status") != "WAITING_CONFIRMATION":
            return result(False, "COLNIK navrh zamietol.", "COLNIK denied the proposal.")
        params = pending["params"]
        files = params["files"]
        expected_hash = params.get("file_hash")
        if len(files) != 1 or not isinstance(expected_hash, str) or len(expected_hash) != 64:
            return result(False, "Vyzdaduje sa jeden subor a jeho SHA-256.", "One file and its SHA-256 are required.")
        source = Path(files[0])
        destination = Path(params["destination"])
        if not source.is_absolute() or not destination.is_absolute():
            return result(False, "Vyzdaduju sa uplne cesty.", "Absolute paths are required.")
        source = source.resolve(strict=True)
        destination = destination.resolve(strict=True)
        target = destination / source.name
        if not source.is_file() or not destination.is_dir() or target.exists() or target.is_symlink():
            return result(False, "Zdroj alebo ciel presunu je neplatny.", "Invalid move source or destination.")
        if _digest(source) != expected_hash.lower():
            return result(False, "Zdrojovy subor sa zmenil.", "Source file has changed.")

        # Bind the actual canonical paths displayed in the native dialog.
        scoped_request = dict(request, target=str(source), payload=dict(request["payload"],
                              files=[str(source)], source_file=str(source), destination=str(destination)))
        offer = colnik.begin_confirmation(scoped_request)
        if offer.get("status") != "WAITING_CONFIRMATION":
            return result(False, "COLNIK navrh zamietol.", "COLNIK denied the proposal.")
        approval_id = offer["approval_id"]
        title = "Confirm file move" if english else "Potvrdit presun suboru"
        message = f"{source}\n\n-> {target}"
        if window is None or window.create_confirmation_dialog(title, message) is not True:
            colnik.finish_confirmation(scoped_request, approval_id, False)
            return result(False, "Presun zruseny.", "Move cancelled.")
        if load() != matches or _digest(source) != expected_hash.lower() or target.exists() or target.is_symlink():
            colnik.finish_confirmation(scoped_request, approval_id, False)
            return result(False, "Navrh alebo subor sa zmenil.", "The proposal or file has changed.")
        approved = colnik.finish_confirmation(scoped_request, approval_id, True)
        if approved.get("status") != "APPROVED":
            return result(False, "COLNIK navrh zamietol.", "COLNIK denied the proposal.")

        record()
        execution = colnik.executor.execute(approved)
        if (execution.get("status") in ("DENIED", "ERROR", "SKIPPED")
                or source.exists() or not target.is_file()
                or _digest(target) != expected_hash.lower()):
            return result(False, "Presun zlyhal. Skontroluj zdroj a ciel.", "Move failed. Check the source and destination.")
        return result(True, f"Subor presunuty do {target}.", f"File moved to {target}.")
    except Exception as error:
        print(f"[MOVE] {type(error).__name__}: {error}")
        return result(False, "Presun sa nepodarilo potvrdit alebo vykonat.", "The move could not be confirmed or completed.")
