from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5

class WorkflowStepKGAttributes5(WorkflowStepBase):
    """
    Workflow step: KG_ATTRIBUTES
    Lists all attributes of a given entity (Unified KG Schema).
    """

    def __init__(self, runtime):
        super().__init__(name="KG_ATTRIBUTES")
        self.runtime = runtime
        self.kg = runtime.kg

    def execute(self, reasoning_output):
        # Entity name prichádza priamo z parsera / reasoning engine
        entity_name = reasoning_output.get("entity")

        if not entity_name:
            return {
                "status": "error",
                "action": "KG_ATTRIBUTES",
                "message": "Missing entity name."
            }

        # KG používa lowercase indexovanie
        key = entity_name.strip().lower()

        if key not in self.kg.entities:
            return {
                "status": "error",
                "action": "KG_ATTRIBUTES",
                "message": f"Entity '{entity_name}' not found."
            }

        # Unified Schema:
        # entity = { "name": str, "attributes": dict }
        entity = self.kg.entities[key]

        # Atribúty sú vždy v entity["attributes"]
        attributes = entity.get("attributes", {})

        # Počet atribútov
        count = len(attributes)

        log5(f"[KG_ATTRIBUTES] Listing attributes for '{entity_name}' ({count} found).")

        return {
            "status": "ok",
            "action": "KG_ATTRIBUTES",
            "entity": entity_name,
            "count": count,
            "attributes": attributes,
            "message": f"{count} attributes found for '{entity_name}'."
        }
