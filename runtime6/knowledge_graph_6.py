# knowledge_graph_6.py
# SIRIUS LOCAL AI – Knowledge Graph 6.x
# Čistý, izolovaný KG backend pre verziu 6.x

class KnowledgeGraph6:
    """
    Jednoduchý Knowledge Graph pre SIRIUS 6.x.
    Ukladá entity, atribúty a vzťahy.
    """

    def __init__(self):
        # základná štruktúra KG
        self.entities = {}      # { entity: { attributes } }
        self.relations = {}     # { entity: { relation: [targets] } }

    # ---------------------------------------------------------
    # ENTITY MANAGEMENT
    # ---------------------------------------------------------

    def add_entity(self, name):
        if name not in self.entities:
            self.entities[name] = {}
        if name not in self.relations:
            self.relations[name] = {}

    # ---------------------------------------------------------
    # ATTRIBUTE MANAGEMENT
    # ---------------------------------------------------------

    def set_attribute(self, entity, key, value):
        if entity not in self.entities:
            self.add_entity(entity)
        self.entities[entity][key] = value

    # ---------------------------------------------------------
    # RELATION MANAGEMENT
    # ---------------------------------------------------------

    def add_relation(self, source, relation, target):
        # ⭐ AUTOMATICKÉ VYTVORENIE ENTÍT
        self.add_entity(source)
        self.add_entity(target)

        if relation not in self.relations[source]:
            self.relations[source][relation] = []

        self.relations[source][relation].append(target)

    # ---------------------------------------------------------
    # EXPORT / IMPORT (kostra)
    # ---------------------------------------------------------

    def export_to_file(self, filename):
        import json
        data = {
            "entities": self.entities,
            "relations": self.relations
        }
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        return filename

    def import_from_file(self, filename):
        import json
        with open(filename, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.entities = data.get("entities", {})
        self.relations = data.get("relations", {})
