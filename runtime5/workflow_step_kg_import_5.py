import json
import os
from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5
from runtime5.kg_export_import_5 import KGExportImport5


class WorkflowStepKGImport5(WorkflowStepBase):
    """
    Workflow step: KG_IMPORT
    Unified KG Schema compatible.
    Supports default import from autosave_kg.json.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_IMPORT")
        self.runtime = runtime
        self.kg = runtime.kg
        self.importer = KGExportImport5(self.kg)

    def execute(self, reasoning_output):
        try:
            # SAFE ENTITY READ (fix for NoneType)
            raw_filename = reasoning_output.get("entity")

            if raw_filename is None:
                filename = ""
            else:
                filename = str(raw_filename).strip()

            # DEFAULT IMPORT PATH SUPPORT
            if filename == "":
                filename = self.importer.DEFAULT_IMPORT_PATH
                log5(f"[KG_IMPORT] No filename provided → using default: {filename}")

            path = filename

            # Check existence
            if not os.path.exists(path):
                return {
                    "status": "error",
                    "action": "KG_IMPORT",
                    "message": f"File not found: {path}"
                }

            # Load JSON
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Reset KG
            self.kg.entities.clear()
            self.kg.relations.clear()

            # Load entities (Unified Schema)
            for name, attrs in data.get("entities", {}).items():
                self.kg.add_entity(name)
                for key, value in attrs.items():
                    self.kg.set_attribute(name, key, value)

            # Load relations (Unified Schema)
            loaded_relations = 0
            for rel in data.get("relations", []):
                src = rel.get("source")
                relname = rel.get("relation")
                tgt = rel.get("target")

                if src and relname and tgt:
                    self.kg.add_relation(src, relname, tgt)
                    loaded_relations += 1

            log5(
                f"[KG_IMPORT] Import completed: "
                f"entities={len(data.get('entities', {}))}, "
                f"relations={loaded_relations}"
            )

            return {
                "status": "ok",
                "action": "KG_IMPORT",
                "file": path,
                "message": "Knowledge Graph successfully imported.",
                "entities": len(data.get("entities", {})),
                "relations": loaded_relations
            }

        except Exception as e:
            log5(f"[KG_IMPORT] ERROR: {e}")
            return {
                "status": "error",
                "action": "KG_IMPORT",
                "message": f"Import failed: {e}"
            }
