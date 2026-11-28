from runtime5.logging_5 import log5
from runtime5.reasoning.rule_why_reasoning_5 import WhyReasoningRule5


class WorkflowStepReasonWhy5:
    """
    Workflow step: REASON_WHY
    Vysvetľuje „prečo“ je niečo pravda na základe KG a inference rules.
    """

    def __init__(self, runtime=None):
        self.runtime = runtime
        self.why_rule = WhyReasoningRule5()
        log5("[WorkflowStepReasonWhy5] Initialized REASON_WHY step")

    def execute(self, reasoning_output: dict):
        """
        WorkflowEngine5 always calls: step.execute(reasoning_output)
        So we must extract intent/entity/args from the dict.
        """

        intent = reasoning_output.get("intent")
        entity = reasoning_output.get("entity")
        args = reasoning_output.get("args", {})

        log5(f"[REASON_WHY] Executing WHY reasoning for entity='{entity}'")

        kg = getattr(self.runtime, "kg", None) if self.runtime is not None else None
        if kg is None:
            log5("[REASON_WHY] ERROR: KG not available")
            return {
                "status": "error",
                "intent": intent,
                "entity": entity,
                "message": "KnowledgeGraph not available"
            }

        # Hypotéza – ak je uvedená, inak prázdny string
        hypothesis = args.get("hypothesis")
        if hypothesis is None:
            hypothesis = ""

        # Spusti WHY reasoning
        try:
            explanation = self.why_rule.explain_why(kg, entity, hypothesis)
        except Exception as e:
            log5(f"[REASON_WHY] ERROR during WHY reasoning: {e}")
            return {
                "status": "error",
                "intent": intent,
                "entity": entity,
                "message": str(e)
            }

        log5(f"[REASON_WHY] WHY reasoning complete → {explanation}")

        # ⭐ NOVÝ FORMÁT VÝSTUPU WHY
        human_text = explanation.get("text", "")
        evidence = explanation.get("evidence", [])
        rule = explanation.get("rule", "UnknownRule")
        confidence = explanation.get("confidence", 0.0)

        # ⭐ PROOF TREE KOMPATIBILITA
        proof_steps = []
        for i, ev in enumerate(evidence, start=1):
            proof_steps.append({
                "step": i,
                "fact": ev,
                "rule": rule,
                "confidence": confidence
            })

        # ⭐ FINAL STRUCTURE
        formatted = {
            "status": "ok",
            "intent": intent,
            "entity": entity,
            "explanation": {
                "human": human_text,
                "evidence": evidence,
                "rule": rule,
                "confidence": confidence
            },
            "proof": {
                "steps": proof_steps,
                "count": len(proof_steps)
            }
        }

        return formatted
