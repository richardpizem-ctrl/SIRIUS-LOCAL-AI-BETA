from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5

class WorkflowStepKGList5(WorkflowStepBase):
    """
    Workflow step: KG_LIST
    Lists all entities in the Knowledge Graph.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_LIST")
        self.runtime = runtime
        self.kg = runtime.kg

    def execute(self, reasoning_output):
        # Get all entity names
        entities = sorted(self.kg.entities.keys())

        log5(f"[KG_LIST] {len(entities)} entities listed.")

        return {
            "status": "ok",
            "action": "KG_LIST",
            "count": len(entities),
            "entities": entities,
            "message": f"{len(entities)} entities found."
        }
