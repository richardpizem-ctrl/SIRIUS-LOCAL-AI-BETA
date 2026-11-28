class KGLightStep5:
    """
    Lightweight Knowledge Graph lookup step for Runtime 5.x
    - rýchly dotaz
    - minimálne dáta
    - ideálne pre CLI diagnostiku
    """

    def execute(self, entity, runtime):
        kg = runtime.kg

        # načítame entitu
        data = kg.get_entity(entity)

        if data is None:
            return {
                "status": "not_found",
                "entity": entity,
                "neighbors": [],
                "notes": "Entity not found in KG."
            }

        # načítame vzťahy
        relations = kg.get_relations(entity)

        return {
            "status": "ok",
            "action": "KG_LIGHT",
            "entity": entity,
            "attributes_count": len(data.attributes),
            "relations_count": len(relations),
            "message": f"Light KG view for '{entity}'."
        }
