# runtime5/reasoning_rules_engine_5.py
from runtime5.logging_5 import log5

class ReasoningRulesEngine5:
    """
    OPRAVENÉ A ROZŠÍRENÉ:
    - dedičnosť vlastností
    - dedičnosť typov (tranzitivita 'je')
    - multi-hop inferencia
    - auto type inference
    - agrárna dedičnosť k zemi (cesnak, fazuľa, plodiny -> zem)
    - stavebná dedičnosť k zemi (základy, prípojky, výkopy -> zem)
    - Anti-loop guard (zákaz samoreferencií / reflexívnych relácií A -> A)
    """

    def __init__(self, runtime):
        self.runtime = runtime
        self.kg = runtime.kg if runtime else None
        self.rules = []

        # Automatická registrácia základných inferenčných pravidiel
        self.add_rule(DedicsnostVlastnostiRule())
        self.add_rule(TranzitivneRelacieRule())
        self.add_rule(MultiHopOrbitInferenceRule())
        self.add_rule(AutoTypeInferenceRule())
        self.add_rule(AgrarnaDedicnostPodyRule())
        self.add_rule(StavebnaDedicnostZemeRule())

    def add_rule(self, rule):
        self.rules.append(rule)
        log5(f"[RRE] Registered rule: {rule.__class__.__name__}")

    def run(self):
        inferred = []

        for rule in self.rules:
            try:
                new_facts = rule.apply(self.kg)

                if new_facts:
                    default_conf = getattr(rule, "default_confidence", 1.0)

                    for fact in new_facts:
                        s = fact.get("subject")
                        o = fact.get("object")

                        # ⭐ ANTI-LOOP GUARD: Nikdy nepustíme samoreferenciu (A -> A)
                        if s and o and str(s).strip().lower() == str(o).strip().lower():
                            continue

                        fact_conf = fact.get("confidence", default_conf)
                        fact["confidence"] = fact_conf
                        fact["rule"] = rule.__class__.__name__
                        inferred.append(fact)

                    log5(
                        f"[RRE] Rule {rule.__class__.__name__} "
                        f"inferred {len(new_facts)} facts (confidence propagation applied)."
                    )

            except Exception as e:
                log5(f"[RRE] Rule {rule.__class__.__name__} failed: {e}")

        log5(f"[RRE] Total inferred facts: {len(inferred)}")
        return inferred

    def infer_all(self):
        """
        Spustí všetky pravidlá, pridá odvodené fakty do KG a vráti ich zoznam.
        """
        log5("[RRE] infer_all() starting...")

        inferred = self.run()

        # pridanie inferovaných faktov do KG
        for fact in inferred:
            s = fact.get("subject")
            r = fact.get("relation")
            o = fact.get("object")

            if not (s and r and o):
                continue

            # ⭐ Dodatočná ochrana pred pridaním priamej samoreferencie
            if str(s).strip().lower() == str(o).strip().lower():
                continue

            try:
                self.kg.add_relation(s, r, o)
            except Exception as e:
                log5(f"[RRE] Failed to add inferred relation {s} -[{r}]-> {o}: {e}")

        log5(f"[RRE] infer_all() completed → {len(inferred)} inferred facts")
        return inferred


# --------------------------------------------------------
# ⭐ DEDIČNOSŤ VLASTNOSTÍ
# --------------------------------------------------------

class DedicsnostVlastnostiRule:
    """
    Ak A je B a B má vlastnosť X → A má vlastnosť X
    """

    default_confidence = 0.92

    def apply(self, kg):
        if not kg:
            return []
        inferred = []
        relations = kg.get_relations() if hasattr(kg, "get_relations") else getattr(kg, "relations", [])

        by_source = {}
        for r in relations:
            s = r.get("source")
            if s is None:
                continue
            by_source.setdefault(s, []).append(r)

        for r1 in relations:
            if r1.get("relation") not in ("je", "is_a"):
                continue

            A = r1.get("source")
            B = r1.get("target")

            if A is None or B is None or A == B:
                continue

            for r2 in by_source.get(B, []):
                if r2.get("relation") != "ma_vlastnost":
                    continue

                X = r2.get("target")
                if X is None or A == X:
                    continue

                existing = kg.get_relations_between(A, X) if hasattr(kg, "get_relations_between") else []
                if any(rel.get("relation") == "ma_vlastnost" for rel in existing):
                    continue

                inferred.append({
                    "subject": A,
                    "relation": "ma_vlastnost",
                    "object": X,
                    "confidence": self.default_confidence,
                    "evidence": [
                        f"{A} je {B}",
                        f"{B} ma_vlastnost {X}"
                    ],
                    "explanation": f"Dedičnosť vlastnosti: {A} zdedil vlastnosť {X} od {B}"
                })

        return inferred


