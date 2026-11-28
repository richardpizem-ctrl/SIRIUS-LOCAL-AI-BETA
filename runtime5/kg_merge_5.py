# runtime5/workflow_steps/kg_comfort/KG_MERGE_5.py
from runtime5.logging_5 import log5


class KGMerge5:
    """
    KG_MERGE – bezstratovo zlúči dve entity do jednej.
    Presun atribútov (bilingválne oddelenie), inbound/outbound relácií,
    a premena zdrojovej entity na funkčný alias.
    Kompatibilné s Unified KG Schema a RuntimeCore 5.x.
    """

    def __init__(self, runtime):
        self.runtime = runtime
        self.kg = runtime.kg

    def _normalize(self, name: str) -> str:
        if not name:
            return ""
        n = str(name).strip().strip('"\'').lower()
        if n.startswith("www."):
            n = n[4:]
        if "." in n:
            n = n.split(".", 1)[0]
        return n

    def _entity_exists(self, ent: str) -> bool:
        if hasattr(self.kg, "has_entity"):
            return bool(self.kg.has_entity(ent))
        all_ents = getattr(self.kg, "entities", {})
        if isinstance(all_ents, dict):
            return ent in all_ents
        return False

    def merge(self, source: str, target: str):
        src = self._normalize(source)
        tgt = self._normalize(target)

        log5(f"[KG_MERGE] Merging '{src}' → '{tgt}'")

        # -----------------------------
        # VALIDÁCIA
        # -----------------------------
        if not src or not tgt:
            return {
                "status": "error",
                "action": "KG_MERGE",
                "source": src,
                "target": tgt,
                "message": "KG MERGE requires source and target."
            }

        if src == tgt:
            return {
                "status": "error",
                "action": "KG_MERGE",
                "source": src,
                "target": tgt,
                "message": "Source and target cannot be the same."
            }

        if not self._entity_exists(src):
            return {
                "status": "error",
                "action": "KG_MERGE",
                "source": src,
                "target": tgt,
                "message": f"Source entity '{src}' not found."
            }

        if not self._entity_exists(tgt):
            return {
                "status": "error",
                "action": "KG_MERGE",
                "source": src,
                "target": tgt,
                "message": f"Target entity '{tgt}' not found."
            }

        # -----------------------------
        # BEZSTRATOVÝ PRESUN ATRIBÚTOV
        # -----------------------------
        src_attrs = {}
        tgt_attrs = {}
        if hasattr(self.kg, "get_attributes"):
            src_attrs = self.kg.get_attributes(src) or {}
            tgt_attrs = self.kg.get_attributes(tgt) or {}
        elif hasattr(self.kg, "entities") and isinstance(self.kg.entities, dict):
            src_attrs = self.kg.entities.get(src, {}).get("attributes", {})
            tgt_attrs = self.kg.entities.get(tgt, {}).get("attributes", {})

        for key, value in src_attrs.items():
            if key == "zhrnutie":
                if "zhrnutie" in tgt_attrs and tgt_attrs["zhrnutie"] != value:
                    self.kg.set_attribute(tgt, "zhrnutie_alt", value)
                else:
                    self.kg.set_attribute(tgt, key, value)
            elif key == "vyskyt":
                existing_hab = tgt_attrs.get("vyskyt", "")
                blocked = ("neznámy", "unknown", "nešpecifikovaný", "unspecified")
                if existing_hab and existing_hab not in blocked:
                    if value not in existing_hab and value not in blocked:
                        self.kg.set_attribute(tgt, "vyskyt", f"{existing_hab}, {value}")
                else:
                    self.kg.set_attribute(tgt, "vyskyt", value)
            else:
                if key not in tgt_attrs:
                    self.kg.set_attribute(tgt, key, value)
            log5(f"[KG_MERGE] Attribute handled: {src}.{key} → {tgt}")

        # -----------------------------
        # PRESUN RELÁCIÍ CEZ ALL_RELATIONS
        # -----------------------------
        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        moved_out = 0
        moved_in = 0

        if hasattr(self.kg, "add_relation"):
            for r in list(all_relations):
                s = str(r.get("source", "")).strip().lower()
                t = str(r.get("target", "")).strip().lower()
                rel = str(r.get("relation", "")).strip().lower()

                if s == src and t != tgt:
                    self.kg.add_relation(tgt, rel, t)
                    moved_out += 1
                    log5(f"[KG_MERGE] Outbound relation moved: {tgt} -[{rel}]-> {t}")

                if t == src and s != tgt:
                    self.kg.add_relation(s, rel, tgt)
                    moved_in += 1
                    log5(f"[KG_MERGE] Inbound relation moved: {s} -[{rel}]-> {tgt}")

        # -----------------------------
        # ODSTRÁNENIE STARÉHO UZLA A VYTVORENIE KANONICKÉHO ALIASU
        # -----------------------------
        if hasattr(self.kg, "remove_entity"):
            self.kg.remove_entity(src)
        elif hasattr(self.kg, "delete_entity"):
            self.kg.delete_entity(src)
        elif hasattr(self.kg, "entities") and isinstance(self.kg.entities, dict):
            if src in self.kg.entities:
                del self.kg.entities[src]

        if hasattr(self.kg, "add_entity"):
            self.kg.add_entity(src)
        self.kg.set_attribute(src, "type", "alias")

        if hasattr(self.kg, "add_relation"):
            self.kg.add_relation(src, "alias", tgt)

        log5(f"[KG_MERGE] Converted {src} to alias pointing to {tgt}")

        if hasattr(self.runtime, "autosave_kg"):
            self.runtime.autosave_kg()

        return {
            "status": "ok",
            "action": "KG_MERGE",
            "source": src,
            "target": tgt,
            "moved_attributes": len(src_attrs),
            "moved_outbound_relations": moved_out,
            "moved_inbound_relations": moved_in,
            "message": f"Merged '{src}' into '{tgt}'. Created alias link."
        }


class WorkflowStepKGMerge5:
    """Wrapper krok pre začlenenie do WorkflowEngine5."""

    def __init__(self, runtime):
        self.runtime = runtime
        self.engine = KGMerge5(runtime)

    def execute(self, context: dict) -> dict:
        args = context.get("args", {})
        source = args.get("source") or args.get("src") or context.get("source")
        target = args.get("target") or args.get("tgt") or context.get("target")
        return self.engine.merge(source, target)