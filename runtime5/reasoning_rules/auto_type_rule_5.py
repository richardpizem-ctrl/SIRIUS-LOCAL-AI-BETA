from runtime5.logging_5 import log5

class AutoTypeInferenceRule:
    """
    Automatické dopĺňanie typov podľa vzťahov v KG.
    SIRIUS sa tak učí sám bez ručného zadávania typov.
    """

    def apply(self, kg):
        new_facts = []

        # --------------------------------------------------------
        # 1. ORBITS → planet / moon
        # --------------------------------------------------------
        relations = kg.get_relations_by_type("orbits")

        for rel in relations:
            source = rel["source"]
            target = rel["target"]

            target_type = kg.get_facts(target).get("type")
            source_type = kg.get_facts(source).get("type")

            # ak target je hviezda → source je planéta
            if target_type == "star":
                inferred_type = "planet"

                if source_type != inferred_type:

                    explanation = {
                        "rule": "AutoTypeInferenceRule",
                        "derived_from": [
                            f"{source} -[orbits]-> {target}",
                            f"{target}.type = star"
                        ]
                    }

                    kg.set_attribute(source, "type", inferred_type)
                    kg.add_explanation(source, "type", explanation)

                    new_facts.append({
                        "entity": source,
                        "key": "type",
                        "value": inferred_type,
                        "rule": "AutoTypeInferenceRule",
                        "derived_from": explanation["derived_from"]
                    })

                    log5(f"[AutoTypeInferenceRule] Inferred: {source}.type = {inferred_type}")

            # ak target je planéta → source je mesiac
            if target_type == "planet":
                inferred_type = "moon"

                if source_type != inferred_type:

                    explanation = {
                        "rule": "AutoTypeInferenceRule",
                        "derived_from": [
                            f"{source} -[orbits]-> {target}",
                            f"{target}.type = planet"
                        ]
                    }

                    kg.set_attribute(source, "type", inferred_type)
                    kg.add_explanation(source, "type", explanation)

                    new_facts.append({
                        "entity": source,
                        "key": "type",
                        "value": inferred_type,
                        "rule": "AutoTypeInferenceRule",
                        "derived_from": explanation["derived_from"]
                    })

                    log5(f"[AutoTypeInferenceRule] Inferred: {source}.type = {inferred_type}")

        # --------------------------------------------------------
        # 2. ma_vlastnost → zviera / osoba / objekt
        # --------------------------------------------------------
        relations = kg.get_relations_by_type("ma_vlastnost")

        for rel in relations:
            source = rel["source"]
            target = rel["target"]

            current_type = kg.get_facts(source).get("type")

            # chlpaty → zviera
            if target == "chlpaty":
                inferred_type = "zviera"

                if current_type != inferred_type:

                    explanation = {
                        "rule": "AutoTypeInferenceRule",
                        "derived_from": [
                            f"{source} -[ma_vlastnost]-> chlpaty"
                        ]
                    }

                    kg.set_attribute(source, "type", inferred_type)
                    kg.add_explanation(source, "type", explanation)

                    new_facts.append({
                        "entity": source,
                        "key": "type",
                        "value": inferred_type,
                        "rule": "AutoTypeInferenceRule",
                        "derived_from": explanation["derived_from"]
                    })

                    log5(f"[AutoTypeInferenceRule] Inferred: {source}.type = {inferred_type}")

            # inteligentny → osoba
            if target == "inteligentny":
                inferred_type = "osoba"

                if current_type != inferred_type:

                    explanation = {
                        "rule": "AutoTypeInferenceRule",
                        "derived_from": [
                            f"{source} -[ma_vlastnost]-> inteligentny"
                        ]
                    }

                    kg.set_attribute(source, "type", inferred_type)
                    kg.add_explanation(source, "type", explanation)

                    new_facts.append({
                        "entity": source,
                        "key": "type",
                        "value": inferred_type,
                        "rule": "AutoTypeInferenceRule",
                        "derived_from": explanation["derived_from"]
                    })

                    log5(f"[AutoTypeInferenceRule] Inferred: {source}.type = {inferred_type}")

            # kovovy → objekt
            if target == "kovovy":
                inferred_type = "objekt"

                if current_type != inferred_type:

                    explanation = {
                        "rule": "AutoTypeInferenceRule",
                        "derived_from": [
                            f"{source} -[ma_vlastnost]-> kovovy"
                        ]
                    }

                    kg.set_attribute(source, "type", inferred_type)
                    kg.add_explanation(source, "type", explanation)

                    new_facts.append({
                        "entity": source,
                        "key": "type",
                        "value": inferred_type,
                        "rule": "AutoTypeInferenceRule",
                        "derived_from": explanation["derived_from"]
                    })

                    log5(f"[AutoTypeInferenceRule] Inferred: {source}.type = {inferred_type}")

        return new_facts
