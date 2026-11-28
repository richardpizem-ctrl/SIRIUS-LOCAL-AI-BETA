# runtime5/context_builder_5.py

from typing import Dict, Any

from runtime5.logging_5 import log5
from runtime5.error_handler_5 import ErrorHandler5
from runtime5.health_monitor_5 import HealthMonitor5
from runtime5.system_hooks_5 import SystemHooks5


class ContextBuilder5:
    """
    Context Builder 5.x (SAFE MODE)

    SAFETY UPGRADE (FÁZA 3 – KROK 6):
      - žiadne implicitné entity
      - žiadne autonómne dopĺňanie anchorov
      - žiadne sekundárne operácie
      - žiadne heuristiky
      - striktne deterministická extrakcia entity
      - audit log pre každý krok
      - ErrorHandler5 fallback
    """

    def __init__(self):
        log5("[ContextBuilder5] Initialized context builder 5.x")

    # --------------------------------------------------------
    # PUBLIC API
    # --------------------------------------------------------
    def build(self, text: str) -> Dict[str, Any]:
        """
        Build normalized context from raw text.
        Returns:
        {
            "raw": original text,
            "entity": extracted entity,
            "clean": normalized text,
            "degraded": bool
        }
        """

        def _exec():
            raw = text or ""
            clean = raw.strip()

            log5(f"[ContextBuilder5] Building context for: {clean!r}")

            # --------------------------------------------------------
            # ⭐ DETERMINISTICKÁ EXTRAKCIA ENTITY (SAFE MODE)
            # --------------------------------------------------------
            # Pravidlá:
            # - nikdy nevytvárať implicitné entity
            # - nikdy nevytvárať anchor vzťahy
            # - nikdy neprepisovať entity
            # - ak je text prázdny → entity = ""
            # - ak obsahuje ":" → entity = pravá strana
            # - inak → entity = celý text

            if ":" in clean:
                entity = clean.split(":", 1)[1].strip()
            else:
                entity = clean

            # fallback: ak entity je prázdna, použijeme clean
            if not entity:
                entity = clean

            ctx = {
                "raw": raw,
                "clean": clean,
                "entity": entity,
                "degraded": HealthMonitor5.is_degraded()
            }

            log5(f"[ContextBuilder5] Context built: {ctx}")
            HealthMonitor5.record_success()
            return ctx

        return ErrorHandler5.safe_execute(
            _exec,
            context={"input": text},
            fallback={
                "raw": text,
                "clean": text.strip() if text else "",
                "entity": text.strip() if text else "",
                "degraded": HealthMonitor5.is_degraded(),
                "error": "ContextBuilder5 failed."
            }
        )
