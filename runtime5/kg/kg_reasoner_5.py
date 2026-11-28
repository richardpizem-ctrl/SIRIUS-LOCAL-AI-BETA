from runtime5.logging_5 import log5

class KGReasoner5:
    """
    Jednoduchý reasoner pre orbitové inferencie + prepojenie na RRE (ReasoningRulesEngine5).
    """

    def __init__(self, kg, rre=None):
        self.kg = kg
        self.rre = rre  # ReasoningRulesEngine5

        if self.rre:
            log5("[KGReasoner5] Linked to ReasoningRulesEngine5.")
        else:
            log5("[KGReasoner5] WARNING: RRE (ReasoningRulesEngine5) not provided.")

    # ------------------------------------------------------------
    # ORBITS → cieľ, ktorý objekt obieha
    # ------------------------------------------------------------
    def infer_orbits_target(self, entity):
        for rel in self.kg.relations:
            if (
                isinstance(rel, dict)
                and rel.get("source") == entity
                and rel.get("relation") == "orbits"
            ):
                return rel.get("target")
        return None

    # ------------------------------------------------------------
    # ORBITS.TYPE → typ cieľového objektu
    # ------------------------------------------------------------
    def infer_orbits_target_type(self, entity):
        target = self.infer_orbits_target(entity)
        if not target:
            return None

        facts = self.kg.get_facts(target)
        if isinstance(facts, dict):
            return facts.get("type")

        return None

    # ------------------------------------------------------------
    # ORBITS.CATEGORY → kategória cieľového objektu
    # ------------------------------------------------------------
    def infer_orbits_target_category(self, entity):
        target = self.infer_orbits_target(entity)
        if not target:
            return None

        facts = self.kg.get_facts(target)
        if isinstance(facts, dict):
            return facts.get("category")

        return None

    # ------------------------------------------------------------
    # FULL INFERENCE → delegované na ReasoningRulesEngine5
    # ------------------------------------------------------------
    def infer_all(self):
        """
        Spustí všetky pravidlá v ReasoningRulesEngine5.
        """
        if not self.rre:
            log5("[KGReasoner5] ERROR: infer_all() called but RRE is None.")
            return []

        log5("[KGReasoner5] Running full inference via RRE...")
        return self.rre.infer_all()
