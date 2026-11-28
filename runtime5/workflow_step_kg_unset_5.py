# runtime5/workflow_steps/kg_comfort/KG_UNSET_5.py
# SIRIUS LOCAL AI — KG_UNSET Workflow Step (Robust & Autosave-Enabled)

from __future__ import annotations

import unicodedata
from typing import Any, Dict, Optional
from runtime5.logging_5 import log5
from runtime5.workflow_step_base import WorkflowStepBase


class WorkflowStepKGUnset5(WorkflowStepBase):
    """
    KG_UNSET – odstráni atribút entity v Knowledge Graphe.
    Plne kompatibilné s RuntimeCore 5.x/6.x, ReasoningEngine5 a Unified KG Schema.
    """

    def __init__(self, runtime=None):
        try:
            super().__init__(name="KG_UNSET")
        except TypeError:
            super().__init__()
        self.runtime = runtime

    @property
    def kg(self):
        if self.runtime and hasattr(self.runtime, "kg"):
            return self.runtime.kg
        return None

    def _strip_accents(self, text: str) -> str:
        if not text:
            return ""
        return "".join(
            c for c in unicodedata.normalize("NFD", text)
            if unicodedata.category(c) != "Mn"
        ).lower().strip()

    def _normalize(self, name: str) -> str:
        if not name:
            return ""
        n = str(name).strip().strip('"').lower()
        if n.startswith("www."):
            n = n[4:]
        if "." in n:
            n = n.split(".", 1)[0]
        return n

    def _resolve_canonical_key(self, raw_entity: str) -> str:
        """Nájde entitu v grafe s podporou aliasov a diakritiky."""
        if not raw_entity or not self.kg:
            return raw_entity

        key = raw_entity.strip().lower()
        key_no_acc = self._strip_accents(key)

        all_entities = getattr(self.kg, "entities", {})
        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        # 1. Kontrola aliasu
        for r in all_relations:
            src = str(r.get("source", "")).strip().lower()
            rel = self._strip_accents(str(r.get("relation", "")))
            tgt = str(r.get("target", "")).strip().lower()
            if (src == key or self._strip_accents(src) == key_no_acc) and rel == "alias":
                key = tgt
                key_no_acc = self._strip_accents(key)
                break

        # 2. Exaktná zhoda
        if key in all_entities:
            return key

        # 3. Zhoda bez diakritiky
        for real_name in all_entities.keys():
            if self._strip_accents(str(real_name)) == key_no_acc:
                return str(real_name)

        return key

    def execute(self, reasoning_output: Dict[str, Any], runtime: Optional[Any] = None) -> Dict[str, Any]:
        target_runtime = runtime or self.runtime
        active_kg = getattr(target_runtime, "kg", None) or self.kg

        if not active_kg:
            return {
                "status": "error",
                "action": "KG_UNSET",
                "message": "SIRIUS: Knowledge Graph nie je inicializovaný.",
            }

        try:
            # Čítanie entity
            raw_entity = (
                reasoning_output.get("entity")
                or reasoning_output.get("args", {}).get("entity")
            )
            if not raw_entity:
                return {
                    "status": "error",
                    "action": "KG_UNSET",
                    "message": "SIRIUS: Príkaz KG UNSET vyžaduje názov entity a kľúč atribútu.",
                }

            norm_entity = self._normalize(str(raw_entity))
            canonical_key = self._resolve_canonical_key(norm_entity)

            # Čítanie atribútu / kľúča
            args = reasoning_output.get("args", {})
            key = args.get("attribute") or args.get("key")
            if not key:
                return {
                    "status": "error",
                    "action": "KG_UNSET",
                    "entity": canonical_key,
                    "message": "SIRIUS: Chýba názov atribútu na odstránenie.",
                }

            key_clean = str(key).strip().lower()
            log5(f"[KG_UNSET] Unsetting attribute: {canonical_key}.{key_clean}")

            all_entities = getattr(active_kg, "entities", {})
            if canonical_key not in all_entities:
                return {
                    "status": "error",
                    "action": "KG_UNSET",
                    "entity": canonical_key,
                    "key": key_clean,
                    "message": f"SIRIUS: Entita '{canonical_key}' nebola v grafe nájdená.",
                }

            # Odstránenie atribútu s fallbackom priamo do dict
            removed = False
            if hasattr(active_kg, "unset_attribute") and callable(active_kg.unset_attribute):
                res = active_kg.unset_attribute(canonical_key, key_clean)
                removed = bool(res)
            
            if not removed:
                ent_obj = all_entities.get(canonical_key, {})
                if isinstance(ent_obj, dict) and "attributes" in ent_obj:
                    attrs = ent_obj["attributes"]
                    # Kontrola s presným názvom aj case-insensitive
                    target_attr_name = None
                    for ak in attrs.keys():
                        if ak.lower() == key_clean:
                            target_attr_name = ak
                            break
                    if target_attr_name and target_attr_name in attrs:
                        del attrs[target_attr_name]
                        removed = True

            if not removed:
                return {
                    "status": "error",
                    "action": "KG_UNSET",
                    "entity": canonical_key,
                    "key": key_clean,
                    "message": f"SIRIUS: Atribút '{key_clean}' na entite '{canonical_key}' neexistuje.",
                }

            # Autosave zmeny na disk
            if target_runtime and hasattr(target_runtime, "autosave_kg"):
                target_runtime.autosave_kg()
            elif hasattr(active_kg, "save_to_file"):
                active_kg.save_to_file("autosave_kg.json")

            log5(f"[KG_UNSET] Removed attribute: {canonical_key}.{key_clean} and autosaved.")

            msg = f"SIRIUS: Atribút '{key_clean}' bol úspešne odstránený z entity '{canonical_key.capitalize()}'."
            return {
                "status": "ok",
                "action": "KG_UNSET",
                "entity": canonical_key,
                "key": key_clean,
                "message": msg,
            }

        except Exception as e:
            log5(f"[KG_UNSET] ERROR: {e}")
            return {
                "status": "error",
                "action": "KG_UNSET",
                "message": f"SIRIUS: Chyba pri odstraňovaní atribútu: {e}",
            }