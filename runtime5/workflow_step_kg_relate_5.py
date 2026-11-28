from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5


class WorkflowStepKGRelate5(WorkflowStepBase):
    """
    KG_RELATE – stabilná verzia s okamžitou perzistenciou (Autosave)
    - pridáva vzťah medzi dvoma entitami
    - používa Unified KG Schema
    - deterministické správanie
    - okamžitý zápis do autosave_kg.json po každej zmene
    """

    name = "KG_RELATE"

    def __init__(self, runtime):
        super().__init__(name="KG_RELATE")
        self.runtime = runtime
        self.kg = runtime.kg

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

    # --------------------------------------------------------
    # NORMALIZER ENTITY
    # --------------------------------------------------------
    def _normalize_entity(self, name: str) -> str:
        if not name:
            return ""

        n = str(name).strip().strip('"').lower()

        # odstránenie prefixov typu reason.why / kg.relate / why.moon
        if "." in n:
            prefix, core = n.split(".", 1)
            if prefix in {"reason", "kg", "why", "relate"}:
                n = core

        # odstránenie prefixov typu "reason.why moon"
        if " " in n:
            parts = n.split()
            if len(parts) >= 2 and parts[0] in {"reason", "kg", "why", "relate"}:
                n = parts[-1]

        if n.startswith("www."):
            n = n[4:]

        if "." in n:
            n = n.split(".", 1)[0]

        return self.alias_map.get(n, n)

    # --------------------------------------------------------
    # NORMALIZER RELATION
    # --------------------------------------------------------
    def _normalize_relation(self, rel: str) -> str:
        if not rel:
            return ""
        r = str(rel).strip().strip('"').lower()

        # odstránenie prefixov typu reason.why / kg.relate
        if "." in r:
            prefix, core = r.split(".", 1)
            if prefix in {"reason", "kg", "why", "relate"}:
                r = core

        return r

    # --------------------------------------------------------
    # AUTOSAVE TRIGGER (Okamžitá perzistencia do autosave_kg.json)
    # --------------------------------------------------------
    def _trigger_autosave(self):
        """
        Dynamicky uklada do autosave_kg.json alebo autosave_kg_en.json
        podla aktualne aktivneho grafu (SK/EN).
        """
        if hasattr(self.runtime, 'autosave_kg'):
            try:
                self.runtime.autosave_kg()
                return
            except Exception as e:
                log5(f'[KG_RELATE] Autosave via runtime.autosave_kg failed: {e}', level='WARN')

        # Fallback pre priamy zapis
        is_en = getattr(self.runtime, 'kg', None) is getattr(self.runtime, 'kg_en', object())
        target_file = 'autosave_kg_en.json' if is_en else 'autosave_kg.json'

        exp_imp = getattr(self.runtime, 'kg_export_import', None) or getattr(self.runtime, 'export_import', None)
        if exp_imp:
            for m in ['export_to_file', 'save_to_file', 'save', 'export_kg']:
                if hasattr(exp_imp, m):
                    try:
                        getattr(exp_imp, m)(target_file)
                        log5(f'[KG_RELATE] [AUTOSAVE] Graph state persisted to \'{target_file}\'.')
                        return
                    except TypeError:
                        getattr(exp_imp, m)()
                        log5(f'[KG_RELATE] [AUTOSAVE] Graph state persisted to \'{target_file}\'.')
                        return
                    except Exception:
                        pass

        if hasattr(self.kg, 'export_to_file'):
            try:
                self.kg.export_to_file(target_file)
                log5(f'[KG_RELATE] [AUTOSAVE] Graph state persisted to \'{target_file}\'.')
                return
            except Exception:
                pass

        log5('[KG_RELATE] [AUTOSAVE] No suitable save method resolved on KG core.', level='WARN')

    def execute(self, data):
        log5(f"[KG_RELATE] RAW DATA = {data}")

        args = data.get("args", {}) or {}

        # PRIMARY SOURCE (InputParser5)
        raw_source = args.get("source") or data.get("entity")
        raw_relation = args.get("relation")
        raw_target = args.get("target")

        # --------------------------------------------------------
        # VALIDÁCIA PRÍTOMNOSTI
        # --------------------------------------------------------
        if not raw_source or not raw_relation or not raw_target:
            return {
                "status": "error",
                "action": "KG_RELATE",
                "message": "Missing source/relation/target."
            }

        # NORMALIZÁCIA
        source = self._normalize_entity(raw_source)
        relation = self._normalize_relation(raw_relation)
        target = self._normalize_entity(raw_target)

        # --------------------------------------------------------
        # SILNÁ VALIDÁCIA
        # --------------------------------------------------------
        if not source or not relation or not target:
            return {
                "status": "error",
                "action": "KG_RELATE",
                "source": source,
                "relation": relation,
                "target": target,
                "message": "Source, relation and target must be non-empty."
            }

        if relation in {"", " ", "null", "none"}:
            return {
                "status": "error",
                "action": "KG_RELATE",
                "source": source,
                "relation": relation,
                "target": target,
                "message": "Invalid relation name."
            }

        # --------------------------------------------------------
        # AUTO-CREATE ENTITIES
        # --------------------------------------------------------
        if not self.kg.has_entity(source):
            log5(f"[KG_RELATE] Creating entity '{source}'")
            self.kg.add_entity(source)

        if not self.kg.has_entity(target):
            log5(f"[KG_RELATE] Creating entity '{target}'")
            self.kg.add_entity(target)

        # --------------------------------------------------------
        # DUPLICITY CHECK (FULL DEDUP)
        # --------------------------------------------------------
        for rel in self.kg.relations:
            if (
                rel.get("source", "").strip().lower() == source
                and rel.get("relation") == relation
                and rel.get("target", "").strip().lower() == target
            ):
                log5(f"[KG_RELATE] Relation already exists → SKIPPING")
                return {
                    "status": "ok",
                    "action": "KG_RELATE",
                    "source": source,
                    "relation": relation,
                    "target": target,
                    "message": f"Relation already exists: {source} -[{relation}]-> {target}"
                }

        # --------------------------------------------------------
        # ADD RELATION & TRIGGER AUTOSAVE
        # --------------------------------------------------------
        log5(f"[KG_RELATE] Adding relation: {source} -[{relation}]-> {target}")
        self.kg.add_relation(source, relation, target)

        # Okamžitý deterministický zápis na disk
        self._trigger_autosave()

        return {
            "status": "ok",
            "action": "KG_RELATE",
            "source": source,
            "relation": relation,
            "target": target,
            "message": f"Relation added: {source} -[{relation}]-> {target}"
        }