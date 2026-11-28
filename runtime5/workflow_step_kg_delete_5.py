from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5

class WorkflowStepKGDelete5(WorkflowStepBase):
    """
    KG_DELETE – odstráni celú entity z Knowledge Graphu.
    Plne kompatibilné s RuntimeCore 5.x, ReasoningEngine5 a Unified KG Schema.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_DELETE")
        self.runtime = runtime
        self.kg = runtime.kg

    # --------------------------------------------------------
    # NORMALIZER – rovnaký ako KG_SET / KG_UNSET / KG_VIEW / KG_QUERY
    # --------------------------------------------------------
    def _normalize(self, name: str) -> str:
        if not name:
            return ""
        n = str(name).strip().strip('"').lower()
        if n.startswith("www."):
            n = n[4:]
        if "." in n:
            n = n.split(".", 1)[0]
        return n

    # --------------------------------------------------------
    # EXECUTE – ReasoningEngine5 → reasoning_output
    # --------------------------------------------------------
    def execute(self, reasoning_output):
        try:
            raw_entity = (reasoning_output.get("entity") or "").strip()
            entity = self._normalize(raw_entity)

            log5(f"[KG_DELETE] Deleting entity: {entity}")

            # -----------------------------
            # VALIDÁCIA
            # -----------------------------
            if not entity:
                return {
                    "status": "error",
                    "action": "KG_DELETE",
                    "entity": entity,
                    "message": "KG DELETE requires entity."
                }

            # -----------------------------
            # ENTITY EXISTUJE?
            # -----------------------------
            if not self.kg.has_entity(entity):
                return {
                    "status": "error",
                    "action": "KG_DELETE",
                    "entity": entity,
                    "message": f"Entity '{entity}' not found."
                }

            # -----------------------------
            # DELETE ENTITY (Unified Schema)
            # -----------------------------
            self.kg.delete_entity(entity)

            log5(f"[KG_DELETE] Entity '{entity}' deleted.")

            return {
                "status": "ok",
                "action": "KG_DELETE",
                "entity": entity,
                "message": f"Entity '{entity}' deleted."
            }

        except Exception as e:
            log5(f"[KG_DELETE] ERROR: {e}")
            return {
                "status": "error",
                "action": "KG_DELETE",
                "message": f"KG_DELETE failed: {e}"
            }
