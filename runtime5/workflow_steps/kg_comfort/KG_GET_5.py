from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5

class WorkflowStepKGGet5(WorkflowStepBase):
    """
    KG_GET – vráti hodnotu jedného atribútu entity.
    Plne kompatibilné s Unified KG Schema.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_GET")
        self.runtime = runtime
        self.kg = runtime.kg   # hlavný KG

    def execute(self, reasoning_output):
        entity = reasoning_output.get("entity")
        args = reasoning_output.get("args", {})
        key = args.get("key") or args.get("attribute")

        log5(f"[KG_GET] DEBUG → entity={entity}, key={key}")

        if not entity or not key:
            return {"status": "error", "message": "Missing entity or key."}

        if not self.kg.has_entity(entity):
            return {"status": "error", "message": f"Entity '{entity}' not found."}

        # ⭐ TOTO JE JEDINÁ SPRÁVNA CESTA
        attrs = self.kg.get_attributes(entity)
        value = attrs.get(key)

        if value is None:
            return {"status": "error", "message": f"Attribute '{key}' not found."}

        log5(f"[KG_GET] RESULT → {entity}.{key} = {value}")

        return {
            "status": "ok",
            "entity": entity,
            "key": key,
            "value": value,
            "message": f"{entity}.{key} = {value}"
        }
