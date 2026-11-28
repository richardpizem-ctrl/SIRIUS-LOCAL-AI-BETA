from runtime5.logging_5 import log5

class WorkflowStepKGUnset5:
    """
    KG_UNSET – odstráni atribút entity v Knowledge Graph.
    """

    def __init__(self, runtime=None):
        self.runtime = runtime
        log5("[KG_UNSET] Initialized KG_UNSET step")

    def execute(self, data):
        log5(f"[KG_UNSET] RAW DATA = {data}")

        args = data.get("args", {})
        entity = args.get("entity")
        attribute = args.get("attribute")

        if not entity:
            return {
                "status": "error",
                "message": "Missing entity for KG_UNSET"
            }

        if not attribute:
            return {
                "status": "error",
                "entity": entity,
                "message": "Missing attribute for KG_UNSET"
            }

        kg = self.runtime.kg

        # Ak entita neexistuje
        if not kg.exists(entity):
            return {
                "status": "error",
                "entity": entity,
                "message": f"Entity '{entity}' does not exist."
            }

        # Ak atribút neexistuje
        attributes = kg.get_attributes(entity)
        if attribute not in attributes:
            return {
                "status": "error",
                "entity": entity,
                "attribute": attribute,
                "message": f"Attribute '{attribute}' does not exist for entity '{entity}'."
            }

        # Odstránenie atribútu
        kg.unset_attribute(entity, attribute)

        log5(f"[KG_UNSET] Attribute '{attribute}' removed from '{entity}'")

        return {
            "status": "ok",
            "action": "KG_UNSET",
            "entity": entity,
            "attribute": attribute,
            "message": f"Attribute '{attribute}' removed from '{entity}'."
        }
