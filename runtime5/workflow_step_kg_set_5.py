# runtime5/workflow_step_kg_set_5.py
# SIRIUS LOCAL AI — KG_SET Workflow Step (Robust, Alias-Aware & Autosave-Enabled)

from __future__ import annotations

import unicodedata
from typing import Any, Dict, Optional
from runtime5.logging_5 import log5
from runtime5.workflow_step_base import WorkflowStepBase


class WorkflowStepKGSet5(WorkflowStepBase):
    """
    KG_SET – nastavuje atribút entity v Knowledge Graphe.
    Plne kompatibilné s RuntimeCore 5.x/6.x, ReasoningEngine5 a Unified KG Schema.
    """

    name = "KG_SET"

    def __init__(self, runtime=None):
        try:
            super().__init__(name="KG_SET")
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
        n = str(name).strip().strip('"\'').lower()

        # Ochrana pred parazitným prefixom "set "
        if n.startswith("set "):
            n = n[4:].strip()
        if n.startswith("kg set ") or n.startswith("kg_set "):
            n = n[7:].strip()

        if n.startswith("www."):
            n = n[4:]
        if "." in n:
            n = n.split(".", 1)[0]
        return n.strip()

    def _resolve_canonical_key(self, raw_entity: str) -> str:
        """Nájde existujúcu entitu v grafe s podporou aliasov a diakritiky."""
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
                "action": "KG_SET",
                "message": "SIRIUS: Knowledge Graph nie je inicializovaný.",
            }

        try:
            # 1. Extrakcia entity
            raw_entity = (
                reasoning_output.get("entity")
                or reasoning_output.get("args", {}).get("entity")
            )
            if not raw_entity:
                return {
                    "status": "error",
                    "action": "KG_SET",
                    "message": "SIRIUS: Príkaz KG SET vyžaduje entitu, atribút a hodnotu.",
                }

            norm_entity = self._normalize(str(raw_entity))
            if not norm_entity:
                return {
                    "status": "error",
                    "action": "KG_SET",
                    "message": "SIRIUS: Neplatný názov entity.",
                }

            canonical_key = self._resolve_canonical_key(norm_entity)

            # 2. Extrakcia atribútu a hodnoty
            args = reasoning_output.get("args", {})
            key = args.get("attribute") or args.get("key")
            value = args.get("value")

            if not key or value is None:
                return {
                    "status": "error",
                    "action": "KG_SET",
                    "entity": canonical_key,
                    "message": "SIRIUS: Príkaz KG SET vyžaduje názov atribútu aj hodnotu.",
                }

            key_clean = str(key).strip().lower()

            # Multi-word value fix
            if isinstance(value, list):
                value = " ".join(str(v) for v in value)
            value_str = str(value).strip().strip('"\'')

            log5(f"[KG_SET] Setting attribute: {canonical_key}.{key_clean} = {value_str}")

            all_entities = getattr(active_kg, "entities", {})

            # 3. Kontrola existencie a bezpečný auto-create
            entity_exists = False
            if hasattr(active_kg, "has_entity") and callable(active_kg.has_entity):
                entity_exists = active_kg.has_entity(canonical_key)
            else:
                entity_exists = canonical_key in all_entities

            if not entity_exists:
                log5(f"[KG_SET] Entity '{canonical_key}' not found → auto-creating")
                if hasattr(active_kg, "add_entity") and callable(active_kg.add_entity):
                    active_kg.add_entity(canonical_key, {"nazov": canonical_key.capitalize()})
                elif isinstance(all_entities, dict):
                    all_entities[canonical_key] = {"name": canonical_key, "attributes": {"nazov": canonical_key.capitalize()}}

            # 4. Nastavenie atribútu
            if hasattr(active_kg, "set_attribute") and callable(active_kg.set_attribute):
                active_kg.set_attribute(canonical_key, key_clean, value_str)
            else:
                ent_obj = all_entities.get(canonical_key, {})
                if isinstance(ent_obj, dict):
                    if "attributes" not in ent_obj:
                        ent_obj["attributes"] = {}
                    ent_obj["attributes"][key_clean] = value_str

            # 5. Autosave zmeny na disk
            if target_runtime and hasattr(target_runtime, "autosave_kg"):
                target_runtime.autosave_kg()
            elif hasattr(active_kg, "save_to_file"):
                active_kg.save_to_file("autosave_kg.json")

            log5(f"[KG_SET] {canonical_key}.{key_clean} = {value_str} (autosaved)")

            display_name = canonical_key.capitalize()
            ent_data = all_entities.get(canonical_key, {})
            if isinstance(ent_data, dict):
                display_name = ent_data.get("attributes", {}).get("nazov", display_name)

            msg = f"SIRIUS: Nastavené -> {display_name}.{key_clean} = {value_str}"
            return {
                "status": "ok",
                "action": "KG_SET",
                "entity": canonical_key,
                "key": key_clean,
                "value": value_str,
                "summary": msg,
                "message": msg,
            }

        except Exception as e:
            log5(f"[KG_SET] ERROR: {e}")
            return {
                "status": "error",
                "action": "KG_SET",
                "message": f"SIRIUS: Chyba pri nastavovaní atribútu: {e}",
            }