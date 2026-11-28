from runtime5.logging_5 import log5
from runtime5.kg_export_import_5 import KGExportImport5


class SystemHooks5:
    """
    Lightweight system hook layer for Runtime 5.x.
    Provides:
    - degraded mode notifications
    - recovery notifications
    - error notifications
    - autosave on shutdown
    """

    @staticmethod
    def on_error(message: str):
        """
        Triggered whenever an error is recorded.
        """
        log5(f"[SystemHooks5] ERROR HOOK: {message}")

    @staticmethod
    def on_degraded():
        """
        Triggered when Runtime enters degraded mode.
        """
        log5("[SystemHooks5] ENTERING DEGRADED MODE")

    @staticmethod
    def on_recovery():
        """
        Triggered when Runtime exits degraded mode.
        """
        log5("[SystemHooks5] RECOVERY: Runtime back to normal state")

    # --------------------------------------------------------
    # AUTOSAVE — called when Runtime shuts down
    # --------------------------------------------------------
    @staticmethod
    def on_shutdown(runtime):
        try:
            kg_sk = getattr(runtime, "kg_sk", None) or getattr(runtime, "kg", None)
            if kg_sk:
                exp_sk = KGExportImport5(kg_sk)
                res_sk = exp_sk.export_to_file("autosave_kg.json")
                log5(f"[SystemHooks5] AUTOSAVE completed: autosave_kg.json ({res_sk.get('entities', 0)} entit, {res_sk.get('relations', 0)} relacii)")
            kg_en = getattr(runtime, "kg_en", None)
            if kg_en:
                exp_en = KGExportImport5(kg_en)
                res_en = exp_en.export_to_file("autosave_kg_en.json")
                log5(f"[SystemHooks5] AUTOSAVE completed: autosave_kg_en.json ({res_en.get('entities', 0)} entit, {res_en.get('relations', 0)} relacii)")
        except Exception as e:
            log5(f"[SystemHooks5] AUTOSAVE ERROR: {e}")
