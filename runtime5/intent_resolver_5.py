from typing import Any

from runtime5.logging_5 import log5
from runtime5.error_handler_5 import ErrorHandler5
from runtime5.health_monitor_5 import HealthMonitor5
from runtime5.system_hooks_5 import SystemHooks5


class IntentResolver5:
    """
    Intent Resolver 5.x (SAFE MODE)
    """

    SAFE_INTENTS = {
        "empty",
        "kg.reasoning",
        "kg.explore",
        "kg.relate",
        "kg.list",
        "kg.get",
        "kg.set",
        "kg.search",
        "kg.rename",
        "kg.exists",
        "kg.delete",
        "kg.merge",
        "kg.attributes",
        "kg.relations",
        "kg.path",
        "kg.query",
        "kg.export",
        "kg.import",
        "kg.backup",
        "kg.restore",
        "envoy",
        "system.agent",
        "reason.infer",
        "reason.orbits",
        "workflow.continue",
    }

    def __init__(self):
        log5("[IntentResolver5] Initialized intent resolver 5.x")

    # --------------------------------------------------------
    # PUBLIC API
    # --------------------------------------------------------
    def resolve(self, text: str) -> Any:
        """
        Resolve raw input text into a high‑level intent label.
        """

        def _exec():
            raw = text or ""
            s = raw.strip()
            lower = s.lower()

            log5(f"[IntentResolver5] Resolving intent for input: {s!r}")

            # --------------------------------------------------------
            # EMPTY
            # --------------------------------------------------------
            if not s:
                intent = "empty"

            # --------------------------------------------------------
            # KG EXPLORE
            # --------------------------------------------------------
            elif lower.startswith("kg explore"):
                intent = "kg.explore"

            # --------------------------------------------------------
            # KG RELATE (natural language)
            # --------------------------------------------------------
            elif " orbit " in lower or " orbits " in lower or " revolves " in lower:
                intent = "kg.relate"

            # --------------------------------------------------------
            # KG COMMANDS (explicit)
            # --------------------------------------------------------
            elif lower.startswith("kg_list"):
                intent = "kg.list"

            elif lower.startswith("kg_get"):
                intent = "kg.get"

            elif lower.startswith("kg_set"):
                intent = "kg.set"

            elif lower.startswith("kg_search"):
                intent = "kg.search"

            elif lower.startswith("kg_rename"):
                intent = "kg.rename"

            elif lower.startswith("kg_exists"):
                intent = "kg.exists"

            elif lower.startswith("kg_delete"):
                intent = "kg.delete"

            elif lower.startswith("kg_merge"):
                intent = "kg.merge"

            elif lower.startswith("kg_attributes"):
                intent = "kg.attributes"

            elif lower.startswith("kg_relations"):
                intent = "kg.relations"

            elif lower.startswith("kg_path"):
                intent = "kg.path"

            elif lower.startswith("kg_query"):
                intent = "kg.query"

            elif lower.startswith("kg_export"):
                intent = "kg.export"

            elif lower.startswith("kg_import"):
                intent = "kg.import"

            elif lower.startswith("kg_backup"):
                intent = "kg.backup"

            elif lower.startswith("kg_restore"):
                intent = "kg.restore"

            # --------------------------------------------------------
            # GENERICKÉ KG PRÍKAZY
            # --------------------------------------------------------
            elif lower.startswith("kg:") or lower.startswith("kg "):
                intent = "kg.reasoning"

            # --------------------------------------------------------
            # ENVOY COMMANDS
            # --------------------------------------------------------
            elif lower.startswith("envoy:") or lower.startswith("envoy ") \
                    or lower.startswith("http://") or lower.startswith("https://"):
                intent = "envoy"

            # --------------------------------------------------------
            # SYSTEM COMMANDS
            # --------------------------------------------------------
            elif lower.startswith("sys:") or lower.startswith("sys ") or lower.startswith("system "):
                intent = "system.agent"

            # --------------------------------------------------------
            # REASONING COMMANDS
            # --------------------------------------------------------
            elif lower.startswith("reason infer"):
                intent = "reason.infer"

            elif lower.startswith("reason orbits"):
                intent = "reason.orbits"

            # --------------------------------------------------------
            # DEFAULT → WORKFLOW CONTINUE
            # --------------------------------------------------------
            else:
                intent = "workflow.continue"

            # --------------------------------------------------------
            # SAFETY CHECK
            # --------------------------------------------------------
            if intent not in self.SAFE_INTENTS:
                log5(f"[IntentResolver5] BLOCKED UNSAFE INTENT: {intent}")
                intent = "workflow.continue"

            log5(f"[IntentResolver5] Resolved intent: {intent}")
            HealthMonitor5.record_success()
            return intent

        return ErrorHandler5.safe_execute(
            _exec,
            context={"input": text},
            fallback="workflow.continue"
        )
