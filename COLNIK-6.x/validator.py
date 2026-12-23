# validator.py – kompatibilná validácia requestov z AUTONOMY 6.x

# Autonómia posiela rôzne typy requestov:
# - TRIAGE_FOLDER (MOVE, CLASSIFY)
# - DUPLICATE_FILE (REPORT_DUPLICATE, ARCHIVE_DUPLICATE)
# - NAVIGATION_TASK (OPEN)
# - SYSTEM_CHANGE
# - MOVE (archivácia, presun)
# Preto validator NESMIE blokovať tieto akcie.

from approval_policy import valid_id

REQUIRED_FIELDS = ["request_id", "action", "origin"]


def validate_request(req):
    errors = []

    # === Povinné polia (ale target NIE JE povinný pri MOVE, ARCHIVE, REPORT) ===
    for field in REQUIRED_FIELDS:
        if field not in req:
            errors.append(f"missing_field:{field}")

    if not valid_id(req.get("request_id")):
        errors.append("invalid_request_id")

    action = req.get("action")
    payload = req.get("payload", {})
    if not isinstance(payload, dict):
        return errors + ['invalid_payload']

    # === Povolené akcie v SIRIUS 6.x ===
    ALLOWED_ACTIONS = [
        "MOVE",
        "NAVIGATE",
        "OPEN",
        "OPEN_APP",
        "SYSTEM_CHANGE",
        "DELETE",
        "EXECUTE",
        "READ",
        "WRITE",
        "CLASSIFY",
        "REPORT_DUPLICATE",
        "ARCHIVE_DUPLICATE"
    ]

    if action not in ALLOWED_ACTIONS:
        errors.append(f"unknown_action:{action}")

    # === MOVE validácia (ale NEBLOKUJEME triage MOVE) ===
    if action == 'MOVE':
        source = payload.get('source_file')
        files = payload.get('files')
        if files is None:
            files = [source]
        if not isinstance(files, list) or not files or any(not isinstance(f, str) or not f.strip() for f in files):
            errors.append('MOVE_missing_files')
        elif source is not None and files != [source]:
            errors.append('MOVE_conflicting_source')
        destination = payload.get('destination')
        if not isinstance(destination, str) or not destination.strip():
            errors.append('MOVE_missing_destination')

    if action in ["NAVIGATE", "OPEN"]:
        # target môže byť explorer.exe, control.exe, ms-settings:
        if not req.get("target"):
            errors.append("NAVIGATE_missing_target")

    if action == "OPEN_APP":
        from app_launch_policy import validate_launch_params
        if (req.get("origin") != "USER" or req.get("requires_confirmation") is not True
                or type(req.get("ttl")) not in (int, float) or not 0 < req["ttl"] <= 120
                or "target" in payload
                or not validate_launch_params(dict(payload, target=req.get("target")))):
            errors.append("OPEN_APP_invalid_catalogue_scope")

    # === SYSTEM_CHANGE ===
    # autonómia posiela SYSTEM_CHANGE bez targetu, preto target NIE JE povinný
    # nič neblokujeme

    # === DUPLICITY ===
    # duplicity môžu mať payload.files, payload.hash, payload.category
    # nič neblokujeme

    return errors
