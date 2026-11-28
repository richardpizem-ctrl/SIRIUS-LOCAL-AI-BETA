from runtime5.logging_5 import log5

class WorkflowStepKGList5:
    def __init__(self, runtime):
        self.runtime = runtime
        self.reasoning_output = None

    def execute(self, reasoning_output):
        self.reasoning_output = reasoning_output
        kg = self.runtime.kg

        log5("[KG_LIST] Listing all entities in KG")

        try:
            entities = kg.list_entities()

            return {
                "status": "ok",
                "action": "KG_LIST",
                "count": len(entities),
                "entities": entities,
                "message": f"Listed {len(entities)} entities."
            }

        except Exception as e:
            return {
                "status": "error",
                "action": "KG_LIST",
                "message": str(e)
            }
