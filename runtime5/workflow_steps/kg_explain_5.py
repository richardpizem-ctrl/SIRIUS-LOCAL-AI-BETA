from runtime5.logging_5 import log5
from runtime5.reasoning.rule_why_reasoning_5 import WhyReasoningRule5


class WorkflowStepKGExplain5:
    """
    KG_EXPLAIN – vysvetlenie entity:
    - načíta entity z KG
    - načíta vzťahy (relations)
    - použije WHY reasoning (evidence + rule + confidence)
    - postaví farebný ASCII strom
    - vráti JSON štruktúru + strom + reasoning
    """

    name = "KG_EXPLAIN"

    def __init__(self, runtime):
        self.runtime = runtime
        self.kg = runtime.kg
        self.query = runtime.kg_query

        # ⭐ FIX: RuntimeCore nemá runtime.reasoner → má runtime.kg_reasoner
        self.reasoner = runtime.kg_reasoner

        # WHY reasoning rule
        self.why = WhyReasoningRule5()

        # aliasy SK ↔ EN
        self.alias_map = {
            "mesiac": "moon",
            "moon": "moon",
            "zem": "earth",
            "earth": "earth",
            "slnko": "sun",
            "sun": "sun",
            "pes": "pes",
            "cicavec": "cicavec",
            "zviera": "zviera",
        }

    def _resolve_alias(self, entity: str) -> str:
        if not entity:
            return entity
        return self.alias_map.get(entity.lower(), entity)

    # ------------------------------------------------------------
    # ASCII STROM (ATTRIBUTES + RELATIONS + EXPLANATION)
    # ------------------------------------------------------------
    def _build_tree(self, entity: str, data: dict, relations: list, explain: dict):
        CYAN = "\x1b[1;36m"
        YELLOW = "\x1b[0;33m"
        MAGENTA = "\x1b[0;35m"
        GREEN = "\x1b[0;32m"
        RESET = "\x1b[0m"

        lines = []
        lines.append(f"{CYAN}{entity}{RESET}")

        # Attributes
        attrs = data.get("attributes", {})
        if attrs:
            lines.append(f" ├─ {YELLOW}attributes{RESET}")
            for k, v in attrs.items():
                lines.append(f" │   ├─ {YELLOW}{k}{RESET} = {v}")
        else:
            lines.append(f" ├─ {YELLOW}attributes{RESET}: (none)")

        # Relations
        lines.append(f" ├─ {MAGENTA}relations{RESET}")
        if relations:
            for r in relations:
                lines.append(
                    f" │   ├─ {CYAN}{r['source']}{RESET} "
                    f"-[{MAGENTA}{r['relation']}{RESET}]-> "
                    f"{CYAN}{r['target']}{RESET}"
                )
        else:
            lines.append(" │   ├─ (none)")

        # Explanation (WHY reasoning)
        lines.append(f" └─ {GREEN}explanation{RESET}")
        if explain:
            lines.append(f"     ├─ {GREEN}human{RESET}: {explain.get('text','')}")
            lines.append(f"     ├─ {GREEN}rule{RESET}: {explain.get('rule','')}")
            lines.append(f"     ├─ {GREEN}confidence{RESET}: {explain.get('confidence',0)}")
            lines.append(f"     └─ {GREEN}evidence{RESET}:")
            for ev in explain.get("evidence", []):
                lines.append(f"         ├─ {ev}")
        else:
            lines.append("     └─ (none)")

        return lines

    # ------------------------------------------------------------
    # EXECUTE
    # ------------------------------------------------------------
    def execute(self, parsed):
        raw_entity = parsed.get("entity", None)
        entity = self._resolve_alias(raw_entity)

        log5(f"[KG_EXPLAIN] Explaining entity: {raw_entity} → resolved: {entity}")

        if not entity:
            return {
                "status": "error",
                "message": "Missing entity for KG_EXPLAIN",
                "raw_entity": raw_entity
            }

        # 1) entity data
        data = self.kg.get_entity(entity)
        if not data:
            return {
                "status": "not_found",
                "entity": entity,
                "message": f"Entity '{entity}' not found in Knowledge Graph."
            }

        # 2) relations (combined)
        relations = self.kg.get_relations(entity)

        # 3) WHY reasoning (full structured explanation)
        explain = self.why.explain_why(self.kg, entity, None)

        # 4) ASCII strom
        tree_lines = self._build_tree(entity, data, relations, explain)
        tree_text = "\n".join(tree_lines)

        # 5) JSON štruktúra
        return {
            "status": "ok",
            "entity": entity,
            "explanation": {
                "human": explain.get("text", ""),
                "evidence": explain.get("evidence", []),
                "rule": explain.get("rule", ""),
                "confidence": explain.get("confidence", 0.0)
            },
            "tree": tree_text,
            "attributes": data.get("attributes", {}),
            "relations": relations,
            "counts": {
                "attributes": len(data.get("attributes", {})),
                "relations": len(relations),
                "evidence": len(explain.get("evidence", []))
            }
        }
