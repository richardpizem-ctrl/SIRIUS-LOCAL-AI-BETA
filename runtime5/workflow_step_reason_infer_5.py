# runtime5/workflow_steps/workflow_step_reason_infer_5.py
# SIRIUS LOCAL AI — Workflow Step: REASON_INFER (FINAL SECURE & ROBUST VERSION)

from typing import Any, Dict, List, Optional
from runtime5.logging_5 import log5
from runtime5.workflow_step_base import WorkflowStepBase


class WorkflowStepReasonInfer5(WorkflowStepBase):
    """
    Workflow step for executing reasoning inference rules (RRE).
    Triggers ReasoningEngine5.run_inference() and returns inferred facts.
    """

    name = "REASON_INFER"

    def __init__(self, runtime=None):
        try:
            super().__init__(name="REASON_INFER")
        except TypeError:
            try:
                super().__init__(runtime)
            except Exception:
                super().__init__()
        self.runtime = runtime
        log5("[WorkflowStepReasonInfer5] Initialized REASON_INFER step")

    def execute(self, reasoning_output: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        log5("[WorkflowStepReasonInfer5] Running inference rules...")

        if not self.runtime:
            log5("[WorkflowStepReasonInfer5] ERROR: No runtime instance attached.")
            return {
                "status": "error",
                "action": "REASON_INFER",
                "message": "SIRIUS: Runtime jadro nie je pripojené.",
            }

        # Bezpečné získanie inferenčného motora (priorita: reasoner, fallback: kg_reasoner)
        engine = getattr(self.runtime, "reasoner", None) or getattr(self.runtime, "kg_reasoner", None)
        if not engine:
            log5("[WorkflowStepReasonInfer5] ERROR: Neither reasoner nor kg_reasoner available.")
            return {
                "status": "error",
                "action": "REASON_INFER",
                "message": "SIRIUS: Inferenčný modul nie je v jadre dostupný.",
            }

        raw_inferred = None
        try:
            if hasattr(engine, "run_inference") and callable(engine.run_inference):
                raw_inferred = engine.run_inference()
            elif hasattr(engine, "infer") and callable(engine.infer):
                raw_inferred = engine.infer()
            else:
                log5("[WorkflowStepReasonInfer5] WARNING: No inference method found on engine.")
                raw_inferred = []
        except Exception as e:
            log5(f"[WorkflowStepReasonInfer5] ERROR during inference execution: {e}")
            return {
                "status": "error",
                "action": "REASON_INFER",
                "message": f"SIRIUS: Chyba inferencie: {str(e)}",
            }

        # Normalizácia výstupu na čistý zoznam (ošetrenie None, dict, list)
        inferred_list: List[Any] = []
        if isinstance(raw_inferred, list):
            inferred_list = raw_inferred
        elif isinstance(raw_inferred, dict):
            inferred_list = raw_inferred.get("inferred_facts") or raw_inferred.get("facts") or list(raw_inferred.values())
        elif raw_inferred is not None:
            inferred_list = [raw_inferred]

        count = len(inferred_list)
        log5(f"[WorkflowStepReasonInfer5] Inference complete → {count} new facts.")

        # Vytvorenie reťazca dôkazu pre KG_EXPLAIN / REASON_WHY
        proof_steps = []
        for i, fact in enumerate(inferred_list, start=1):
            proof_steps.append({
                "step": i,
                "fact": fact,
                "rule": "InferenceRule",
                "confidence": 0.95,
            })

        # Ak sa odvodili nové fakty, uložíme aktualizovaný stav grafu
        if count > 0 and hasattr(self.runtime, "autosave_kg"):
            try:
                self.runtime.autosave_kg()
            except Exception as e:
                log5(f"[WorkflowStepReasonInfer5] Autosave warning after inference: {e}")

        display_msg = (
            f"SIRIUS: Inferencia úspešná. Odvodené nové fakty ({count}): {', '.join(str(f) for f in inferred_list[:3])}."
            if count > 0
            else "SIRIUS: Inferenčné pravidlá prebehli, neboli odvodené žiadne nové fakty."
        )

        return {
            "status": "ok",
            "action": "REASON_INFER",
            "inferred": inferred_list,
            "inferred_count": count,
            "proof": {
                "steps": proof_steps,
                "count": len(proof_steps),
            },
            "message": display_msg,
        }