# --------------------------------------------------------
# ⭐ DEDIČNOSŤ TYPOV (tranzitivita 'je')
# --------------------------------------------------------

class TranzitivneRelacieRule:
    """
    Ak A je B a B je C → A je C
    """

    default_confidence = 0.93

    def apply(self, kg):
        if not kg:
            return []
        inferred = []
        relations = kg.get_relations() if hasattr(kg, "get_relations") else getattr(kg, "relations", [])

        by_source = {}
        for r in relations:
            s = r.get("source")
            if s is None:
                continue
            by_source.setdefault(s, []).append(r)

        for r1 in relations:
            rel1 = r1.get("relation")
            if rel1 not in ("je", "is_a"):
                continue

            A = r1.get("source")
            B = r1.get("target")

            if A is None or B is None or A == B:
                continue

            for r2 in by_source.get(B, []):
                rel2 = r2.get("relation")
                if rel2 not in ("je", "is_a"):
                    continue

                C = r2.get("target")
                if C is None or A == C or B == C:
                    continue

                existing = kg.get_relations_between(A, C) if hasattr(kg, "get_relations_between") else []
                if any(rel.get("relation") in ("je", "is_a") for rel in existing):
                    continue

                inferred.append({
                    "subject": A,
                    "relation": rel1,
                    "object": C,
                    "confidence": self.default_confidence,
                    "evidence": [
                        f"{A} {rel1} {B}",
                        f"{B} {rel2} {C}"
                    ],
                    "explanation": f"Tranzitivita typov: {A} {rel1} {C}"
                })

        return inferred


# --------------------------------------------------------
# ⭐ MULTI-HOP ORBITS
# --------------------------------------------------------

class MultiHopOrbitInferenceRule:
    """
    Ak A orbits B a B orbits C → A orbits C
    """

    default_confidence = 0.90

    def apply(self, kg):
        if not kg:
            return []
        inferred = []
        relations = kg.get_relations() if hasattr(kg, "get_relations") else getattr(kg, "relations", [])

        by_source = {}
        for r in relations:
            s = r.get("source")
            if s is None:
                continue
            by_source.setdefault(s, []).append(r)

        for r1 in relations:
            if r1.get("relation") != "orbits":
                continue

            A = r1.get("source")
            B = r1.get("target")

            if A is None or B is None or A == B:
                continue

            for r2 in by_source.get(B, []):
                if r2.get("relation") != "orbits":
                    continue

                C = r2.get("target")
                if C is None or A == C or B == C:
                    continue

                existing = kg.get_relations_between(A, C) if hasattr(kg, "get_relations_between") else []
                if any(rel.get("relation") == "orbits" for rel in existing):
                    continue

                inferred.append({
                    "subject": A,
                    "relation": "orbits",
                    "object": C,
                    "confidence": self.default_confidence,
                    "evidence": [
                        f"{A} orbits {B}",
                        f"{B} orbits {C}"
                    ],
                    "explanation": f"Multi-hop orbits: {A} orbits {C}"
                })

        return inferred


# --------------------------------------------------------
# ⭐ AUTO TYPE INFERENCE
# --------------------------------------------------------

class AutoTypeInferenceRule:
    """
    Ak entita má atribút type → inferuj reláciu je
    """

    default_confidence = 0.94

    def apply(self, kg):
        if not kg:
            return []
        inferred = []
        entities = kg.get_entities() if hasattr(kg, "get_entities") else getattr(kg, "entities", {})
        ent_keys = entities.keys() if isinstance(entities, dict) else entities

        for e in ent_keys:
            attrs = kg.get_attributes(e) or {}
            if "type" not in attrs:
                continue

            typ = attrs["type"]
            if e == typ:
                continue

            existing = kg.get_relations_between(e, typ) if hasattr(kg, "get_relations_between") else []
            if any(rel.get("relation") in ("je", "is_a") for rel in existing):
                continue

            inferred.append({
                "subject": e,
                "relation": "je",
                "object": typ,
                "confidence": self.default_confidence,
                "evidence": [
                    f"{e}.type = {typ}"
                ],
                "explanation": f"Auto type inference: {e} je {typ}"
            })

        return inferred


