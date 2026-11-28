from runtime5.logging_5 import log5

class KG_REMOVE_RELATION:

    def __init__(self, runtime):
        self.runtime = runtime
        self.kg = runtime.kg

    # --------------------------------------------------------
    # NORMALIZER (rovnaký ako KG_RELATE / KG_RELATIONS)
    # --------------------------------------------------------
    def _normalize(self, name: str) -> str:
        if not name:
            return ""
        n = str(name).strip().strip('"').lower()

        # odstránenie prefixov typu reason.why moon → moon
        if " " in n:
            parts = n.split()
            if parts[0].startswith("reason") or parts[0].startswith("kg"):
                n = parts[-1]

        # odstránenie prefixov typu reason.why.moon → moon
        if "." in n:
            prefix, core = n.split(".", 1)
            if prefix in {"reason", "kg", "why"}:
                n = core

        return n

    # --------------------------------------------------------
    # EXECUTE (FINAL STABLE VERSION)
    # --------------------------------------------------------
    def execute(self, args):
        parsed = args.get("args", {}) or {}

        raw_source = parsed.get("source")
        raw_relation = parsed.get("relation")
        raw_target = parsed.get("target")

        # --------------------------------------------------------
        # VALIDÁCIA PRÍTOMNOSTI
        # --------------------------------------------------------
        if not raw_source or not raw_relation or not raw_target:
            return {
                "status": "error",
                "action": "KG_REMOVE_RELATION",
                "message": "Missing source/relation/target."
            }

        # --------------------------------------------------------
        # NORMALIZÁCIA
        # --------------------------------------------------------
        source = self._normalize(raw_source)
        relation = self._normalize(raw_relation)
        target = self._normalize(raw_target)

        if not source or not relation or not target:
            return {
                "status": "error",
                "action": "KG_REMOVE_RELATION",
                "source": source,
                "relation": relation,
                "target": target,
                "message": "Source, relation and target must be non-empty."
            }

        log5(f"[KG_REMOVE_RELATION] Removing relation: {source} -[{relation}]-> {target}")

        # --------------------------------------------------------
        # CHECK EXISTENCE BEFORE REMOVAL
        # --------------------------------------------------------
        exists = False
        for rel in self.kg.relations:
            if (
                rel.get("source", "").strip().lower() == source and
                rel.get("relation", "").strip().lower() == relation and
                rel.get("target", "").strip().lower() == target
            ):
                exists = True
                break

        if not exists:
            return {
                "status": "not_found",
                "action": "KG_REMOVE_RELATION",
                "source": source,
                "relation": relation,
                "target": target,
                "message": "Relation not found."
            }

        # --------------------------------------------------------
        # REMOVE RELATION (Unified KG Schema)
        # --------------------------------------------------------
        ok = self.kg.remove_relation(source, relation, target)

        if ok:
            log5(f"[KG_REMOVE_RELATION] Relation removed: {source} -[{relation}]-> {target}")
            return {
                "status": "ok",
                "action": "KG_REMOVE_RELATION",
                "source": source,
                "relation": relation,
                "target": target,
                "message": "Relation removed."
            }

        # fallback – nemalo by sa stať
        return {
            "status": "error",
            "action": "KG_REMOVE_RELATION",
            "source": source,
            "relation": relation,
            "target": target,
            "message": "Unexpected error removing relation."
        }
