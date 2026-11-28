# SIRIUS LOCAL AI — KG_EXPLAIN_DEEP Workflow Step 5.x (FINAL STABLE VERSION)
# Deep explain + reasoning tree + multi-hop traversal + color ASCII

from runtime5.logging_5 import log5

# ANSI farby (fungujú v CMD aj Windows Terminal)
C_ENTITY = "\033[1;36m"   # cyan bold
C_ATTR   = "\033[0;33m"   # yellow
C_REL    = "\033[0;35m"   # magenta
C_REASON = "\033[0;32m"   # green
C_RESET  = "\033[0m"

class WorkflowStepKGExplainDeep5:
    """
    KG_EXPLAIN_DEEP:
    - základné vysvetlenie entity
    - multi-hop prechod cez všetky reachable entity
    - reasoning strom (dedukčné kroky)
    - farebný ASCII výstup
    - stabilná verzia kompatibilná s RuntimeCore 5.x
    """

    name = "KG_EXPLAIN_DEEP"

    def __init__(self, runtime):
        self.runtime = runtime
        self.kg = runtime.kg

        # RuntimeCore má kg_reasoner, nie reasoner
        self.reasoner = runtime.kg_reasoner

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
    # EXECUTE
    # ------------------------------------------------------------
    def execute(self, parsed):
        raw_entity = parsed.get("entity", None)
        entity = self._resolve_alias(raw_entity)

        log5(f"[KG_EXPLAIN_DEEP] Deep explanation for: {raw_entity} → {entity}")

        if not entity:
            return {
                "status": "error",
                "message": "Missing entity for KG_EXPLAIN_DEEP"
            }

        # 1) základné dáta
        root_data = self.kg.get_entity(entity)
        if not root_data:
            return {
                "status": "not_found",
                "entity": entity,
                "message": f"Entity '{entity}' not found."
            }

        root_relations = self.kg.get_relations(entity)

        # 2) reasoning (dedukcie)
        reasoning = self.reasoner.explain(entity)

        # 3) multi-hop traversal
        visited = set()
        deep_lines = []
        self._deep_walk(entity, 0, visited, deep_lines)

        # 4) farebný strom
        tree_lines = self._build_tree(entity, root_data, root_relations, reasoning, deep_lines)
        tree_text = "\n".join(tree_lines)

        return {
            "status": "ok",
            "entity": entity,
            "tree": tree_text,
            "root_attributes": root_data.get("attributes", {}),
            "root_relations": root_relations,
            "reasoning": reasoning,
            "deep_traversal": deep_lines,
            "deep_nodes_count": len(visited)
        }

    # ------------------------------------------------------------
    # MULTI-HOP TRAVERSAL (STABLE VERSION)
    # ------------------------------------------------------------
    def _deep_walk(self, entity: str, depth: int, visited: set, out_lines: list):
        if entity in visited:
            return
        visited.add(entity)

        indent = "  " * depth
        out_lines.append(f"{indent}{entity}")

        relations = self.kg.get_relations(entity)
        for rel in relations:
            src = rel.get("source", "?")
            r = rel.get("relation", "?")
            tgt = rel.get("target", "?")
            out_lines.append(f"{indent}  {src} -[{r}]-> {tgt}")
            self._deep_walk(tgt, depth + 1, visited, out_lines)

    # ------------------------------------------------------------
    # FAREBNÝ ASCII STROM (STABLE VERSION)
    # ------------------------------------------------------------
    def _build_tree(self, entity: str, data: dict, relations: list, reasoning: dict, deep_lines: list):
        lines = []

        # root
        lines.append(f"{C_ENTITY}{entity}{C_RESET}")

        # attributes
        attrs = data.get("attributes", {})
        if attrs:
            lines.append(f" ├─ {C_ATTR}attributes{C_RESET}")
            keys = list(attrs.keys())
            for i, key in enumerate(keys):
                val = attrs[key]
                prefix = " │   ├─" if i < len(keys) - 1 else " │   └─"
                lines.append(f"{prefix} {C_ATTR}{key}{C_RESET} = {val}")
        else:
            lines.append(f" ├─ {C_ATTR}attributes{C_RESET}: (none)")

        # relations
        if relations:
            lines.append(f" ├─ {C_REL}relations{C_RESET}")
            for i, rel in enumerate(relations):
                src = rel.get("source", "?")
                r = rel.get("relation", "?")
                tgt = rel.get("target", "?")
                prefix = " │   ├─" if i < len(relations) - 1 else " │   └─"
                lines.append(
                    f"{prefix} {C_ENTITY}{src}{C_RESET} "
                    f"-[{C_REL}{r}{C_RESET}]-> "
                    f"{C_ENTITY}{tgt}{C_RESET}"
                )
        else:
            lines.append(f" ├─ {C_REL}relations{C_RESET}: (none)")

        # reasoning
        if isinstance(reasoning, dict) and "steps" in reasoning:
            steps = reasoning["steps"]
            if steps:
                lines.append(f" ├─ {C_REASON}reasoning{C_RESET}")
                for i, step in enumerate(steps):
                    prefix = " │   ├─" if i < len(steps) - 1 else " │   └─"
                    lines.append(f"{prefix} {C_REASON}{step}{C_RESET}")
            else:
                lines.append(f" ├─ {C_REASON}reasoning{C_RESET}: (none)")
        else:
            lines.append(f" ├─ {C_REASON}reasoning{C_RESET}: (none)")

        # deep traversal
        if deep_lines:
            lines.append(f" └─ {C_ENTITY}deep_traversal{C_RESET}")
            for dl in deep_lines:
                lines.append(f"     {dl}")
        else:
            lines.append(f" └─ {C_ENTITY}deep_traversal{C_RESET}: (none)")

        return lines
