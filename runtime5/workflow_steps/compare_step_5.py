from runtime5.logging_5 import log5


class WorkflowCompareStep5:
    """
    Workflow step for COMPARE intent.
    Porovná dve entity v Knowledge Graphe.
    """

    name = "COMPARE"

    def __init__(self):
        pass

    def execute(self, payload, runtime):
        kg = runtime.kg

        entity_a = payload.get("entity_a")
        entity_b = payload.get("entity_b")

        log5(f"[WorkflowCompareStep5] Comparing '{entity_a}' vs '{entity_b}'")

        if not entity_a or not entity_b:
            return {
                "status": "error",
                "message": "COMPARE requires two entities."
            }

        data_a = kg.get_entity(entity_a)
        data_b = kg.get_entity(entity_b)

        if data_a is None or data_b is None:
            missing = []
            if data_a is None:
                missing.append(entity_a)
            if data_b is None:
                missing.append(entity_b)

            return {
                "status": "not_found",
                "missing": missing,
                "message": "One or both entities not found in KG."
            }

        # atribúty
        attrs_a = set(data_a.attributes.keys())
        attrs_b = set(data_b.attributes.keys())

        common_attrs = attrs_a & attrs_b
        only_a = attrs_a - attrs_b
        only_b = attrs_b - attrs_a

        # relácie
        rel_a = set(kg.get_relations(entity_a))
        rel_b = set(kg.get_relations(entity_b))

        common_rel = rel_a & rel_b
        only_rel_a = rel_a - rel_b
        only_rel_b = rel_b - rel_a

        return {
            "status": "ok",
            "action": "COMPARE",
            "entity_a": entity_a,
            "entity_b": entity_b,
            "common_attributes": list(common_attrs),
            "unique_a": list(only_a),
            "unique_b": list(only_b),
            "common_relations": list(common_rel),
            "unique_relations_a": list(only_rel_a),
            "unique_relations_b": list(only_rel_b),
            "message": f"Comparison of '{entity_a}' and '{entity_b}'."
        }
