from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5

class WorkflowStepKGGet5(WorkflowStepBase):
    """
    KG_GET – vráti hodnotu jedného atribútu entity.
    Plne kompatibilné s Unified KG Schema.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_GET")
        self.runtime = runtime
        self.kg = runtime.kg

    # --------------------------------------------------------
    # NORMALIZER – rovnaký ako KG_SET / KG_UNSET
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
            # SAFE ENTITY READ
            raw_entity = reasoning_output.get("entity")
            if raw_entity is None:
                entity = ""
            else:
                entity = self._normalize(str(raw_entity).strip())

            # SAFE ARGS READ
            args = reasoning_output.get("args", {})
            key = args.get("attribute") or args.get("key")

            log5(f"[KG_GET] DEBUG → entity={entity}, key={key}")

            # -----------------------------
            # VALIDÁCIA
            # -----------------------------
            if not entity or not key:
                return {
                    "status": "error",
                    "action": "KG_GET",
                    "entity": entity,
                    "key": key,
                    "message": "KG GET requires entity and key."
                }

            # -----------------------------
            # ENTITY EXISTUJE?
            # -----------------------------
            if not self.kg.has_entity(entity):
                return {
                    "status": "error",
                    "action": "KG_GET",
                    "entity": entity,
                    "key": key,
                    "message": f"Entity '{entity}' not found."
                }

            # -----------------------------
            # Unified Schema: entity = dict of attributes
            # -----------------------------
            attrs = self.kg.entities.get(entity, {})
            value = attrs.get(key)

            if value is None:
                return {
                    "status": "error",
                    "action": "KG_GET",
                    "entity": entity,
                    "key": key,
                    "message": f"Attribute '{key}' not found on '{entity}'."
                }

            log5(f"[KG_GET] RESULT → {entity}.{key} = {value}")

            return {
                "status": "ok",
                "action": "KG_GET",
                "entity": entity,
                "key": key,
                "value": value,
                "message": f"{entity}.{key} = {value}"
            }

        except Exception as e:
            log5(f"[KG_GET] ERROR: {e}")
            return {
                "status": "error",
                "action": "KG_GET",
                "message": f"KG_GET failed: {e}"
            }
