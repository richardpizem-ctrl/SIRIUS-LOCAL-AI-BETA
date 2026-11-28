# runtime5/workflow_steps/kg_comfort/KG_RENAME_5.py
# SIRIUS LOCAL AI — KG_RENAME Workflow Step (Graph Integrity & Autosave Safe)

from __future__ import annotations

import unicodedata
from typing import Any, Dict, Optional
from runtime5.logging_5 import log5
from runtime5.workflow_step_base import WorkflowStepBase


class WorkflowStepKGRename5(WorkflowStepBase):
    """
    Workflow step: KG_RENAME
    Přejmenuje entitu v Knowledge Graphe vrátane presmerovania všetkých hrán (inbound/outbound)
    a aktualizácie atribútu 'nazov'.
    """

    name = "KG_RENAME"

    def __init__(self, runtime=None):
        try:
            super().__init__(name="KG_RENAME")
        except TypeError:
            super().__init__()
        self.runtime = runtime
        self.reasoning_output = None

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

    def execute(self, reasoning_output: Optional[Dict[str, Any]] = None, runtime: Optional[Any] = None) -> Dict[str, Any]:
        self.reasoning_output = reasoning_output
        target_runtime = runtime or self.runtime
        active_kg = getattr(target_runtime, "kg", None) or self.kg

        if not active_kg:
            return {
                "status": "error",
                "action": "KG_RENAME",
                "message": "SIRIUS: Knowledge Graph nie je inicializovaný.",
            }

        args = (reasoning_output or {}).get("args", {})
        old_name = args.get("old_name") or (reasoning_output or {}).get("entity")
        new_name = args.get("new_name") or args.get("target")

        if not old_name or not new_name:
            return {
                "status": "error",
                "action": "KG_RENAME",
                "message": "SIRIUS: Príkaz KG_RENAME vyžaduje pôvodný (old_name) aj nový názov (new_name).",
            }

        old_key = str(old_name).strip().lower()
        new_key = str(new_name).strip().lower()

        log5(f"[KG_RENAME] Renaming entity: '{old_key}' → '{new_key}'")

        all_entities = getattr(active_kg, "entities", {})

        # Kontrola existencie pôvodnej entity (aj s accent-insensitive fallbackom)
        real_old_key = None
        if old_key in all_entities:
            real_old_key = old_key
        else:
            old_no_acc = self._strip_accents(old_key)
            for k in all_entities.keys():
                if self._strip_accents(str(k)) == old_no_acc:
                    real_old_key = k
                    break

        if not real_old_key:
            return {
                "status": "error",
                "action": "KG_RENAME",
                "old_name": old_name,
                "new_name": new_name,
                "message": f"SIRIUS: Pôvodná entita '{old_name}' sa v grafe nenachádza.",
            }

        # Kontrola, či cieľový názov už neexistuje
        if new_key in all_entities and new_key != real_old_key:
            return {
                "status": "error",
                "action": "KG_RENAME",
                "old_name": old_name,
                "new_name": new_name,
                "message": f"SIRIUS: Cieľová entita s názvom '{new_name}' už v grafe existuje.",
            }

        try:
            # 1. Presun entity a jej atribútov
            entity_data = all_entities.pop(real_old_key)
            if isinstance(entity_data, dict):
                entity_data["name"] = new_key
                if "attributes" in entity_data and isinstance(entity_data["attributes"], dict):
                    entity_data["attributes"]["nazov"] = str(new_name).capitalize()
            all_entities[new_key] = entity_data

            # 2. Presmerovanie všetkých hrán (inbound a outbound)
            all_relations = getattr(active_kg, "relations", [])
            if not all_relations and hasattr(active_kg, "get_all_relations"):
                all_relations = active_kg.get_all_relations()

            updated_relations_count = 0
            for r in (all_relations or []):
                if str(r.get("source", "")).strip().lower() == real_old_key:
                    r["source"] = new_key
                    updated_relations_count += 1
                if str(r.get("target", "")).strip().lower() == real_old_key:
                    r["target"] = new_key
                    updated_relations_count += 1

            # 3. Ak existuje natívna metóda rename_entity, zavoláme ju pre istotu
            if hasattr(active_kg, "rename_entity") and callable(active_kg.rename_entity):
                try:
                    active_kg.rename_entity(real_old_key, new_key)
                except Exception:
                    pass

            # 4. Autosave po premenovaní
            if target_runtime and hasattr(target_runtime, "autosave_kg"):
                target_runtime.autosave_kg()
            elif hasattr(active_kg, "save_to_file"):
                active_kg.save_to_file("autosave_kg.json")

            log5(
                f"[KG_RENAME] Successfully renamed '{real_old_key}' → '{new_key}' "
                f"(updated {updated_relations_count} relations, autosaved)."
            )

            msg = (
                f"SIRIUS: Entita '{real_old_key}' bola úspešne premenovaná na '{new_name}'.\n"
                f"• Aktualizovaných väzieb v grafe: {updated_relations_count}"
            )

            return {
                "status": "ok",
                "action": "KG_RENAME",
                "old_name": real_old_key,
                "new_name": new_key,
                "relations_updated": updated_relations_count,
                "summary": msg,
                "message": msg,
            }

        except Exception as e:
            log5(f"[KG_RENAME] ERROR: {e}")
            return {
                "status": "error",
                "action": "KG_RENAME",
                "old_name": old_name,
                "new_name": new_name,
                "message": f"SIRIUS: Chyba pri premenovaní entity: {e}",
            }