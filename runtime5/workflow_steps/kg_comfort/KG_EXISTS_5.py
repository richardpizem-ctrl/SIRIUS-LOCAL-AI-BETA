from runtime5.logging_5 import log5

class WorkflowStepKGExists5:
    """
    KG_EXISTS – zistí, či entita existuje v Knowledge Graph.
    """

    def __init__(self, runtime=None):
        self.runtime = runtime
        log5("[KG_EXISTS] Initialized KG_EXISTS step")

    def execute(self, data):
        log5(f"[KG_EXISTS] RAW DATA = {data}")

        args = data.get("args", {})
        entity = args.get("entity")

        if not entity:
            return {
                "status": "error",
                "message": "Missing entity for KG_EXISTS"
            }

        kg = self.runtime.kg

        exists = kg.exists(entity)

        log5(f"[KG_EXISTS] Entity '{entity}' exists = {exists}")

        return {
            "status": "ok",
            "action": "KG_EXISTS",
            "entity": entity,
            "exists": exists,
            "message": f"Entity '{entity}' exists = {exists}"
        }
