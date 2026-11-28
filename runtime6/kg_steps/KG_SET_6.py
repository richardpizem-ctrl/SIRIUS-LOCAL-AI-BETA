# KG_SET_6.py
# Reálny KG krok pre verziu 6.x

def execute(parsed, kg):
    """
    KG_SET:
    Nastaví atribút entity v KnowledgeGraph6.
    parsed = {
        "entity": "tiger",
        "args": { "key": "farba", "value": "oranzova" }
    }
    """

    entity = parsed.get("entity")
    key = parsed["args"].get("key")
    value = parsed["args"].get("value")

    if not entity:
        return {
            "status": "error",
            "message": "Missing entity for KG_SET"
        }

    if not key:
        return {
            "status": "error",
            "message": "Missing key for KG_SET"
        }

    if value is None:
        return {
            "status": "error",
            "message": "Missing value for KG_SET"
        }

    # KG objekt musí existovať (KnowledgeGraph6)
    if kg is None:
        return {
            "status": "error",
            "message": "KnowledgeGraph6 instance is missing"
        }

    # vykonanie operácie
    kg.set_attribute(entity, key, value)

    return {
        "status": "ok",
        "action": "KG_SET",
        "entity": entity,
        "key": key,
        "value": value,
        "message": f"Attribute '{key}' of '{entity}' set to '{value}'."
    }
 
