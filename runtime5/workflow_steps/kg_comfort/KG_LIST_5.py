from runtime5.logging_5 import log5

class WorkflowStepKGList5:
    """
    KG_LIST – vypíše všetky entity v Knowledge Graph.
    """

    def __init__(self, runtime=None):
        self.runtime = runtime
        log5("[KG_LIST] Initialized KG_LIST step")

    def execute(self, data):
        log5(f"[KG_LIST] RAW DATA = {data}")

        kg = self.runtime.kg
        entities = kg.list_entities()

        log5(f"[KG_LIST] Entities → {entities}")

        return {
            "status": "ok",
            "action": "KG_LIST",
            "entities": entities,
            "count": len(entities),
            "message": f"{len(entities)} entities listed."
        }
