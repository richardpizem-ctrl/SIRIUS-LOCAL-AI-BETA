from runtime5.logging_5 import log5

class TranzitivneRelacieRule:
    """
    Tranzitívne relácie:
    Ak A -[rel]-> B a B -[rel]-> C,
    potom A -[rel]-> C (odvodené).
    """

    def apply(self, kg):
        new_facts = []

        # Získaj všetky relácie v KG
        all_relations = kg.get_all_relations()

        # Index: relácia → {source → target}
        rel_map = {}

        for rel in all_relations:
            rtype = rel["relation"]
            source = rel["source"]
            target = rel["target"]

            if rtype not in rel_map:
                rel_map[rtype] = {}

            rel_map[rtype][source] = target

        # Pre každú reláciu typu
        for rtype, mapping in rel_map.items():
            # Pre každý A → B
            for A, B in mapping.items():
                # Ak B → C existuje
                if B in mapping:
                    C = mapping[B]

                    # Skontroluj, či už existuje A → C
                    exists = any(
                        rel["source"] == A and rel["target"] == C and rel["relation"] == rtype
                        for rel in all_relations
                    )

                    if exists:
                        continue

                    # Zapíš tranzitívnu reláciu
                    kg.add_relation(A, rtype, C)

                    new_facts.append({
                        "entity": A,
                        "relation": rtype,
                        "target": C
                    })

                    log5(f"[TranzitivneRelacieRule] Inferred: {A} -[{rtype}]-> {C}")

        return new_facts
