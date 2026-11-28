from runtime5.logging_5 import log5

class WorkflowCompareStep5:
    """
    Workflow krok pre porovnanie dvoch entít v Knowledge Graph-e.
    """

    def __init__(self, runtime):
        self.runtime = runtime
        self.kg = runtime.kg

    def execute(self, payload, runtime):
        """
        payload obsahuje:
            payload["args"]["entity_a"]
            payload["args"]["entity_b"]
        """

        try:
            # args sa čítajú priamo z payload
            args = payload.get("args", {})

            entity_a = args.get("entity_a")
            entity_b = args.get("entity_b")

            log5(f"[WorkflowCompareStep5] Comparing '{entity_a}' vs '{entity_b}'")

            if not entity_a or not entity_b:
                return {
                    "status": "error",
                    "message": "COMPARE requires two entities."
                }

            # Načítanie entít z KG
            a_obj = self.kg.get_entity(entity_a)
            b_obj = self.kg.get_entity(entity_b)

            if not a_obj:
                return {"status": "error", "message": f"Entity '{entity_a}' not found."}

            if not b_obj:
                return {"status": "error", "message": f"Entity '{entity_b}' not found."}

            # ⭐ OPRAVA: KGEntity má .attributes, nie .keys()
            a_data = a_obj.attributes
            b_data = b_obj.attributes

            a_keys = set(a_data.keys())
            b_keys = set(b_data.keys())

            common = list(a_keys & b_keys)
            unique_a = list(a_keys - b_keys)
            unique_b = list(b_keys - a_keys)

            return {
                "status": "ok",
                "entity_a": entity_a,
                "entity_b": entity_b,
                "common_attributes": common,
                "unique_to_a": unique_a,
                "unique_to_b": unique_b,
                "a_data": a_data,
                "b_data": b_data
            }

        except Exception as e:
            return {
                "status": "error",
                "message": f"COMPARE step failed: {e}"
            }
