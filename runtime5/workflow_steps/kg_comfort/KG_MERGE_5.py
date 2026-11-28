from runtime5.logging_5 import log5

class WorkflowStepKGMerge5:
    """
    KG_MERGE – zlúči dve entity do jednej.
    Výsledok: všetko z B sa presunie do A.
    (Zdrojová entita B sa NEMAŽE – KG API nemá delete.)
    Kompatibilné s Unified KG Schema a RuntimeCore 5.x.
    """

    def __init__(self, runtime=None):
        self.runtime = runtime
        log5("[KG_MERGE] Initialized KG_MERGE step")

    def execute(self, data):
        log5(f"[KG_MERGE] RAW DATA = {data}")

        args = data.get("args", {})
        entity_a = args.get("target")
        entity_b = args.get("source")

        if not entity_a or not entity_b:
            return {
                "status": "error",
                "message": "Missing entities for KG_MERGE (usage: kg.merge A B)"
            }

        kg = self.runtime.kg

        # Normalizácia
        a = entity_a.strip().lower()
        b = entity_b.strip().lower()

        # Kontrola existencie
        if not kg.exists(entity_a):
            return {"status": "error", "message": f"Target entity '{entity_a}' does not exist."}

        if not kg.exists(entity_b):
            return {"status": "error", "message": f"Source entity '{entity_b}' does not exist."}

        # ====================================================
        # 1️⃣ Prenos atribútov B → A
        # ====================================================
        attrs_b = kg.get_attributes(entity_b)
        transferred_attributes = 0

        for attr, val in attrs_b.items():
            kg.set_attribute(entity_a, attr, val)
            transferred_attributes += 1

        # ====================================================
        # 2️⃣ Prenos outbound relácií B → A
        # ====================================================
        rels_b = kg.get_relations(entity_b)
        transferred_relations = 0

        for r in rels_b:
            src = r.get("source")
            rel = r.get("relation")
            tgt = r.get("target")

            if src.lower() == b:
                kg.add_relation(entity_a, rel, tgt)
                transferred_relations += 1

        # ====================================================
        # 3️⃣ Prenos inbound relácií X → B → A
        # ====================================================
        inbound = []
        all_rels = kg.get_all_relations()

        for r in all_rels:
            src = r.get("source")
            rel = r.get("relation")
            tgt = r.get("target")

            if tgt.lower() == b:
                inbound.append(r)

        for r in inbound:
            src = r.get("source")
            rel = r.get("relation")
            kg.add_relation(src, rel, entity_a)
            transferred_relations += 1

        # ====================================================
        # 4️⃣ ŽIADNE MAZANIE ENTITY B – KG API NEMÁ DELETE
        # ====================================================
        log5(
            f"[KG_MERGE] Completed merge (SOFT): {entity_b} → {entity_a} "
            f"(attributes={transferred_attributes}, relations={transferred_relations})"
        )

        return {
            "status": "ok",
            "action": "KG_MERGE",
            "target": entity_a,
            "source": entity_b,
            "attributes_transferred": transferred_attributes,
            "relations_transferred": transferred_relations,
            "message": (
                f"Soft-merged '{entity_b}' into '{entity_a}'. "
                f"Transferred {transferred_attributes} attributes and "
                f"{transferred_relations} relations. "
                f"Source entity was not deleted (KG API has no delete)."
            ),
        }
