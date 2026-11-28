from runtime5.logging_5 import log5

class WorkflowStepKGExists5:
    def __init__(self, runtime):
        self.runtime = runtime
        self.reasoning_output = None

    def execute(self, reasoning_output):
        self.reasoning_output = reasoning_output
        kg = self.runtime.kg

        entity = reasoning_output.get("entity")

        log5(f"[KG_EXISTS] Checking if entity exists: {entity}")

        exists = kg.has_entity(entity)

        return {
            "status": "ok",
            "action": "KG_EXISTS",
            "entity": entity,
            "exists": exists,
            "message": f"Entity '{entity}' exists: {exists}"
        }
