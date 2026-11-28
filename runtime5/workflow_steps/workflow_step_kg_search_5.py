from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5

class WorkflowStepKGSearch5(WorkflowStepBase):
    """
    Workflow step: KG_SEARCH
    Searches entities by substring match in:
    - entity name
    - attribute names
    - attribute values
    Compatible with Unified KG Schema.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_SEARCH")
        self.runtime = runtime
        self.kg = runtime.kg

    def execute(self, reasoning_output):
        # Extract search query (supports multiple parser variants)
        query = (
            reasoning_output.get("query")
            or reasoning_output.get("entity")
            or reasoning_output.get("args", {}).get("query")
            or reasoning_output.get("args", {}).get("text")
            or reasoning_output.get("args", {}).get("entity")
        )

        if not query:
            return {
                "status": "error",
                "action": "KG_SEARCH",
                "message": "Missing search text."
            }

        query = query.strip().lower()
        results = []

        log5(f"[KG_SEARCH] Searching for substring: '{query}'")

        # Iterate through all entities
        for key, entity in self.kg.entities.items():
            name = entity.get("name", "").lower()
            attributes = entity.get("attributes", {})

            # Match in entity name
            if query in name:
                results.append({
                    "entity": entity["name"],
                    "match": "name",
                    "value": entity["name"]
                })
                continue

            # Match in attributes
            for attr_key, attr_value in attributes.items():
                attr_key_l = attr_key.lower()
                attr_val_l = str(attr_value).lower()

                if query in attr_key_l or query in attr_val_l:
                    results.append({
                        "entity": entity["name"],
                        "match": "attribute",
                        "attribute": attr_key,
                        "value": attr_value
                    })
                    break

        count = len(results)

        log5(f"[KG_SEARCH] Found {count} matches for '{query}'")

        return {
            "status": "ok",
            "action": "KG_SEARCH",
            "query": query,
            "count": count,
            "results": results,
            "message": f"{count} matches found for '{query}'."
        }
