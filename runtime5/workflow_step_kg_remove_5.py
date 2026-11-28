from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5

class WorkflowStepKGRemove5(WorkflowStepBase):
    """
    Workflow step: KG_REMOVE
    Removes an entity from the Knowledge Graph:
    - deletes the entity
    - deletes all outgoing relations
    - deletes all incoming relations
    Compatible with Unified KG Schema.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_REMOVE")
        self.runtime = runtime
        self.kg = runtime.kg

    # --------------------------------------------------------
    # NORMALIZER (rovnaký ako KG_ADD / KG_QUERY / KG_PATH)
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
    def execute(self, reasoning_output):
        """
        ReasoningEngine5 neposiela entitu v reasoning_output["entity"],
        ale v reasoning_output["parsed_entity"].

        Preto najprv skúsime parsed_entity, potom fallback na entity.
        """

        raw_entity = (
            reasoning_output.get("parsed_entity")
            or reasoning_output.get("entity")
            or ""
        ).strip()

        entity = self._normalize(raw_entity)

        if not entity:
            return {
                "status": "error",
                "action": "KG_REMOVE",
                "entity": None,
                "message": "No entity provided for KG_REMOVE."
            }

        # Check existence
        if entity not in self.kg.entities:
            return {
                "status": "error",
                "action": "KG_REMOVE",
                "entity": entity,
                "message": f"Entity '{entity}' not found in KG."
            }

        log5(f"[KG_REMOVE] Removing entity '{entity}'")

        # --------------------------------------------------------
        # DELETE ENTITY
        # --------------------------------------------------------
        del self.kg.entities[entity]

        # --------------------------------------------------------
        # DELETE RELATIONS (both directions)
        # --------------------------------------------------------
        new_relations = []
        removed_relations = 0

        for rel in self.kg.relations:
            src = rel.get("source", "").lower()
            tgt = rel.get("target", "").lower()

            if src == entity or tgt == entity:
                removed_relations += 1
                continue

            new_relations.append(rel)

        self.kg.relations = new_relations

        log5(
            f"[KG_REMOVE] Entity '{entity}' removed. "
            f"Deleted {removed_relations} related relations."
        )

        return {
            "status": "ok",
            "action": "KG_REMOVE",
            "entity": entity,
            "removed_relations": removed_relations,
            "message": (
                f"Entity '{entity}' removed with {removed_relations} related relations."
            )
        }
