from runtime5.logging_5 import log5


class DedicsnostVlastnostiRule:
    """
    Dedičnosť vlastností (Inheritance of Properties):
    Princíp:
    Ak A -[je / dedicnost / poddruh]-> B a B -[ma_vlastnost]-> C,
    potom A -[ma_vlastnost]-> C (odvodená vlastnosť).

    Príklad:
    pes -[je]-> zviera
    zviera -[ma_vlastnost]-> chlpaty
    => pes ma_chlpaty = True
    """

    def apply(self, kg):
        new_facts = []

        # 1. Získaj relácie určujúce hierarchiu (A je B / A dedí z B / A je poddruh B)
        je_relacie = kg.get_relations_by_type("je") if hasattr(kg, "get_relations_by_type") else []
        ded_relacie = kg.get_relations_by_type("dedicnost") if hasattr(kg, "get_relations_by_type") else []
        poddruh_relacie = kg.get_relations_by_type("poddruh") if hasattr(kg, "get_relations_by_type") else []
        hierarchia = list(je_relacie) + list(ded_relacie) + list(poddruh_relacie)

        # Index: podradená entita -> zoznam nadradených entít (child -> [parents])
        parent_map = {}
        for rel in hierarchia:
            child = rel.get("source")
            parent = rel.get("target")
            if child and parent and child != parent:
                parent_map.setdefault(child, []).append(parent)

        # 2. Získaj všetky relácie vlastností (entita ma_vlastnost ciel)
        ma_vlastnost_relacie = kg.get_relations_by_type("ma_vlastnost") if hasattr(kg, "get_relations_by_type") else []

        # Index: entita -> zoznam jej vlastností
        vlastnosti_map = {}
        for rel in ma_vlastnost_relacie:
            ent = rel.get("source")
            prop = rel.get("target")
            if ent and prop:
                if ent not in vlastnosti_map:
                    vlastnosti_map[ent] = []
                if prop not in vlastnosti_map[ent]:
                    vlastnosti_map[ent].append(prop)

        # 3. Propagácia vlastností z nadradených entít na podradené (zhora nadol)
        for subiekt, parents in parent_map.items():
            for parent in parents:
                parent_vlastnosti = vlastnosti_map.get(parent, [])

                for vlastnost in parent_vlastnosti:
                    attr_key = f"ma_{vlastnost}"

                    # Overenie, či subjekt už túto vlastnosť nemá zapísanú ako atribút
                    existing_facts = kg.get_facts(subiekt) if hasattr(kg, "get_facts") else {}
                    if existing_facts and existing_facts.get(attr_key) is True:
                        continue

                    # Overenie existencie priamej relácie
                    current_subiekt_props = vlastnosti_map.get(subiekt, [])
                    if vlastnost in current_subiekt_props:
                        continue

                    # Dôkazový reťazec (proof tree / evidence)
                    explanation = {
                        "rule": "DedicsnostVlastnostiRule",
                        "derived_from": [
                            f"{subiekt} -> {parent}",
                            f"{parent} -[ma_vlastnost]-> {vlastnost}"
                        ]
                    }

                    # Zápis odvodeného faktu do KG
                    kg.set_attribute(subiekt, attr_key, True)

                    # Uloženie vysvetlenia (ak je podporované)
                    if hasattr(kg, "add_explanation"):
                        kg.add_explanation(subiekt, attr_key, explanation)

                    # Pridanie relácie: správne poradie (source, relation, target)
                    if hasattr(kg, "add_relation"):
                        kg.add_relation(subiekt, "ma_vlastnost", vlastnost)
                        vlastnosti_map.setdefault(subiekt, []).append(vlastnost)

                    new_facts.append({
                        "entity": subiekt,
                        "key": attr_key,
                        "value": True,
                        "rule": "DedicsnostVlastnostiRule",
                        "derived_from": explanation["derived_from"]
                    })

                    log5(f"[DedicsnostVlastnostiRule] Inferred: {subiekt}.{attr_key} = True (via {parent})")

        return new_facts