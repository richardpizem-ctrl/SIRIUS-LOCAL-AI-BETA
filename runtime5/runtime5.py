# runtime5/runtime5.py

from .kg_core import KnowledgeGraph
from .logging_5 import log5
from .error_handler_5 import ErrorHandler5
from .health_monitor_5 import HealthMonitor5

# ⭐ OPRAVA: používaj RuntimeCore5, nie RuntimeCore
from .runtime_core_5 import RuntimeCore5


class Runtime5:
    """
    Wrapper orchestrator for Runtime 5.x
    Redirects all processing to RuntimeCore5.
    """

    def __init__(self, kg: KnowledgeGraph = None):
        log5("[Runtime5] Initializing wrapper for RuntimeCore5")

        # Knowledge Graph (shared)
        self.kg = kg if kg is not None else KnowledgeGraph()

        # ⭐ Create RuntimeCore5 instance
        self.core = RuntimeCore5()

        log5("[Runtime5] RuntimeCore5 attached.")

    # --------------------------------------------------------
    # PUBLIC SAFE ENTRYPOINT
    # --------------------------------------------------------
    def process(self, text: str):
        """
        Public safe entrypoint.
        Entire pipeline is handled by RuntimeCore5.
        """

        def _exec():
            # ⭐ Redirect to RuntimeCore5
            result = self.core.process({"input": text})
            HealthMonitor5.record_success()
            return result

        return ErrorHandler5.safe_execute(
            _exec,
            context={"input": text},
            fallback={
                "reasoning": None,
                "workflow": None,
                "error": "Runtime5 wrapper failed.",
                "degraded": HealthMonitor5.is_degraded()
            }
        )
