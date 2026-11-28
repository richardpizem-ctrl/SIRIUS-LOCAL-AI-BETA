# runtime5/workflow_step_kg_restore_5.py
# SIRIUS LOCAL AI — KG_RESTORE Workflow Step (Unified Schema Safe)

from __future__ import annotations

import os
from typing import Any, Dict, Optional
from runtime5.logging_5 import log5
from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.kg_export_import_5 import KGExportImport5


class WorkflowStepKGRestore5(WorkflowStepBase):
    """
    Workflow step: KG_RESTORE
    Restores the Knowledge Graph from the latest backup file.
    Unified KG Schema compatible.
    """

    name = "KG_RESTORE"

    def __init__(self, runtime=None):
        try:
            super().__init__(name="KG_RESTORE")
        except TypeError:
            super().__init__()
        self.runtime = runtime
        self.backup_dir = os.path.join(os.getcwd(), "backups")

    @property
    def kg(self):
        if self.runtime and hasattr(self.runtime, "kg"):
            return self.runtime.kg
        return None

    def execute(self, reasoning_output: Optional[Dict[str, Any]] = None, runtime: Optional[Any] = None) -> Dict[str, Any]:
        target_runtime = runtime or self.runtime
        active_kg = getattr(target_runtime, "kg", None) or self.kg

        if not active_kg:
            return {
                "status": "error",
                "action": "KG_RESTORE",
                "message": "SIRIUS: Knowledge Graph nie je inicializovaný.",
            }

        try:
            # Overenie existencie adresára so zálohami
            if not os.path.exists(self.backup_dir):
                return {
                    "status": "error",
                    "action": "KG_RESTORE",
                    "message": f"SIRIUS: Priečinok so zálohami '{self.backup_dir}' neexistuje.",
                }

            files = [
                f for f in os.listdir(self.backup_dir)
                if (f.startswith("kg_backup_") or f.startswith("backup_")) and f.endswith(".json")
            ]

            if not files:
                return {
                    "status": "error",
                    "action": "KG_RESTORE",
                    "message": "SIRIUS: V záložnom priečinku sa nenašli žiadne súbory záloh.",
                }

            # Najnovšia záloha podľa názvu (časovej pečiatky)
            files.sort(reverse=True)
            newest = files[0]
            full_path = os.path.join(self.backup_dir, newest)

            log5(f"[KG_RESTORE] Restoring KG from {full_path}")

            # Bezpečné načítanie cez unifikovaný importér
            importer = KGExportImport5(active_kg)
            res = importer.import_from_file(full_path)

            if res.get("status") != "ok":
                return {
                    "status": "error",
                    "action": "KG_RESTORE",
                    "file": full_path,
                    "message": f"SIRIUS: Import zálohy zlyhal: {res.get('message', 'Neznáma chyba')}",
                }

            # Synchronizácia a zápis do aktívneho autosave_kg.json
            if target_runtime and hasattr(target_runtime, "autosave_kg"):
                target_runtime.autosave_kg()
            elif hasattr(active_kg, "save_to_file"):
                active_kg.save_to_file("autosave_kg.json")

            entities_count = len(getattr(active_kg, "entities", {}))
            all_relations = getattr(active_kg, "relations", [])
            if not all_relations and hasattr(active_kg, "get_all_relations"):
                all_relations = active_kg.get_all_relations()
            relations_count = len(all_relations or [])

            log5(
                f"[KG_RESTORE] Restore completed successfully: "
                f"entities={entities_count}, relations={relations_count}"
            )

            msg = (
                f"SIRIUS: Znalostný graf bol úspešne obnovený zo zálohy '{newest}'.\n"
                f"• Načítaných entít: {entities_count}\n"
                f"• Načítaných relácií: {relations_count}"
            )

            return {
                "status": "ok",
                "action": "KG_RESTORE",
                "file": full_path,
                "entities": entities_count,
                "relations": relations_count,
                "summary": msg,
                "message": msg,
            }

        except Exception as e:
            log5(f"[KG_RESTORE] ERROR: {e}")
            return {
                "status": "error",
                "action": "KG_RESTORE",
                "message": f"SIRIUS: Zlyhanie obnovy grafu: {e}",
            }