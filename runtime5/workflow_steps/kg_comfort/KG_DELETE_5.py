from runtime5.logging_5 import log5

class WorkflowStepKGDelete5:
    """
    KG_DELETE – odstráni entitu + všetky jej inbound/outbound relácie.
    """

    def __init__(self, runtime=None):
        self.runtime = runtime
        log5("[KG_DELETE] Initialized KG_DELETE step")

    def execute(self, data):
        log5(f"[KG_DELETE] RAW DATA = {data}")

        args = data.get("args", {})
        entity = args.get("entity")

        if not entity:
            return {
                "status": "error",
                "message": "Missing entity for KG_DELETE"
            }

        kg = self.runtime.kg
        key = entity.strip().lower()

        # Ak entita neexistuje
        if not kg.exists(entity):
            log5(f"[KG_DELETE] Entity '{entity}' does not exist")
            return {
                "status": "ok",
                "action": "KG_DELETE",
                "entity": entity,
                "deleted": False,
                "message": f"Entity '{entity}' does not exist."
            }

        # Odstránenie relácií
        rels = kg.get_relations(entity)
        removed_relations = 0

        for r in rels:
            src = r.get("source")
            rel = r.get("relation")
            tgt = r.get("target")
            if kg.remove_relation(src, rel, tgt):
                removed_relations += 1

        # Odstránenie entity
        del kg.entities[key]
        log5(f"[KG_DELETE] Deleted entity: {entity}")

        return {
            "status": "ok",
            "action": "KG_DELETE",
            "entity": entity,
            "deleted": True,
            "removed_relations": removed_relations,
            "message": (
                f"Entity '{entity}' deleted. "
                f"Removed {removed_relations} relations."
            ),
        }
