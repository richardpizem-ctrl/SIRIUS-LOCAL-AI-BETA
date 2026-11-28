from runtime5.logging_5 import log5

class WorkflowStepKGRename5:
    """
    KG_RENAME – premenuje entitu v Knowledge Graph.
    """

    def __init__(self, runtime=None):
        self.runtime = runtime
        log5("[KG_RENAME] Initialized KG_RENAME step")

    def execute(self, data):
        log5(f"[KG_RENAME] RAW DATA = {data}")

        args = data.get("args", {})
        old = args.get("old")
        new = args.get("new")

        if not old or not new:
            return {
                "status": "error",
                "message": "Missing old/new entity name for KG_RENAME"
            }

        kg = self.runtime.kg

        if not kg.exists(old):
            return {
                "status": "error",
                "entity": old,
                "message": f"Entity '{old}' does not exist."
            }

        if kg.exists(new):
            return {
                "status": "error",
                "entity": new,
                "message": f"Entity '{new}' already exists."
            }

        kg.rename_entity(old, new)

        log5(f"[KG_RENAME] Renamed '{old}' → '{new}'")

        return {
            "status": "ok",
            "action": "KG_RENAME",
            "old": old,
            "new": new,
            "message": f"Entity '{old}' renamed to '{new}'."
        }
