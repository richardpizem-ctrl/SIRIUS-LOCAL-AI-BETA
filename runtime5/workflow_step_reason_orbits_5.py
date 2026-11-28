# runtime5/workflow_step_reason_orbits_5.py
from typing import Any, Dict, List, Optional

from runtime5.logging_5 import log5
from runtime5.workflow_step_base import WorkflowStepBase


class WorkflowStepReasonOrbits5(WorkflowStepBase):
    """
    Workflow krok pre reasoning:
    - reason.orbits
    - reason.orbits.chain
    - reason.orbits.type
    - reason.orbits.category

    Kompatibilné s KGReasoner5 + KnowledgeGraph (Unified Schema):
    - infer_orbits_target(entity)
    - kg.get_attributes(entity)
    """

    def __init__(self, runtime=None):
        try:
            super().__init__(name="REASON_ORBITS")
        except TypeError:
            super().__init__()
        self.runtime = runtime
        self.kg_reasoner = None
        self.kg = None

    def _ensure_reasoner(self):
        if self.kg_reasoner is None and self.runtime is not None:
            self.kg_reasoner = getattr(self.runtime, "kg_reasoner", None)

    def _ensure_kg(self):
        if self.kg is None and self.runtime is not None:
            self.kg = getattr(self.runtime, "kg", None)

    def _normalize(self, value: Any) -> Optional[str]:
        if isinstance(value, list):
            if len(value) == 0:
                return None
            return str(value[0])
        return str(value) if value is not None else None

    def _get_entity_attributes(self, entity_key: Optional[str]) -> Dict[str, Any]:
        if not entity_key or not self.kg:
            return {}
        if hasattr(self.kg, "get_attributes"):
            attrs = self.kg.get_attributes(entity_key)
            if isinstance(attrs, dict):
                return attrs
        if hasattr(self.kg, "entities") and isinstance(self.kg.entities, dict):
            return self.kg.entities.get(entity_key, {}).get("attributes", {})
        return {}

    # ============================================================
    # ⭐ MULTIHOP ORBITS — posledný target ⭐
    # ============================================================
    def _infer_orbits_multihop(self, entity: str) -> Optional[str]:
        if not self.kg_reasoner or not hasattr(self.kg_reasoner, "infer_orbits_target"):
            return None

        visited = set()
        current = entity
        last = None

        while True:
            if current in visited:
                break
            visited.add(current)

            nxt = self._normalize(self.kg_reasoner.infer_orbits_target(current))
            if nxt is None:
                break

            last = nxt
            current = nxt

        return last

    # ============================================================
    # ⭐ ORBIT CHAIN — všetky targety ⭐
    # ============================================================
    def _infer_orbits_chain(self, entity: str) -> List[str]:
        if not self.kg_reasoner or not hasattr(self.kg_reasoner, "infer_orbits_target"):
            return []

        chain = []
        visited = set()
        current = entity

        while True:
            if current in visited:
                break
            visited.add(current)

            nxt = self._normalize(self.kg_reasoner.infer_orbits_target(current))
            if nxt is None:
                break

            chain.append(nxt)
            current = nxt

        return chain

    def execute(self, reasoning_output: dict) -> dict:
        self._ensure_reasoner()
        self._ensure_kg()

        intent = reasoning_output.get("intent")
        entity = reasoning_output.get("entity")

        log5(f"[REASON_ORBITS] Executing reasoning step for intent={intent}, entity={entity}")

        if not entity:
            msg = "SIRIUS: Chýba entita pre orbitálnu inferenciu."
            return {
                "status": "error",
                "error": "Missing entity for reasoning.",
                "message": msg,
                "intent": intent,
                "degraded": True,
            }

        entity_clean = str(entity).strip().lower()

        # ------------------------------------------------------------
        # ⭐ reason.orbits → multihop cieľ orbity ⭐
        # ------------------------------------------------------------
        if intent == "reason.orbits":
            target = self._infer_orbits_multihop(entity_clean)
            log5(f"[REASON_ORBITS] MULTIHOP infer_orbits({entity_clean}) → {target}")
            msg = (
                f"SIRIUS: Teleso '{entity_clean.capitalize()}' v konečnom dôsledku obieha okolo: {target.capitalize()}."
                if target
                else f"SIRIUS: Pre teleso '{entity_clean.capitalize()}' nebola nájdená žiadna nadradená orbita."
            )
            return {
                "status": "ok",
                "intent": intent,
                "entity": entity_clean,
                "message": msg,
                "result": {
                    "type": "orbits.target",
                    "target": target,
                },
            }

        # ------------------------------------------------------------
        # ⭐ reason.orbits.chain → celý orbit chain ⭐
        # ------------------------------------------------------------
        if intent == "reason.orbits.chain":
            chain = self._infer_orbits_chain(entity_clean)
            log5(f"[REASON_ORBITS] CHAIN infer_orbits_chain({entity_clean}) → {chain}")
            chain_str = " → ".join([c.capitalize() for c in chain]) if chain else "žiadna"
            msg = f"SIRIUS: Orbitálny reťazec pre '{entity_clean.capitalize()}': {entity_clean.capitalize()} → {chain_str}."
            return {
                "status": "ok",
                "intent": intent,
                "entity": entity_clean,
                "message": msg,
                "result": {
                    "type": "orbits.chain",
                    "chain": chain,
                },
            }

        # ------------------------------------------------------------
        # reason.orbits.type → typ cieľovej entity
        # ------------------------------------------------------------
        if intent == "reason.orbits.type":
            target = self._infer_orbits_multihop(entity_clean)
            attrs = self._get_entity_attributes(target)
            obj_type = attrs.get("type", "neznámy")

            log5(f"[REASON_ORBITS] {entity_clean} orbits {target} → type={obj_type}")
            msg = (
                f"SIRIUS: Cieľové teleso '{target.capitalize()}' (ktoré obieha {entity_clean.capitalize()}) je typu: {obj_type}."
                if target
                else f"SIRIUS: Pre '{entity_clean.capitalize()}' sa nepodarilo určiť typ cieľového telesa."
            )
            return {
                "status": "ok",
                "intent": intent,
                "entity": entity_clean,
                "message": msg,
                "result": {
                    "type": "orbits.target.type",
                    "target": target,
                    "target_type": obj_type,
                },
            }

        # ------------------------------------------------------------
        # reason.orbits.category → kategória cieľovej entity
        # ------------------------------------------------------------
        if intent == "reason.orbits.category":
            target = self._infer_orbits_multihop(entity_clean)
            attrs = self._get_entity_attributes(target)
            category = attrs.get("category", "neznáma")

            log5(f"[REASON_ORBITS] {entity_clean} orbits {target} → category={category}")
            msg = (
                f"SIRIUS: Kategória cieľového telesa '{target.capitalize()}' je: {category}."
                if target
                else f"SIRIUS: Pre '{entity_clean.capitalize()}' sa nepodarilo určiť kategóriu cieľa."
            )
            return {
                "status": "ok",
                "intent": intent,
                "entity": entity_clean,
                "message": msg,
                "result": {
                    "type": "orbits.target.category",
                    "target": target,
                    "target_category": category,
                },
            }

        # ------------------------------------------------------------
        # fallback
        # ------------------------------------------------------------
        log5(f"[REASON_ORBITS] Unsupported intent: {intent}")
        msg = f"SIRIUS: Nepodporovaný zámer pre orbitálnu inferenciu: '{intent}'."
        return {
            "status": "error",
            "error": f"Unsupported intent for REASON_ORBITS: {intent}",
            "message": msg,
            "intent": intent,
            "entity": entity,
            "degraded": True,
        }