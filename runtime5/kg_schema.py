# SIRIUS LOCAL AI – KG Unified Schema 5.x

def make_entity(name: str, attributes=None):
    return {
        "name": name,
        "attributes": attributes or {}
    }


def make_attribute(key: str, value):
    return {key: value}


def make_relation(source: str, relation: str, target: str):
    return {
        "source": source,
        "relation": relation,
        "target": target
    }
