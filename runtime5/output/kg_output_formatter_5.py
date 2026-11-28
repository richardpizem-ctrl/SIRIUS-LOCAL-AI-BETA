# runtime5/output/kg_output_formatter_5.py

def format_output(
    action: str,
    entity: str = None,
    data: dict = None,
    message: str = None,
    status: str = "OK"
):
    """
    Jednotný formát výstupu pre všetky KG príkazy.
    Bezpečný, izolovaný, bez zásahu do KG logiky.
    """

    return {
        "status": status,
        "action": action,
        "entity": entity,
        "message": message,
        "data": data or {},
        "counts": {
            "attributes": len(data.get("attributes", [])) if data and "attributes" in data else None,
            "relations": len(data.get("relations", [])) if data and "relations" in data else None,
            "neighbors": len(data.get("neighbors", [])) if data and "neighbors" in data else None,
        }
    }
