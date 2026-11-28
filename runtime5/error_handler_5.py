from runtime5.logging_5 import log5


class ErrorHandler5:
    """
    Centralized error handling for Runtime 5.x.
    Ensures:
    - no hard crashes
    - unified fallback structure
    - diagnostics
    - degraded mode awareness
    - Self‑Repair Layer compatibility
    """

    @staticmethod
    def safe_execute(fn, *args, fallback=None, context=None, **kwargs):
        """
        Executes a function safely.
        On error:
        - logs
        - records diagnostics
        - returns unified fallback structure
        """
        try:
            return fn(*args, **kwargs)

        except Exception as exc:
            # Lazy import to avoid circular dependency
            try:
                from runtime5.health_monitor_5 import HealthMonitor5
                degraded = HealthMonitor5.is_degraded()
                HealthMonitor5.record_error(str(exc))
            except Exception:
                degraded = False

            name = fn.__name__ if hasattr(fn, "__name__") else "unknown_fn"

            log5(f"[ErrorHandler5] ERROR in {name}: {exc}")

            # Unified fallback structure
            fallback_payload = fallback or {
                "error": True,
                "message": "Runtime5 encountered an internal error.",
                "details": str(exc),
                "context": context,
                "degraded": degraded
            }

            return fallback_payload
