from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5

class WorkflowStepKGPath5(WorkflowStepBase):
    """
    Workflow step: KG_PATH
    Computes the shortest path between two entities.
    Compatible with Unified KG Schema + KGQuery5 shortest-path.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_PATH")
        self.runtime = runtime
        self.kg = runtime.kg
        self.kg_query = runtime.kg_query

    # --------------------------------------------------------
    # INTERNAL NORMALIZER (deterministický, rovnaký ako KG_RELATE)
    # --------------------------------------------------------
    def _normalize(self, name: str) -> str:
        if not name:
            return ""

        n = str(name).strip().strip('"').lower()

        # odstránenie prefixov typu "reason.why moon" → "moon"
        if " " in n:
            parts = n.split()
            if parts[0].startswith("reason") or parts[0].startswith("kg") or parts[0] == "why":
                n = parts[-1]

        # odstránenie prefixov typu "reason.why.moon" → "moon"
        if "." in n:
            prefix, core = n.split(".", 1)
            if prefix in {"reason", "kg", "why"}:
                n = core

        if n.startswith("www."):
            n = n[4:]

        if "." in n:
            n = n.split(".", 1)[0]

        return n

    # --------------------------------------------------------
    # EXECUTE  (FINAL STABLE VERSION)
    # --------------------------------------------------------
    def execute(self, reasoning_output):
        args = reasoning_output.get("args", {}) or {}

        raw_source = (reasoning_output.get("entity") or "").strip()
        raw_target = (args.get("target") or "").strip()

        # NORMALIZÁCIA
        source = self._normalize(raw_source)
        target = self._normalize(raw_target)

        # --------------------------------------------------------
        # VALIDÁCIA
        # --------------------------------------------------------
        if not source or not target:
            return {
                "status": "error",
                "action": "KG_PATH",
                "message": "Both source and target entities are required."
            }

        # --------------------------------------------------------
        # EXISTENCIA ENTÍT
        # --------------------------------------------------------
        if source not in self.kg.entities:
            return {
                "status": "error",
                "action": "KG_PATH",
                "message": f"Source entity '{source}' not found."
            }

        if target not in self.kg.entities:
            return {
                "status": "error",
                "action": "KG_PATH",
                "message": f"Target entity '{target}' not found."
            }

        log5(f"[KG_PATH] Searching shortest path: {source} → {target}")

        # --------------------------------------------------------
        # SHORTEST PATH (Unified KG Schema)
        # --------------------------------------------------------
        path = self.kg_query.shortest_path(source, target)

        if not path:
            log5(f"[KG_PATH] No path found {source} → {target}")
            return {
                "status": "error",
                "action": "KG_PATH",
                "source": source,
                "target": target,
                "message": f"No path found between '{source}' and '{target}'."
            }

        log5(f"[KG_PATH] Path found: {path}")

        return {
            "status": "ok",
            "action": "KG_PATH",
            "source": source,
            "target": target,
            "path": path,
            "length": len(path),
            "message": f"Shortest path from '{source}' to '{target}'."
        }
