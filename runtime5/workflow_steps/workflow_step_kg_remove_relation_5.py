from runtime5.logging_5 import log5

class WorkflowStepKGExplore5:
    name = "KG_EXPLORE"

    def __init__(self, runtime):
        self.runtime = runtime
        self.kg = runtime.kg
        self.query = runtime.kg_query

    def execute(self, parsed):
        entity = parsed.get("entity", None)
        if not entity:
            return {
                "status": "error",
                "message": "Missing entity for KG_EXPLORE"
            }

        log5(f"[KG_EXPLORE] Exploring entity: {entity}")

        data = self.kg.get_entity(entity)
        if not data:
            return {
                "status": "not_found",
                "entity": entity,
                "message": f"Entity '{entity}' not found."
            }

        outgoing = self.kg.get_relations(entity)
        incoming = self.kg.get_incoming_relations(entity)

        neighbors = []
        for r in outgoing:
            neighbors.append(r["target"])
        for r in incoming:
            neighbors.append(r["source"])

        return {
            "status": "ok",
            "entity": entity,
            "attributes": data.get("attributes", {}),
            "outgoing": outgoing,
            "incoming": incoming,
            "neighbors": neighbors,
            "counts": {
                "attributes": len(data.get("attributes", {})),
                "outgoing": len(outgoing),
                "incoming": len(incoming),
                "neighbors": len(neighbors)
            }
        }
