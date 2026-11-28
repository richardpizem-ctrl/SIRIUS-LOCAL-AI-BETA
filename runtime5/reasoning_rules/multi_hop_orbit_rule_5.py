from runtime5.logging_5 import log5

class MultiHopOrbitInferenceRule:
    """
    Multi-hop inferencia:
    moon -> earth -> sun
    → moon.orbits_star = True
    → moon.inferred_root = sun
    """

    def apply(self, kg):
        new_facts = []

        # všetky orbits relácie
        relations = kg.get_relations_by_type("orbits")

        # index: kto obieha koho
        orbits_map = {}
        for rel in relations:
            source = rel["source"]
            target = rel["target"]
            orbits_map[source] = target

        # pre každý subjekt, ktorý niekoho obieha
        for source, target in orbits_map.items():

            # ak target ďalej obieha niečo ďalšie → multi-hop
            if target in orbits_map:
                root = orbits_map[target]  # napr. earth -> sun

                # typ root objektu
                root_type = kg.get_facts(root).get("type")

                # ak root je hviezda → subjekt obieha hviezdu cez planétu
                if root_type == "star":

                    # -----------------------------------------
                    # ⭐ DÔKAZOVÝ REŤAZEC (EXPLANATION)
                    # -----------------------------------------
                    explanation_orbits_star = {
                        "rule": "MultiHopOrbitInferenceRule",
                        "derived_from": [
                            f"{source} -[orbits]-> {target}",
                            f"{target} -[orbits]-> {root}",
                            f"{root}.type = star"
                        ]
                    }

                    explanation_inferred_root = {
                        "rule": "MultiHopOrbitInferenceRule",
                        "derived_from": [
                            f"{source} -[orbits]-> {target}",
                            f"{target} -[orbits]-> {root}"
                        ]
                    }

                    # -----------------------------------------
                    # ⭐ NEDUPLIKOVAŤ EXISTUJÚCE FAKTY
                    # -----------------------------------------
                    existing_orbits_star = kg.get_facts(source).get("orbits_star")
                    existing_root = kg.get_facts(source).get("inferred_root")

                    # -----------------------------------------
                    # ⭐ orbits_star = True
                    # -----------------------------------------
                    if existing_orbits_star != True:
                        kg.set_attribute(source, "orbits_star", True)
                        kg.add_explanation(source, "orbits_star", explanation_orbits_star)

                        new_facts.append({
                            "entity": source,
                            "key": "orbits_star",
                            "value": True,
                            "rule": "MultiHopOrbitInferenceRule",
                            "derived_from": explanation_orbits_star["derived_from"]
                        })

                        log5(f"[MultiHopOrbitInferenceRule] Inferred: {source}.orbits_star = True (root={root})")

                    # -----------------------------------------
                    # ⭐ inferred_root = sun
                    # -----------------------------------------
                    if existing_root != root:
                        kg.set_attribute(source, "inferred_root", root)
                        kg.add_explanation(source, "inferred_root", explanation_inferred_root)

                        new_facts.append({
                            "entity": source,
                            "key": "inferred_root",
                            "value": root,
                            "rule": "MultiHopOrbitInferenceRule",
                            "derived_from": explanation_inferred_root["derived_from"]
                        })

                        log5(f"[MultiHopOrbitInferenceRule] Inferred: {source}.inferred_root = {root}")

        return new_facts
