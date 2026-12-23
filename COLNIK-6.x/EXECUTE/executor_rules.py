# executor_rules.py – bezpečnostné pravidlá pre EXECUTE modul

SAFE_ACTIONS = {
    'DUPLICATE_FOUND',
    "READ",
    "WRITE",
    "MOVE",
    "NAVIGATE",
    "OPEN_APP",
    "OPTIMIZE_RAM",
    "OPTIMIZE_CPU",
    "CLEAN_DISK",
    "REPORT_DUPLICATE",
    "ARCHIVE_DUPLICATE",
    "CLASSIFY"
}

DANGEROUS_ACTIONS = {
    "DELETE",
    "SYSTEM_CHANGE",
    "EXECUTE_SYSTEM",
    "SHUTDOWN",
    "RESTART"
}


def is_action_safe(action: str) -> bool:
    return isinstance(action, str) and action in SAFE_ACTIONS and action not in DANGEROUS_ACTIONS
