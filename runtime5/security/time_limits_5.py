from runtime5.logging_5 import log5
import time


class TimeLimits5_x:
    """
    Time Limits 5.x
    - NightMode
    - Session limits
    - Daily limits
    - Identity-aware restrictions
    """

    def __init__(self):
        self.night_mode_enabled = False
        self.daily_limit_minutes = None
        self.session_limit_minutes = None

        self.session_start = None
        self.daily_used = 0

        log5("[TimeLimits5_x] Initialized Time Limits 5.x")

    # ---------------------------------------------------------
    # MODE TOGGLES
    # ---------------------------------------------------------
    def enable_night_mode(self):
        self.night_mode_enabled = True
        log5("[TimeLimits5_x] NightMode ENABLED")

    def disable_night_mode(self):
        self.night_mode_enabled = False
        log5("[TimeLimits5_x] NightMode DISABLED")

    def set_daily_limit(self, minutes: int):
        self.daily_limit_minutes = minutes
        log5(f"[TimeLimits5_x] Daily limit set to {minutes} minutes")

    def set_session_limit(self, minutes: int):
        self.session_limit_minutes = minutes
        log5(f"[TimeLimits5_x] Session limit set to {minutes} minutes")

    # ---------------------------------------------------------
    # MAIN CHECK
    # ---------------------------------------------------------
    def check(self, identity: str):
        """
        identity = OWNER / FAMILY / CHILD / STRANGER
        """

        # -----------------------------------------------------
        # 🔥 OWNER BYPASS — OWNER nikdy nesmie byť blokovaný
        # -----------------------------------------------------
        if identity == "OWNER":
            return {
                "allowed": True,
                "reason": "OWNER_BYPASS_TIME_LIMITS"
            }

        now = time.time()

        # NightMode
        if self.night_mode_enabled:
            return {
                "allowed": False,
                "reason": "NightMode: access restricted during night hours."
            }

        # Session limit
        if self.session_limit_minutes is not None:
            if self.session_start is None:
                self.session_start = now

            elapsed = (now - self.session_start) / 60
            if elapsed > self.session_limit_minutes:
                return {
                    "allowed": False,
                    "reason": "Session limit exceeded."
                }

        # Daily limit
        if self.daily_limit_minutes is not None:
            if self.daily_used > self.daily_limit_minutes:
                return {
                    "allowed": False,
                    "reason": "Daily time limit exceeded."
                }

        return {"allowed": True}
