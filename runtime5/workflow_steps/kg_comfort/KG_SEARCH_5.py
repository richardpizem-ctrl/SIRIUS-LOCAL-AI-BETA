from runtime5.logging_5 import log5

class WorkflowStepKGSearch5:
    """
    KG_SEARCH – vyhľadá entity podľa substringu.
    """

    def __init__(self, runtime=None):
        self.runtime = runtime
        log5("[KG_SEARCH] Initialized KG_SEARCH step")

    def execute(self, data):
        log5(f"[KG_SEARCH] RAW DATA = {data}")

        args = data.get("args", {})
        query = args.get("query")

        if not query:
            return {
                "status": "error",
                "message": "Missing search query for KG_SEARCH"
            }

        kg = self.runtime.kg
        entities = kg.list_entities()

        matches = [e for e in entities if query.lower() in e.lower()]

        log5(f"[KG_SEARCH] Query '{query}' → {matches}")

        return {
            "status": "ok",
            "action": "KG_SEARCH",
            "query": query,
            "matches": matches,
            "count": len(matches),
            "message": f"{len(matches)} matches found."
        }
