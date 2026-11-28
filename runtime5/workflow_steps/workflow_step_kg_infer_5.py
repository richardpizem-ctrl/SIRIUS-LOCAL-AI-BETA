from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5

class WorkflowStepKGInfer5(WorkflowStepBase):
    """
    Spustí ReasoningRulesEngine5 a uloží inferované fakty do KG.
    """

    def __init__(self, runtime):
        super().__init__(runtime)
        self.runtime = runtime

        # ⭐ OPRAVA: RuntimeCore5 používa kg_reasoner, nie reasoner
        self.reasoner = runtime.kg_reasoner

    def execute(self, args):
        log5("[KG_INFER] Starting inference over all rules...")

        # Spustenie inferencie
        inferred = self.reasoner.infer_all()

        log5(f"[KG_INFER] Inference completed → {len(inferred)} new facts.")

        return {
            "status": "ok",
            "action": "KG_INFER",
            "count": len(inferred),
            "facts": inferred,
            "message": f"{len(inferred)} inferred facts added to KG."
        }
