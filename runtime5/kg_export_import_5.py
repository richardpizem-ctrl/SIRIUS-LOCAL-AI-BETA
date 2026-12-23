from runtime5.logging_5 import log5
from runtime5.error_handler_5 import ErrorHandler5
import json
from copy import deepcopy
import os
from pathlib import Path

RESERVED = {"attributes", "relations", "name"}  # interné kľúče KG schémy


class KGExportImport5:
    """
    Export / Import pre KnowledgeGraph (Unified Schema)
    - Dynamická relatívna cesta
    - Automatické vytváranie priečinkov pri zápise
    - Prepojenie priamo do kg.save() a kg.export_to_file()
    """

    # Dynamické určenie koreňového priečinka projektu
    BASE_DIR = Path(__file__).resolve().parent.parent
    DEFAULT_STORAGE_PATH = str(BASE_DIR / "data" / "autosave_kg.json")
    DEFAULT_FALLBACK_PATH = str(BASE_DIR / "autosave_kg.json")

    TESTDATA_PATH = str(BASE_DIR / "runtime5" / "testdata")
    DEBUG_FLAG = False

    def __init__(self, kg):
        self.kg = kg

        # Pripojenie metódy ukladania priamo do objektu KnowledgeGraph
        if not hasattr(self.kg, "export_to_file"):
            self.kg.export_to_file = self.export_to_file
        if not hasattr(self.kg, "save"):
            self.kg.save = self.export_to_file

    def _resolve_path(self, filename: str) -> str:
        """Vyrieši správnu absolútnu/relatívnu cestu k súboru."""
        if not filename or filename.strip() == "":
            return self.DEFAULT_STORAGE_PATH

        p = Path(filename)
        if not p.is_absolute():
            # Ak je zadané iba 'autosave_kg.json' bez priečinka
            if p.name == filename:
                return str(self.BASE_DIR / filename)
            return str(self.BASE_DIR / p)
        return str(p)

    def _import_relation(self, relation):
        """Keep metadata on the stored relation (also shared by relation_index)."""
        source, label, target = (relation.get(key) for key in ("source", "relation", "target"))
        if not source or not label or not target:
            return False
        if not self.kg.add_relation(source, label, target, record=relation):
            return False
        for stored in reversed(self.kg.relations):
            if (stored["source"].lower() == source.strip().lower()
                    and stored["relation"] == label
                    and stored["target"].lower() == target.strip().lower()):
                stored.update(deepcopy({key: value for key, value in relation.items()
                                        if key not in {"source", "relation", "target"}}))
                return True
        return False

    # ---------------------------------------------------------
    # DEBUG MODE – načítanie testovacích datasetov
    # ---------------------------------------------------------
    def load_testdata(self):
        if not self.DEBUG_FLAG:
            return

        log5("[KGExportImport5] DEBUG MODE → Loading testdata")

        if not os.path.isdir(self.TESTDATA_PATH):
            log5("[KGExportImport5] No testdata directory found.")
            return

        for file in os.listdir(self.TESTDATA_PATH):
            if not file.endswith(".json"):
                continue

            full_path = os.path.join(self.TESTDATA_PATH, file)
            log5(f"[KGExportImport5] Loading test dataset: {file}")

            try:
                with open(full_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                entities = data.get("entities", [])
                relations = data.get("relations", [])

                # LOAD ENTITIES
                for ent in entities:
                    name = ent.get("name")
                    attrs = ent.get("attributes", {})
                    if not name:
                        continue

                    self.kg.add_entity(name)

                    for key, value in attrs.items():
                        if key in RESERVED:
                            continue
                        self.kg.set_attribute(name, key, value)

                # LOAD RELATIONS
                for rel in relations:
                    src = rel.get("source")
                    relname = rel.get("relation")
                    tgt = rel.get("target")

                    if src and relname and tgt:
                        self._import_relation(rel)

                log5(f"[KGExportImport5] Loaded test dataset: {file}")

            except Exception as e:
                log5(f"[KGExportImport5] ERROR loading test dataset {file}: {e}")

    # ---------------------------------------------------------
    # EXPORT
    # ---------------------------------------------------------
    def export_to_file(self, filename: str = None):
        target_path = self._resolve_path(filename)

        try:
            # Automatické vytvorenie cieľového priečinka, ak neexistuje
            parent_dir = os.path.dirname(target_path)
            if parent_dir and not os.path.exists(parent_dir):
                os.makedirs(parent_dir, exist_ok=True)

            data = {
                "version": "5.x",
                "entities": {},
                "relations": []
            }

            for entity_name, entity in self.kg.entities.items():
                data["entities"][entity_name] = entity.get("attributes", {}) if isinstance(entity, dict) else {}

            for rel in getattr(self.kg, "relations", []):
                data["relations"].append(deepcopy(rel))

            if getattr(self.kg, "quality_quarantine", []):
                data["quality_quarantine"] = deepcopy(self.kg.quality_quarantine)
            with open(target_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            log5(f"[KGExportImport5] EXPORT OK → {target_path}")
            return {
                "status": "ok",
                "entities": len(self.kg.entities),
                "relations": len(self.kg.relations)
            }

        except Exception as e:
            log5(f"[KGExportImport5] EXPORT ERROR: {e}", level="ERROR")
            return {"status": "error", "error": str(e)}

    # ---------------------------------------------------------
    # IMPORT (produkčné dáta + voliteľné testdata)
    # ---------------------------------------------------------
    def export_exchange(self, language, graph_id='sirius_beta'):
        from runtime5.kg_exchange_5 import KGExchangeAdapter5
        return KGExchangeAdapter5(self.kg).export_exchange(language, graph_id)

    def preview_exchange(self, package, **options):
        from runtime5.kg_exchange_5 import KGExchangeAdapter5
        return KGExchangeAdapter5(self.kg).preview_exchange(package, **options)

    def import_exchange(self, package, **options):
        from runtime5.kg_exchange_5 import KGExchangeAdapter5
        return KGExchangeAdapter5(self.kg).import_exchange(package, **options)

    def import_from_file(self, filename: str = None):
        target_path = self._resolve_path(filename)

        # Ak predvolený súbor neexistuje, skús fallback priamo v koreni
        if not os.path.exists(target_path) and os.path.exists(self.DEFAULT_FALLBACK_PATH):
            target_path = self.DEFAULT_FALLBACK_PATH

        if not os.path.exists(target_path):
            log5(f"[KGExportImport5] Import target '{target_path}' does not exist yet. Starting fresh.")
            return {"status": "empty", "loaded_entities": 0, "loaded_relations": 0}

        try:
            with open(target_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            from runtime5.kg_quality_review import quarantine_records, is_quarantined
            incoming_review = quarantine_records(data)
            from runtime5.kg_quality_review import blocked_attribute
            if (any(is_quarantined(incoming_review, r) for r in self.kg.relations)
                    or any(blocked_attribute(incoming_review, name, key, value)
                           for name, entity in self.kg.entities.items()
                           for key, value in entity.get("attributes", {}).items())):
                raise ValueError("quarantine_requires_reviewed_replacement")
            for entry in incoming_review:
                if entry not in self.kg.quality_quarantine:
                    self.kg.quality_quarantine.append(entry)
            entities = data.get("entities", {})
            relations = [r for r in data.get("relations", [])
                         if not is_quarantined(self.kg.quality_quarantine, r)]

            # LOAD ENTITIES
            for name, attrs in entities.items():
                self.kg.add_entity(name)

                if isinstance(attrs, dict):
                    for key, value in attrs.items():
                        if key in RESERVED:
                            continue
                        self.kg.set_attribute(name, key, value)

            # LOAD RELATIONS
            loaded_relations = 0
            for rel in relations:
                src = rel.get("source")
                relname = rel.get("relation")
                tgt = rel.get("target")

                if src and relname and tgt:
                    if self._import_relation(rel):
                        loaded_relations += 1

            # DEBUG TESTDATA LOAD
            self.load_testdata()

            log5(
                f"[KGExportImport5] AUTOLOAD completed: "
                f"entities={len(entities)}, relations={loaded_relations}"
            )

            return {
                "status": "ok",
                "loaded_entities": len(entities),
                "loaded_relations": loaded_relations
            }

        except Exception as e:
            log5(f"[KGExportImport5] IMPORT ERROR: {e}", level="ERROR")
            return {"status": "error", "error": str(e)}