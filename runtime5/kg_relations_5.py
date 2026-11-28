# runtime5/kg_relations_5.py

from runtime5.logging_5 import log5
from runtime5.error_handler_5 import ErrorHandler5


class KGRelations5:
    """
    Relation manager for SIRIUS Runtime 5.x
    Provides:
        - outbound-only relations
        - strict deduplication
        - no inbound scanning
        - no self-loops
        - clean normalized output
        - semantic human response formatting with metric footer
    """

    RELATION_VERB_MAP = {
        "stavia_sa_z": "sa stavia z",
        "vyrobene_z": "je vyrobené z",
        "material": "využíva materiál",
        "vyraba": "vyrába",
        "pouziva": "používa",
        "pracuje_s": "pracuje s",
        "je": "patrí medzi",
        "is_a": "je",
        "je_sucastou": "je súčasťou",
        "skuma": "skúma",
        "ma": "má",
    }

    def __init__(self, kg):
        self.kg = kg

    # ---------------------------------------------------------
    # METRICS HELPER (OUTGOING : INCOMING)
    # ---------------------------------------------------------
    def get_metrics(self, entity: str) -> dict:
        """Vráti presný počet odchádzajúcich a prichádzajúcich hrán entity."""
        try:
            all_rels = getattr(self.kg, "relations", [])
            outgoing = sum(1 for r in all_rels if r.get("source") == entity and r.get("target") != entity)
            incoming = sum(1 for r in all_rels if r.get("target") == entity and r.get("source") != entity)
            return {
                "entity": entity,
                "outgoing": outgoing,
                "incoming": incoming,
                "tag": f"{entity}:{outgoing}:{incoming}",
            }
        except Exception:
            return {
                "entity": entity,
                "outgoing": 0,
                "incoming": 0,
                "tag": f"{entity}:0:0",
            }

    # ---------------------------------------------------------
    # FORMAT HUMAN RESPONSE + METRICS FOOTER
    # ---------------------------------------------------------
    def format_human_response(self, entity: str, relations: list, requested_rel: str = None) -> str:
        """Poskladá spisovnú slovenskú vetu z cieľov relácií s metrikou pod čiarou."""
        metrics = self.get_metrics(entity)
        metric_line = f"\n---\n[METRIKA] {metrics['tag']}"

        if not relations:
            return f"SIRIUS: Pre pojem '{entity}' neevidujem žiadne priame väzby.{metric_line}"

        # 1. Filtrovanie podľa požadovaného typu relácie (napr. stavia_sa_z)
        if requested_rel:
            filtered = [r.get("target") for r in relations if r.get("relation") == requested_rel]
            if filtered:
                targets_str = ", ".join(filtered)
                verb = self.RELATION_VERB_MAP.get(requested_rel, requested_rel)
                return f"SIRIUS: {entity.capitalize()} {verb}: {targets_str}.{metric_line}"

        # 2. Skupinové triedenie podľa typu väzieb
        grouped = {}
        for r in relations:
            rel_type = r.get("relation", "patri_k")
            target = r.get("target")
            if not target:
                continue
            grouped.setdefault(rel_type, []).append(target)

        # Prioritný výpis pre stavebné a materiálové relácie
        for mat_rel in ("stavia_sa_z", "material", "vyrobene_z"):
            if mat_rel in grouped:
                targets_str = ", ".join(grouped[mat_rel])
                verb = self.RELATION_VERB_MAP.get(mat_rel, "sa stavia z")
                return f"SIRIUS: {entity.capitalize()} {verb}: {targets_str}.{metric_line}"

        # Všeobecný výpis viacerých nájdených relácií
        lines = []
        for rel_type, targets in grouped.items():
            verb = self.RELATION_VERB_MAP.get(rel_type, rel_type)
            targets_str = ", ".join(targets)
            lines.append(f"{entity.capitalize()} {verb}: {targets_str}")

        main_text = "SIRIUS: " + "; ".join(lines) + "."
        return f"{main_text}{metric_line}"

    # ---------------------------------------------------------
    # ADD RELATION (strict, outbound-only)
    # ---------------------------------------------------------
    def add_relation(self, source: str, relation: str, target: str):
        def _exec():
            log5(f"[KGRelations5] Adding relation: {source} -[{relation}]-> {target}")

            # ❌ self-loop protection
            if source == target:
                return {
                    "status": "error",
                    "notes": "Self-loop relations are not allowed."
                }

            # ❌ strict deduplication
            existing = self.kg.get_relations(source)
            for r in existing:
                if (
                    r.get("relation") == relation
                    and r.get("target") == target
                ):
                    return {
                        "status": "ok",
                        "notes": "Relation already exists.",
                        "duplicate": True
                    }

            # ✔ outbound-only add
            self.kg.add_relation(source, relation, target)

            return {
                "status": "ok",
                "added": {
                    "source": source,
                    "relation": relation,
                    "target": target
                }
            }

        return ErrorHandler5.safe_execute(
            _exec,
            context={"source": source, "relation": relation, "target": target},
            fallback={"status": "error", "notes": "Failed to add relation."}
        )

    # ---------------------------------------------------------
    # LIST RELATIONS (strict outbound-only + human text)
    # ---------------------------------------------------------
    def list_relations(self, entity: str, requested_rel: str = None):
        def _exec():
            log5(f"[KGRelations5] Listing relations for entity: {entity}")

            rels = self.kg.get_relations(entity)

            # ❌ remove self-loops
            rels = [r for r in rels if r.get("target") != entity]

            # ❌ remove inbound relations (if KG returns them)
            cleaned = []
            for r in rels:
                if r.get("source") == entity:
                    cleaned.append(r)

            # ✔ text pre používateľa + metrika pod čiarou
            human_text = self.format_human_response(entity, cleaned, requested_rel=requested_rel)
            metrics = self.get_metrics(entity)

            return {
                "status": "ok",
                "entity": entity,
                "count": len(cleaned),
                "relations": cleaned,
                "metrics": metrics,
                "human_response": human_text,
                "message": human_text
            }

        return ErrorHandler5.safe_execute(
            _exec,
            context={"entity": entity},
            fallback={"status": "error", "notes": "Failed to list relations."}
        )