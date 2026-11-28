from runtime5.logging_5 import log5

class OrbitTypeInferenceRule:
    def apply(self, kg):
        new_facts = []

        # 1. nájdi všetky relácie typu "orbits"
        relations = kg.get_relations_by_type("orbits")

        for rel in relations:
            # ⭐ Unified Schema oprava:
            subject = rel["source"]     # pôvodne "from"
            obj = rel["target"]         # pôvodne "to"

            # 2. zisti typ objektu (napr. sun.type = star)
            # ⭐ Unified KG nemá get_attribute → použijeme get_facts()
            obj_type = kg.get_facts(obj).get("type")

            # 3. ak objekt je hviezda → subjekt je planéta obiehajúca hviezdu
            if obj_type == "star":
                inferred_value = "planet_orbiting_star"

                # 4. zapíš nový fakt
                kg.set_attribute(subject, "inferred_type", inferred_value)

                new_facts.append({
                    "entity": subject,
                    "key": "inferred_type",
                    "value": inferred_value
                })

                log5(f"[OrbitTypeInferenceRule] Inferred: {subject}.inferred_type = {inferred_value}")

        return new_facts
