from runtime5.kg_query import KGQuery
from runtime5.kg_core import KnowledgeGraph
from runtime5.logging_5 import log5
from runtime5.error_handler_5 import ErrorHandler5

# ⭐ Dôležité – potrebujeme RRE
from runtime5.reasoning_rules_engine_5 import ReasoningRulesEngine5


class KGReasoner:
    """
    Knowledge Graph Reasoner for Runtime 5.x (Unified KG Schema).
    Teraz obsahuje aj infer_all(), aby KG_INFER fungoval.
    """

    def __init__(self, kg: KnowledgeGraph, query: KGQuery = None, rre: ReasoningRulesEngine5 = None):
        self.kg = kg
        self.query = query if query is not None else KGQuery(kg)
        self.rre = rre  # ⭐ pridali sme RRE

        log5("[KGReasoner] Initialized reasoning engine.")

        if self.rre:
            log5("[KGReasoner] Linked to ReasoningRulesEngine5.")
        else:
            log5("[KGReasoner] WARNING: RRE not provided – infer_all() will not work.")

    # --------------------------------------------------------
    # INTERNAL NORMALIZER
    # --------------------------------------------------------
    def _normalize(self, value):
        if isinstance(value, list):
            return value[0] if value else None
        return value

    # --------------------------------------------------------
    # DIRECT PARENT (is_a)
    # --------------------------------------------------------
    def infer_parent(self, entity: str):
        def _exec():
            if not entity:
                return None

            relations = self.query.get_related_entities(entity)

            for rel in relations:
                if isinstance(rel, dict) and rel.get("relation") == "is_a":
                    parent = rel.get("entity")
                    parent = self._normalize(parent)
                    log5(f"[KGReasoner] Parent of '{entity}' is '{parent}'")
                    return parent

            log5(f"[KGReasoner] No parent found for '{entity}'")
            return None

        return ErrorHandler5.safe_execute(_exec, context=entity, fallback=None)

    # --------------------------------------------------------
    # FULL ANCESTRY CHAIN
    # --------------------------------------------------------
    def infer_all_parents(self, entity: str):
        def _exec():
            if not entity:
                return []

            parents = []
            current = entity
            visited = set()

            while True:
                parent = self.infer_parent(current)
                if not parent:
                    break

                if parent in visited:
                    log5(f"[KGReasoner] Cycle detected at '{parent}'")
                    break

                parents.append(parent)
                visited.add(parent)
                current = parent

            log5(f"[KGReasoner] Full parent chain for '{entity}': {parents}")
            return parents

        return ErrorHandler5.safe_execute(_exec, context=entity, fallback=[])

    # --------------------------------------------------------
    # RELATION PATH (BFS)
    # --------------------------------------------------------
    def infer_relation_path(self, a: str, b: str):
        def _exec():
            if not a or not b:
                return None

            path = self.query.shortest_path(a, b)
            if path:
                log5(f"[KGReasoner] Path {a} → {b}: {path}")
            else:
                log5(f"[KGReasoner] No path found between '{a}' and '{b}'")

            return path

        return ErrorHandler5.safe_execute(_exec, context={"a": a, "b": b}, fallback=None)

    # ========================================================
    # ORBITS
    # ========================================================
    def infer_orbits_target(self, entity: str):
        def _exec():
            for rel in self.kg.relations:
                if (
                    isinstance(rel, dict)
                    and rel.get("source") == entity
                    and rel.get("relation") == "orbits"
                ):
                    target = rel.get("target")
                    target = self._normalize(target)
                    log5(f"[KGReasoner] {entity} orbits → {target}")
                    return target

            log5(f"[KGReasoner] No 'orbits' relation found for '{entity}'")
            return None

        return ErrorHandler5.safe_execute(_exec, context=entity, fallback=None)

    def infer_orbits_type(self, entity: str):
        def _exec():
            target = self.infer_orbits_target(entity)
            if not target:
                return None

            target_entity = self.kg.entities.get(target)
            if not target_entity:
                return None

            type_value = target_entity["attributes"].get("type")
            type_value = self._normalize(type_value)
            log5(f"[KGReasoner] {entity} orbits type → {type_value}")
            return type_value

        return ErrorHandler5.safe_execute(_exec, context=entity, fallback=None)

    def infer_orbits_category(self, entity: str):
        def _exec():
            target_type = self.infer_orbits_type(entity)
            if not target_type:
                return None

            type_entity = self.kg.entities.get(target_type)
            if not type_entity:
                return None

            category = type_entity["attributes"].get("category")
            category = self._normalize(category)
            log5(f"[KGReasoner] {entity} orbits category → {category}")
            return category

        return ErrorHandler5.safe_execute(_exec, context=entity, fallback=None)

    # ========================================================
    # DEEP EXPLAIN — PRE KG_EXPLAIN_DEEP
    # ========================================================
    def explain(self, entity: str) -> dict:
        def _exec():
            steps = []

            data = self.kg.entities.get(entity)
            if not data:
                return {"entity": entity, "steps": ["Entity not found"]}

            attrs = data["attributes"]
            relations = self.kg.relations

            # OrbitTypeInferenceRule
            if attrs.get("orbits_star") is True:
                steps.append(f"OrbitTypeInferenceRule → {entity} je planet_orbiting_star")

            # AutoTypeInferenceRule
            if "type" in attrs:
                steps.append(f"AutoTypeInferenceRule → {entity}.type = {attrs['type']}")

            # MultiHopOrbitInferenceRule
            for rel in relations:
                if rel.get("source") == entity and rel.get("relation") == "orbits":
                    steps.append(f"MultiHopOrbitInferenceRule → {entity} orbits {rel['target']}")

            # DedicsnostVlastnostiRule
            for rel in relations:
                if rel.get("source") == entity and rel.get("relation") == "dedicnost":
                    steps.append(f"DedicsnostVlastnostiRule → {entity} dedí vlastnosť {rel['target']}")

            # TranzitivneRelacieRule
            for rel in relations:
                if rel.get("source") == entity and rel.get("relation") == "je_v":
                    steps.append(f"TranzitivneRelacieRule → {entity} je v {rel['target']}")

            return {
                "entity": entity,
                "steps": steps
            }

        return ErrorHandler5.safe_execute(
            _exec,
            context={"entity": entity},
            fallback={"entity": entity, "steps": ["Explain failed"]}
        )

    # ========================================================
    # ⭐ FULL INFERENCE – TOTO CHÝBALO
    # ========================================================
    def infer_all(self):
        """
        Spustí všetky pravidlá v ReasoningRulesEngine5.
        Toto je presne to, čo KG_INFER potrebuje.
        """
        if not self.rre:
            log5("[KGReasoner] ERROR: infer_all() called but RRE is None.")
            return []

        log5("[KGReasoner] Delegating infer_all() to RRE...")
        return self.rre.infer_all()
