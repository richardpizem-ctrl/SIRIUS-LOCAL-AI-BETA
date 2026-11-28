# KG_ADD_6.py
# Reálny KG krok pre verziu 6.x

def execute(parsed, kg):
    entity = parsed.get("entity")

    if not entity:
        return {
            "status": "error",
            "message": "Missing entity for KG_ADD"
        }

    kg.add_entity(entity)

    return {
        "status": "ok",
        "action": "KG_ADD",
        "entity": entity,
        "message": f"Entity '{entity}' created."
    }
 