# --------------------------------------------------------
# ⭐ AGRÁRNA DEDIČNOSŤ K ZEMI (Pestovanie / Pôda)
# --------------------------------------------------------

class AgrarnaDedicnostPodyRule:
    """
    Ak A je zelenina / strukovina / plodina / bylina
    → inferuj reláciu 'sadi_sa_do' -> 'zem' a 'pestuje_sa_v' -> 'zem'
    """

    default_confidence = 0.95

    AGRARIAN_CATEGORIES = {
        "zelenina", "cibulova_zelenina", "strukovina", "korenova_zelenina",
        "hlubova_zelenina", "plodova_zelenina", "rastlina", "bylina", "plodina",
        "vegetable", "legume", "plant", "herb", "crop"
    }

    def apply(self, kg):
        if not kg:
            return []
        inferred = []
        relations = kg.get_relations() if hasattr(kg, "get_relations") else getattr(kg, "relations", [])

        for r in relations:
            if r.get("relation") not in ("je", "is_a"):
                continue

            subjekt = r.get("source")
            kategoria = str(r.get("target", "")).strip().lower()

            if not subjekt or subjekt == "zem" or subjekt == "earth" or subjekt == "soil":
                continue

            if kategoria in self.AGRARIAN_CATEGORIES:
                target_ground = "soil" if kategoria in {"vegetable", "legume", "plant", "herb", "crop"} else "zem"
                rel_name = "planted_in" if target_ground == "soil" else "sadi_sa_do"

                existing = kg.get_relations_between(subjekt, target_ground) if hasattr(kg, "get_relations_between") else []
                if not any(rel.get("relation") == rel_name for rel in existing):
                    inferred.append({
                        "subject": subjekt,
                        "relation": rel_name,
                        "object": target_ground,
                        "confidence": self.default_confidence,
                        "evidence": [f"{subjekt} je {kategoria}"],
                        "explanation": f"Agrárna dedukcia: {subjekt} ako {kategoria} sa sadí/pestuje v zemi ({target_ground})"
                    })

        return inferred


# --------------------------------------------------------
# ⭐ STAVEBNÁ DEDIČNOSŤ K ZEMI (Základy / Výkopy / Prípojky)
# --------------------------------------------------------

class StavebnaDedicnostZemeRule:
    """
    Ak A je základ, výkop, vodovodná prípojka, kanalizácia, šachta, kábelová trasa
    → inferuj reláciu 'vyzaduje_vykop_do' -> 'zem'
    """

    default_confidence = 0.96

    CONSTRUCTION_CATEGORIES = {
        "zaklad", "zaklady", "zakladova_doska", "pasy", "vykop", "ryha",
        "vodovod", "vodovodna_pripojka", "pripojka", "kanalizacia", "sachta",
        "inzinierske_siete", "foundation", "trench", "water_supply", "sewer"
    }

    def apply(self, kg):
        if not kg:
            return []
        inferred = []
        relations = kg.get_relations() if hasattr(kg, "get_relations") else getattr(kg, "relations", [])

        for r in relations:
            rel = r.get("relation")
            subjekt = str(r.get("source", "")).strip().lower()
            objekt = str(r.get("target", "")).strip().lower()

            # Preverenie priamych kategórií alebo súčastí stavby
            is_construct = (
                (rel in ("je", "is_a") and objekt in self.CONSTRUCTION_CATEGORIES) or
                any(c in subjekt for c in ["zaklad", "vykop", "pripojk", "vodovod", "sacht"])
            )

            if is_construct:
                target_ground = "ground" if "foundation" in objekt or "trench" in objekt else "zem"
                rel_name = "requires_excavation_in" if target_ground == "ground" else "vyzaduje_vykop_do"

                existing = kg.get_relations_between(r.get("source"), target_ground) if hasattr(kg, "get_relations_between") else []
                if not any(x.get("relation") == rel_name for x in existing):
                    inferred.append({
                        "subject": r.get("source"),
                        "relation": rel_name,
                        "object": target_ground,
                        "confidence": self.default_confidence,
                        "evidence": [f"{r.get('source')} je stavebný/podzemný prvok"],
                        "explanation": f"Stavebná dedukcia: {r.get('source')} vyžaduje zemné práce v zemi ({target_ground})"
                    })

        return inferred


# --------------------------------------------------------
# ⭐ ORBIT TYPE INFERENCE (placeholder)
# --------------------------------------------------------

class OrbitTypeInferenceRule:
    default_confidence = 0.95

    def apply(self, kg):
        return []