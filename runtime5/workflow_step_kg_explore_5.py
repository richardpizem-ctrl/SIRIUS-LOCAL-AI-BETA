from .logging_5 import log5

class WorkflowStepKGExplore5:
    """
    KG Explore – prieskum okolia entity (outbound + inbound relácie).
    Bez reasoning, čistý grafový pohľad.
    """

    def __init__(self, runtime):
        self.runtime = runtime
        self.kg = runtime.kg
        self.query = runtime.kg_query  # KGQuery modul

    # --------------------------------------------------------
    # ASCII STROM (bez reasoning)
    # --------------------------------------------------------
    def _ascii_tree(self, entity, outbound, inbound, traversal):
        """
        Vytvorí jednoduchý ASCII strom pre KG_EXPLORE.
        Bez reasoning, iba graf.
        """

        CYAN = "\x1b[1;36m"
        YELLOW = "\x1b[0;33m"
        MAGENTA = "\x1b[0;35m"
        GREEN = "\x1b[0;32m"
        RESET = "\x1b[0m"

        lines = []

        # Root
        lines.append(f"{CYAN}{entity}{RESET}")

        # Attributes
        attrs = self.kg.get_attributes(entity)
        if attrs:
            lines.append(f" ├─ {YELLOW}attributes{RESET}")
            for k, v in attrs.items():
                lines.append(f" │   └─ {YELLOW}{k}{RESET} = {v}")

        # Outbound
        lines.append(f" ├─ {MAGENTA}outbound{RESET}")
        if outbound:
            for r in outbound:
                lines.append(
                    f" │   └─ {CYAN}{r['source']}{RESET} "
                    f"-[{MAGENTA}{r['relation']}{RESET}]-> "
                    f"{CYAN}{r['target']}{RESET}"
                )
        else:
            lines.append(" │   └─ (none)")

        # Inbound
        lines.append(f" ├─ {MAGENTA}inbound{RESET}")
        if inbound:
            for r in inbound:
                lines.append(
                    f" │   └─ {CYAN}{r['source']}{RESET} "
                    f"-[{MAGENTA}{r['relation']}{RESET}]-> "
                    f"{CYAN}{r['target']}{RESET}"
                )
        else:
            lines.append(" │   └─ (none)")

        # Multi-hop traversal
        lines.append(f" └─ {GREEN}neighbors{RESET}")

        if traversal["levels"]:
            for lvl in traversal["levels"]:
                depth = lvl["depth"]
                nodes = lvl["nodes"]

                lines.append(f"     depth {depth}:")
                for n in nodes:
                    lines.append(f"       {CYAN}{n}{RESET}")
        else:
            lines.append("     (none)")

        return "\n".join(lines)

    # --------------------------------------------------------
    # EXECUTE
    # --------------------------------------------------------
    def execute(self, data):
        if data.get("technic"):
            from .TECHNIC import explore
            from .deterministic_synthesis import build_payload, render_surface

            language = data.get("language", "SK")
            result = explore(self.runtime.kg, data.get("entity"), language)
            if result.get("status") == "ok":
                payload = build_payload(result, language, uses_only=data.get("uses_only", False))
                result["structured_payload"] = payload
                synthesis = render_surface(payload)
                if synthesis:
                    heading = "Evidence synthesis" if language == "EN" else "Súhrn doložených faktov"
                    result["message"] += f"\n{heading}:\n{synthesis}"
            return result

        entity = data.get("entity")
        log5(f"[KG_EXPLORE] Exploring graph around: {entity}")

        # OUTBOUND
        outbound = self.kg.get_relations_outbound(entity)

        # INBOUND
        inbound = self.kg.get_relations_inbound(entity)

        # MULTI-HOP TRAVERSAL (max_depth=2)
        traversal = self.query.traverse_multi_hop(entity, max_depth=2)

        # ASCII strom
        ascii_tree = self._ascii_tree(entity, outbound, inbound, traversal)

        tree = {
            "entity": entity,
            "outbound": outbound,
            "inbound": inbound,
            "neighbors": traversal,
            "ascii": ascii_tree,
        }

        return {
            "status": "ok",
            "action": "KG_EXPLORE",
            "entity": entity,
            "tree": tree,
            "ascii": ascii_tree,
            "message": f"Graph exploration for '{entity}' completed.",
        }
