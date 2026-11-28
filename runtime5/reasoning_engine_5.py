from runtime5.logging_5 import log5

# --------------------------------------------------------
# ⭐ REASONING RULES ENGINE + RULE IMPORTS
# --------------------------------------------------------
from runtime5.reasoning_rules_engine_5 import ReasoningRulesEngine5
from runtime5.reasoning_rules.orbit_type_rule_5 import OrbitTypeInferenceRule
from runtime5.reasoning_rules.auto_type_rule_5 import AutoTypeInferenceRule
from runtime5.reasoning_rules.multi_hop_orbit_rule_5 import MultiHopOrbitInferenceRule
from runtime5.reasoning_rules.dedicsnost_vlastnosti_rule_5 import DedicsnostVlastnostiRule
from runtime5.reasoning_rules.tranzitivne_relacie_rule_5 import TranzitivneRelacieRule

# ⭐ PRECO reasoning import
from runtime5.reasoning.rule_why_reasoning_5 import WhyReasoningRule5


class ReasoningEngine5:
    """
    Lightweight reasoning engine for Runtime 5.x.
    """

    def __init__(self, kg=None, reasoner=None):
        self.kg = kg
        self.reasoner = reasoner

        log5("[ReasoningEngine5] Initialized reasoning engine.")

        self.rules_engine = ReasoningRulesEngine5(runtime=self.reasoner or None)

        self.rules_engine.add_rule(OrbitTypeInferenceRule())
        self.rules_engine.add_rule(AutoTypeInferenceRule())
        self.rules_engine.add_rule(MultiHopOrbitInferenceRule())
        self.rules_engine.add_rule(DedicsnostVlastnostiRule())
        self.rules_engine.add_rule(TranzitivneRelacieRule())

        self.why_rule = WhyReasoningRule5()

    # --------------------------------------------------------
    # ⭐ RUN INFERENCE RULES
    # --------------------------------------------------------
    def run_inference(self):
        inferred = self.rules_engine.run()
        log5(f"[ReasoningEngine5] Inference complete → {len(inferred)} new facts.")
        return inferred

    # --------------------------------------------------------
    # ⭐ MINIMAL ANCHOR PARSER (FIX FOR LOGS)
    # --------------------------------------------------------
    def _parse_anchor(self, args):
        return {
            "source": args.get("source"),
            "relation": args.get("relation"),
            "target": args.get("target"),
            "error": None
        }

    # --------------------------------------------------------
    # ⭐ MAIN INTENT ROUTER (FINAL FIXED VERSION) ⭐
    # --------------------------------------------------------
    def reason(self, intent: str, entity: str, args: dict):

        log5("[DEBUG] ReasoningEngine5 → ANCHOR PATCH ACTIVE")

        log5(f"[ReasoningEngine5] Starting reasoning for intent={intent}, entity='{entity}'")

        mode = args.get("mode", "developer")
        args["mode"] = mode

        # Opravené čítanie surového vstupu (podpora pre 'input' aj 'raw_input')
        raw_input = (args.get("raw_input") or args.get("input") or "").strip().lower()

        # ============================================================
        # ⭐⭐⭐ KG_EXISTS DETECTOR: Zachytenie príkazov 'kg exists' / 'exists' ⭐⭐⭐
        # ============================================================
        if raw_input.startswith("kg exists") or raw_input.startswith("exists"):
            intent = "kg.exists"
            parts = raw_input.split()
            if parts[0] == "kg" and len(parts) >= 3:
                entity = " ".join(parts[2:])
            elif parts[0] == "exists" and len(parts) >= 2:
                entity = " ".join(parts[1:])
            log5(f"[ReasoningEngine5] KG_EXISTS_DETECTOR: Intercepted '{raw_input}' → intent=kg.exists, entity='{entity}'")

        # Ak by bola entita prázdna, skúsime ju vziať z parametrov
        if intent == "kg.exists" and (not entity or entity == "None"):
            entity = args.get("entity") or ""

        # ============================================================
        # ⭐⭐⭐ QUESTION_DETECTOR: Prevent questions from being misparsed as KG_RELATE ⭐⭐⭐
        # ============================================================
        is_question = (
            raw_input.endswith("?") or 
            any(raw_input.startswith(w) for w in ["čo ", "co ", "kto ", "ako ", "prečo ", "preco ", "kde ", "kedy ", "kolko ", "koľko "])
        )
        if is_question and intent == "kg.relate":
            intent = "kg.query"
            log5(f"[ReasoningEngine5] QUESTION_DETECTOR: Intercepted question '{raw_input}', shifting intent from kg.relate to kg.query")

        # ⭐ inject anchor fix
        args["anchor"] = self._parse_anchor(args)

        # ============================================================
        # ⭐⭐⭐ FIX: CLEAN ENTITY FOR KG COMMANDS ⭐⭐⭐
        # ============================================================
        if intent.startswith("kg."):

            # KG_RELATE MUST use parser source
            if intent == "kg.relate":
                src = args.get("source")
                if src and " " not in src and "." not in src:
                    entity = src
                else:
                    entity = args.get("entity")

            # KG_MERGE – entity = target (zlúčená entita)
            elif intent == "kg.merge":
                target = args.get("target")
                if target:
                    entity = target

            # KG_REMOVE_RELATION – entity = source
            elif intent == "kg.remove_relation":
                src = args.get("source")
                if src:
                    entity = src

            else:
                if "entity" in args and args["entity"]:
                    entity = args["entity"]

            args["entity"] = entity
            log5(f"[ReasoningEngine5] FIXED KG ENTITY → '{entity}'")

        # ============================================================
        # ⭐⭐⭐ ROUTES ⭐⭐⭐
        # ============================================================
        if intent == "reason.orbits":
            return {"intent": intent, "entity": entity, "args": args, "route": "REASON_ORBITS", "mode": mode, "degraded": False}

        if intent == "reason.infer":
            return {"intent": intent, "entity": entity, "args": args, "route": "REASON_INFER", "mode": mode, "degraded": False}

        if intent == "reason.why":
            return {"intent": intent, "entity": entity, "args": args, "route": "REASON_WHY", "mode": mode, "degraded": False}

        if intent == "kg.import":
            return {"intent": intent, "entity": args.get("filename"), "args": args, "route": "KG_IMPORT", "mode": mode, "degraded": False}

        if intent == "kg.export":
            return {"intent": intent, "entity": args.get("filename"), "args": args, "route": "KG_EXPORT", "mode": mode, "degraded": False}

        if intent == "kg.backup":
            return {"intent": intent, "entity": None, "args": args, "route": "KG_BACKUP", "mode": mode, "degraded": False}

        if intent == "kg.restore":
            return {"intent": intent, "entity": args.get("filename"), "args": args, "route": "KG_RESTORE", "mode": mode, "degraded": False}

        if intent == "kg.list":
            return {"intent": intent, "entity": None, "args": args, "route": "KG_LIST", "mode": mode, "degraded": False}

        if intent == "kg.search":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_SEARCH", "mode": mode, "degraded": False}

        if intent == "kg.attributes":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_ATTRIBUTES", "mode": mode, "degraded": False}

        if intent == "kg.add":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_ADD", "mode": mode, "degraded": False}

        if intent == "kg.relate":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_RELATE", "mode": mode, "degraded": False}

        if intent == "kg.relations":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_RELATIONS", "mode": mode, "degraded": False}

        if intent == "kg.set":
            return {"intent": intent, "entity": args.get("entity") or entity, "args": args, "route": "KG_SET", "mode": mode, "degraded": False}

        if intent == "kg.unset":
            return {"intent": intent, "entity": args.get("entity") or entity, "args": args, "route": "KG_UNSET", "mode": mode, "degraded": False}

        if intent == "kg.rename":
            return {"intent": intent, "entity": args.get("old_name"), "args": args, "route": "KG_RENAME", "mode": mode, "degraded": False}

        if intent == "kg.exists":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_EXISTS", "mode": mode, "degraded": False}

        if intent == "kg.stats":
            return {"intent": intent, "entity": None, "args": args, "route": "KG_STATS", "mode": mode, "degraded": False}

        if intent == "kg.delete":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_DELETE", "mode": mode, "degraded": False}

        if intent == "kg.merge":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_MERGE", "mode": mode, "degraded": False}

        if intent == "kg.get":
            return {"intent": intent, "entity": args.get("entity") or entity, "args": args, "route": "KG_GET", "mode": mode, "degraded": False}

        if intent == "kg.view":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_VIEW", "mode": mode, "degraded": False}

        if intent == "kg.query":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_QUERY", "mode": mode, "degraded": False}

        if intent == "kg.path":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_PATH", "mode": mode, "degraded": False}

        if intent == "kg.explore":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_EXPLORE", "mode": mode, "degraded": False}

        if intent == "kg.explain":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_EXPLAIN", "mode": mode, "degraded": False}

        if intent in ("kg.explain.deep", "kg.explain_deep"):
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_EXPLAIN_DEEP", "mode": mode, "degraded": False}

        if intent == "kg.remove_relation":
            return {"intent": intent, "entity": entity, "args": args, "route": "KG_REMOVE_RELATION", "mode": mode, "degraded": False}

        return {
            "intent": intent,
            "entity": entity,
            "args": args,
            "route": "DEFAULT",
            "mode": mode,
            "notes": "Non-KG reasoning path.",
            "degraded": False
        }

    def explain_why(self, entity, hypothesis):
        return self.why_rule.explain_why(self.kg, entity, hypothesis)