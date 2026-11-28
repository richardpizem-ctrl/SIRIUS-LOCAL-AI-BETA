import os
import json
from datetime import datetime
from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5
from runtime5.kg_export_import_5 import KGExportImport5


class WorkflowStepKGBackup5(WorkflowStepBase):
    """
    Workflow step: KG_BACKUP
    Creates a timestamped backup of the entire Knowledge Graph.
    Unified KG Schema compatible.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_BACKUP")
        self.runtime = runtime
        self.kg = runtime.kg
        self.exporter = KGExportImport5(self.kg)

        # Backup directory
        self.backup_dir = "backups"
        os.makedirs(self.backup_dir, exist_ok=True)

    def execute(self, reasoning_output):
        try:
            # Generate timestamp filename
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            filename = f"kg_backup_{timestamp}.json"
            full_path = os.path.join(self.backup_dir, filename)

            log5(f"[KG_BACKUP] Creating backup → {full_path}")

            # Use KGExportImport5 to export KG
            result = self.exporter.export_to_file(full_path)

            if result.get("status") != "ok":
                return {
                    "status": "error",
                    "action": "KG_BACKUP",
                    "message": f"Backup failed: {result.get('error')}"
                }

            log5(
                f"[KG_BACKUP] Backup completed: "
                f"entities={result.get('entities')}, "
                f"relations={result.get('relations')}"
            )

            return {
                "status": "ok",
                "action": "KG_BACKUP",
                "file": full_path,
                "message": "Knowledge Graph backup created.",
                "entities": result.get("entities"),
                "relations": result.get("relations")
            }

        except Exception as e:
            log5(f"[KG_BACKUP] ERROR: {e}")
            return {
                "status": "error",
                "action": "KG_BACKUP",
                "message": f"Backup failed: {e}"
            }
