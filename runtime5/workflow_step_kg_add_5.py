from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.kg.kg_core_5 import KnowledgeGraph5
from runtime5.kg.kg_query_5 import KGQuery5
from runtime5.logging_5 import log5

class WorkflowStepKGAdd5(WorkflowStepBase):
    """
    Workflow step: KG_ADD (komfortné príkazy)
    Adds:
    - entity
    - attribute (optional)
    - relation (optional)
    Compatible with Unified KG Schema + ReasoningEngine5 parsed fields.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_ADD")
        self.runtime = runtime
        self.kg = runtime.kg
        self.kg_query = KGQuery5(self.kg)

    # --------------------------------------------------------
    # NORMALIZER (rovnaký ako KG_PATH / KG_QUERY / KG_REMOVE)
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
    # EXECUTE
    # --------------------------------------------------------
    def execute(self, data):
        """
        ReasoningEngine5 poskytuje:
        - parsed_entity
        - parsed_attribute
        - parsed_value
        - parsed_relation
        - parsed_target
        """

        # ENTITY
        raw_entity = (
            data.get("parsed_entity")
            or data.get("entity")
            or ""
        ).strip()

        entity = self._normalize(raw_entity)

        if not entity:
            return {
                "status": "error",
                "action": "KG_ADD",
                "message": "Entity name is required."
            }

        # ATTRIBUTE
        attribute = (
            data.get("parsed_attribute")
            or data.get("attribute")
            or None
        )

        value = (
            data.get("parsed_value")
            or data.get("value")
            or None
        )

        # RELATION
        relation = (
            data.get("parsed_relation")
            or data.get("relation")
            or None
        )

        raw_target = (
            data.get("parsed_target")
            or data.get("target")
            or ""
        ).strip()

        target = self._normalize(raw_target)

        # --------------------------------------------------------
        # CREATE ENTITY IF NOT EXISTS
        # --------------------------------------------------------
        created_entity = False

        if entity not in self.kg.entities:
            self.kg.entities[entity] = {
                "name": entity,
                "attributes": {}
            }
            created_entity = True
            log5(f"[KG_ADD] Created new entity '{entity}'")

        # --------------------------------------------------------
        # ADD ATTRIBUTE
        # --------------------------------------------------------
        added_attribute = False

        if attribute and value is not None:
            self.kg.entities[entity]["attributes"][attribute] = value
            added_attribute = True
            log5(f"[KG_ADD] Added attribute '{attribute}' = '{value}' to '{entity}'")

        # --------------------------------------------------------
        # ADD RELATION
        # --------------------------------------------------------
        added_relation = False

        if relation and target:
            count_before = len(self.kg.relations)
            if not self.kg.add_relation(entity, relation, target):
                return {"status": "error", "action": "KG_ADD", "entity": entity,
                        "message": "Could not add the relation."}
            added_relation = len(self.kg.relations) > count_before

        # --------------------------------------------------------
        # FINAL OUTPUT
        # --------------------------------------------------------
        return {
            "status": "ok",
            "action": "KG_ADD",
            "entity": entity,
            "created_entity": created_entity,
            "added_attribute": added_attribute,
            "added_relation": added_relation,
            "message": (
                f"KG_ADD completed for '{entity}'. "
                f"Created={created_entity}, "
                f"Attribute={added_attribute}, "
                f"Relation={added_relation}."
            )
        }
