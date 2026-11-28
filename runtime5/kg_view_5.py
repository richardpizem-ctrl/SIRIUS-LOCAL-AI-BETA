# runtime5/kg_view_5.py
# SIRIUS LOCAL AI — KG View Module 5.x (Unified Schema)

from runtime5.logging_5 import log5
from runtime5.error_handler_5 import ErrorHandler5


class KGView5:
    """
    KG VIEW module for SIRIUS Runtime 5.x
    Unified schema:
      ENTITY:   { "name": str, "attributes": dict }
      RELATION: { "source": str, "relation": str, "target": str }
    """

    def __init__(self, kg):
        self.kg = kg
        log5("[KGView5] Initialized KG VIEW module (Unified Schema).")

    # --------------------------------------------------------
    # VIEW SINGLE ENTITY (EXPANDED)
    # --------------------------------------------------------
    def view(self, entity: str):
        def _exec():
            key = entity.strip().lower()

            if key not in self.kg.entities:
                log5(f"[KGView5] Entity '{entity}' not found.")
                return {
                    "status": "not_found",
                    "entity": entity,
                    "exists": False,
                    "attributes": {},
                    "relations_out": [],
                    "relations_in": [],
                    "message": f"Entity '{entity}' not found in KG."
                }

            ent = self.kg.entities[key]

            # Attributes
            attributes = ent.get("attributes", {})

            # Outbound relations
            rel_out = self.kg.get_relations_outbound(entity)

            # Inbound relations
            rel_in = self.kg.get_relations_inbound(entity)

            # Unified expanded output
            return {
                "status": "ok",
                "entity": ent["name"],
                "exists": True,

                "attributes": attributes,
                "attributes_count": len(attributes),

                "relations_out": [
                    {
                        "source": r["source"],
                        "relation": r["relation"],
                        "target": r["target"]
                    }
                    for r in rel_out
                ],
                "relations_out_count": len(rel_out),

                "relations_in": [
                    {
                        "source": r["source"],
                        "relation": r["relation"],
                        "target": r["target"]
                    }
                    for r in rel_in
                ],
                "relations_in_count": len(rel_in),

                "message": f"Expanded KG view for '{entity}'."
            }

        return ErrorHandler5.safe_execute(
            _exec,
            context=entity,
            fallback={
                "status": "error",
                "entity": entity,
                "exists": False,
                "message": "KG_VIEW failed."
            }
        )

    # --------------------------------------------------------
    # LIST ALL ENTITIES (unchanged)
    # --------------------------------------------------------
    def view_all(self):
        def _exec():
            if not self.kg.entities:
                return {
                    "status": "empty",
                    "notes": "Knowledge Graph contains no entities."
                }

            output = []
            for key, ent in self.kg.entities.items():
                attributes = ent["attributes"]

                title = attributes.get("title", ent["name"])
                summary = attributes.get("summary", "")
                content = attributes.get("content", "")

                preview = summary[:200] if summary else content[:200]

                output.append({
                    "name": ent["name"],
                    "title": title,
                    "preview": preview
                })

            log5(f"[KGView5] view_all returned {len(output)} entities")

            return {
                "status": "ok",
                "count": len(output),
                "entities": output
            }

        return ErrorHandler5.safe_execute(_exec, context="KG_LIST")

    # --------------------------------------------------------
    # VIEW RELATIONS FOR ENTITY (unchanged)
    # --------------------------------------------------------
    def view_relations(self, entity: str):
        def _exec():
            rels = self.kg.get_relations(entity)

            return {
                "status": "ok",
                "entity": entity,
                "relations": [
                    {
                        "source": r["source"],
                        "relation": r["relation"],
                        "target": r["target"]
                    }
                    for r in rels
                ]
            }

        return ErrorHandler5.safe_execute(_exec, context=entity)
