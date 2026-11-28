# KG_RELATE_6.py
# Reálny KG krok pre verziu 6.x – pridanie vzťahu medzi entitami

def execute(parsed, kg):
    """
    KG_RELATE:
    Pridá vzťah medzi entitami v KnowledgeGraph6.
    parsed = {
        "entity": "auto",
        "args": { "source": "auto", "relation": "sklada_sa_z", "target": "motor" }
    }
    """

    source = parsed["args"].get("source")
    relation = parsed["args"].get("relation")
    target = parsed["args"].get("target")

    if not source:
        return {
            "status": "error",
            "message": "Missing source entity for KG_RELATE"
        }

    if not relation:
        return {
            "status": "error",
            "message": "Missing relation name for KG_RELATE"
        }

    if not target:
        return {
            "status": "error",
            "message": "Missing target entity for KG_RELATE"
        }

    if kg is None:
        return {
            "status": "error",
            "message": "KnowledgeGraph6 instance is missing"
        }

    # vykonanie operácie
    kg.add_relation(source, relation, target)

    return {
        "status": "ok",
        "action": "KG_RELATE",
        "source": source,
        "relation": relation,
        "target": target,
        "message": f"Relation added: {source} -[{relation}]-> {target}"
    }
 
