# KG_EXPORT_6.py
# Reálny KG krok pre verziu 6.x – export KnowledgeGraph6 do súboru

def execute(parsed, kg):
    """
    KG_EXPORT:
    Exportuje celý KnowledgeGraph6 do JSON súboru.
    parsed = {
        "args": { "file": "export.json" }
    }
    """

    filename = parsed["args"].get("file")

    if not filename:
        return {
            "status": "error",
            "message": "Missing filename for KG_EXPORT"
        }

    if kg is None:
        return {
            "status": "error",
            "message": "KnowledgeGraph6 instance is missing"
        }

    # vykonanie exportu
    saved_file = kg.export_to_file(filename)

    return {
        "status": "ok",
        "action": "KG_EXPORT",
        "file": saved_file,
        "message": f"KnowledgeGraph exported to '{saved_file}'"
    }
 
