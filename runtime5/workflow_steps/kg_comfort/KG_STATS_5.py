from runtime5.logging_5 import log5


class WorkflowStepKGStats5:
    """
    KG_STATS – štatistiky Knowledge Graphu (entities, relations, attributes, orphans).
    """

    def __init__(self, runtime=None):
        self.runtime = runtime
        log5("[KG_STATS] Initialized KG_STATS step")

    def execute(self, data):
        """
        Očakávaný vstup:
        {
            "intent": "kg.stats",
            "entity": None,
            "args": {
                "mode": "developer",
                "raw_input": "kg.stats",
                "anchor": {...}
            },
            "route": "KG_STATS",
            "mode": "developer",
            "degraded": False
        }
        """
        log5(f"[KG_STATS] RAW DATA = {data}")

        kg = self.runtime.kg

        # Základné počty
        entities_count = kg.count_entities()
        relations_count = kg.count_relations()
        attributes_count = kg.count_attributes()
        orphans_count = kg.count_orphans()

        log5(
            f"[KG_STATS] entities={entities_count}, "
            f"relations={relations_count}, "
            f"attributes={attributes_count}, "
            f"orphans={orphans_count}"
        )

        return {
            "status": "ok",
            "action": "KG_STATS",
            "entities": entities_count,
            "relations": relations_count,
            "attributes": attributes_count,
            "orphans": orphans_count,
            "message": (
                f"KG stats → entities={entities_count}, "
                f"relations={relations_count}, "
                f"attributes={attributes_count}, "
                f"orphans={orphans_count}"
            ),
        }
