"""Native action proposal policy. No external dependencies."""
from datetime import datetime, timezone
import math
import time
import json

# Labels identify proposal classes; never treat an origin string as authentication.
# Only the trusted native confirmation route can mint an execution approval.
USER_ACTIONS = frozenset({"READ", "WRITE", "MOVE", "DELETE", "EXECUTE", "SYSTEM_CHANGE",
                          "NAVIGATE", "OPEN", "OPEN_APP", "CLASSIFY", "REPORT_DUPLICATE", "ARCHIVE_DUPLICATE"})
AUTONOMY_ACTIONS = frozenset({"MOVE", "NAVIGATE", "OPEN", "CLASSIFY", "REPORT_DUPLICATE",
                              "ARCHIVE_DUPLICATE"})
MODULE_ACTIONS = {"USER": USER_ACTIONS, "AUTONOMY": AUTONOMY_ACTIONS,
                  "PROFESSOR": frozenset(), "ENVOY": frozenset()}

def origin_allowed(origin, action):
    return (isinstance(origin, str) and isinstance(action, str)
            and action in MODULE_ACTIONS.get(origin, ()))

def valid_id(value):
    return (isinstance(value, str) and bool(value) and len(value) <= 256
            and value == value.strip() and value.isprintable() and value.upper() != "AUTO")

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)

def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Invalid proposal time")
    return value

def remaining_seconds(request, now=None):
    """None means no declared proposal TTL; native approval still has its own deadline."""
    now = time.time() if now is None else now
    payload = request.get("payload", {})
    values = [obj["ttl"] for obj in (request, payload) if "ttl" in obj]
    if not values:
        return None
    ttl = _number(values[0])
    if not 0 < ttl <= 86400 or any(_number(value) != ttl for value in values):
        raise ValueError("Invalid or conflicting proposal TTL")
    if "_epoch_created" in request:
        created = _number(request["_epoch_created"])
    elif isinstance(request.get("timestamp"), str):
        created = datetime.strptime(request["timestamp"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    else:
        raise ValueError("Missing proposal creation time")
    if created > now:
        raise ValueError("Future proposal creation time")
    return created + ttl - now

def ttl_expired(request):
    try:
        remaining = remaining_seconds(request)
        return remaining is not None and remaining <= 0
    except (ValueError, TypeError, OverflowError, AttributeError):
        return True
