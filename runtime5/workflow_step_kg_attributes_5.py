from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5

class WorkflowStepKGAttributes5(WorkflowStepBase):
    """
    Workflow step: KG_ATTRIBUTES
    Returns all attributes of a given entity.
    Compatible with Unified KG Schema.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_ATTRIBUTES")
        self.runtime = runtime
        self.kg = runtime.kg

    # --------------------------------------------------------
    # NORMALIZER (rovnaký ako KG_RELATE / KG_QUERY / KG_PATH)
    # --------------------------------------------------------
    def _normalize(self, name: str) -> str:
        if not name:
            return ""

        n = str(name).strip().strip('"').lower()

        # odstránenie prefixov typu "reason.why moon" → "moon"
        if " " in n:
            parts = n.split()
            if parts[0].startswith("reason") or parts[0].startswith("kg") or parts[0] == "why":
                n = parts[-1]

        # odstránenie prefixov typu "reason.why.moon" → "moon"
        if "." in n:
            prefix, core = n.split(".", 1)
            if prefix in {"reason", "kg", "why"}:
                n = core

        if n.startswith("www."):
            n = n[4:]

        if "." in n:
            n = n.split(".", 1)[0]

        return n

    # --------------------------------------------------------
    # EXECUTE (FINAL STABLE VERSION)
    # --------------------------------------------------------
    def execute(self, reasoning_output):
        raw_entity = reasoning_output.get("entity")
        entity = self._normalize(raw_entity)

        log5(f"[KG_ATTRIBUTES] Getting attributes for entity: {raw_entity} → {entity}")

        if not entity:
            return {
                "status": "error",
                "action": "KG_ATTRIBUTES",
                "message": "No entity provided."
            }

        try:
            # Unified KG Schema: entity.attributes = dict
            ent = self.kg.get_entity(entity)
            if not ent:
                return {
                    "status": "not_found",
                    "action": "KG_ATTRIBUTES",
                    "entity": entity,
                    "attributes": {},
                    "message": f"Entity '{entity}' not found in KG."
                }

            attributes = ent.get("attributes", {}) or {}

            return {
                "status": "ok",
                "action": "KG_ATTRIBUTES",
                "entity": entity,
                "attributes": attributes,
                "count": len(attributes),
                "message": f"Entity '{entity}' has {len(attributes)} attributes."
            }

        except Exception as e:
            return {
                "status": "error",
                "action": "KG_ATTRIBUTES",
                "entity": entity,
                "message": str(e)
            }
