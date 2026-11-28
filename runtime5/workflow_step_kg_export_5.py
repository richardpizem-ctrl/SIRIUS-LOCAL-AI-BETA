from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5
from runtime5.kg_export_import_5 import KGExportImport5


class WorkflowStepKGExport5(WorkflowStepBase):
    """
    Workflow step: KG_EXPORT
    Unified KG Schema compatible.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_EXPORT")
        self.runtime = runtime
        self.kg = runtime.kg
        self.exporter = KGExportImport5(self.kg)

    def execute(self, reasoning_output):
        # KG entity = filename (may be None)
        filename = reasoning_output.get("entity")

        # DEFAULT EXPORT PATH SUPPORT
        if not filename or filename.strip() == "":
            filename = self.exporter.DEFAULT_EXPORT_PATH
            log5(f"[KG_EXPORT] No filename provided → using default: {filename}")

        log5(f"[KG_EXPORT] Exporting KG to {filename}")

        result = self.exporter.export_to_file(filename)

        if result.get("status") != "ok":
            return {
                "status": "error",
                "action": "KG_EXPORT",
                "message": f"Export failed: {result.get('error')}"
            }

        return {
            "status": "ok",
            "action": "KG_EXPORT",
            "message": f"Exported KG to {filename}",
            "entities": result.get("entities"),
            "relations": result.get("relations")
        }
