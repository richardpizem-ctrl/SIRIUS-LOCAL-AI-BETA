# runtime5/kg_light_5.py
# SIRIUS LOCAL AI – KG Light 5.x

from runtime5.logging_5 import log5

class KGLight5:

    def __init__(self, kg):
        self.kg = kg
        log5("[KGLight5] Initialized KG Light module")

    def lookup(self, entity: str):
        """
        Lightweight lookup for KnowledgeGraph5.
        Returns:
            - attributes_count
            - relations_count
            - basic entity info
        """

        # Normalize
        if not entity:
            return {
                "status": "error",
                "entity": None,
                "notes": "No entity provided."
            }

        name = entity.strip().lower()

        # Get attributes
        data = self.kg.get_facts(name)

        if not data:
            return {
                "status": "not_found",
                "entity": name,
                "attributes_count": 0,
                "relations_count": 0,
                "notes": "Entity not found in KG."
            }

        # Get relations FROM entity
        relations = self.kg.get_relations(name)

        return {
            "status": "ok",
            "entity": name,
            "attributes_count": len(data),
            "relations_count": len(relations),
            "attributes": data,
            "relations": relations,
            "notes": "KG Light lookup completed."
        }
