# runtime5/workflow_step_kg_view_5.py
from __future__ import annotations

import unicodedata
from typing import Any, Dict, List, Optional
from runtime5.logging_5 import log5
from runtime5.workflow_step_base import WorkflowStepBase


class WorkflowStepKGView5(WorkflowStepBase):
    """
    Workflow step: KG_VIEW
    Returns full detail of an entity: attributes + inbound + outbound relations.
    Compatible with Unified KnowledgeGraph schema & Accent/Alias Insensitive Resolution.
    """

    def __init__(self, runtime=None):
        try:
            super().__init__(name="KG_VIEW")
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

    def _resolve_canonical_key(self, raw_name: str) -> str:
        """Vyhľadá kanonickú entitu v grafe s ohľadom na aliasy a diakritiku."""
        if not raw_name or not self.kg:
            return raw_name

        key = raw_name.strip().lower()
        key_no_acc = self._strip_accents(key)

        all_entities = getattr(self.kg, "entities", {})
        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        # 1. Kontrola cez alias relácie
        for r in all_relations:
            src = str(r.get("source", "")).strip().lower()
            rel = self._strip_accents(str(r.get("relation", "")))
            tgt = str(r.get("target", "")).strip().lower()

            if (src == key or self._strip_accents(src) == key_no_acc) and rel == "alias":
                key = tgt
                key_no_acc = self._strip_accents(key)
                break

        # 2. Exaktná zhoda v entitách
        if key in all_entities:
            return key

        # 3. Accent-insensitive zhoda
        for ent_name in all_entities.keys():
            if self._strip_accents(str(ent_name)) == key_no_acc:
                return str(ent_name)

        return key

    def execute(self, reasoning_output: Dict[str, Any], runtime: Optional[Any] = None) -> Dict[str, Any]:
        target_runtime = runtime or self.runtime
        active_kg = getattr(target_runtime, "kg", None) or self.kg

        if not active_kg:
            return {
                "status": "error",
                "action": "KG_VIEW",
                "message": "SIRIUS: Knowledge Graph nie je inicializovaný.",
            }

        # Extrakcia entity zo vstupu
        entity_name = (
            reasoning_output.get("entity")
            or reasoning_output.get("args", {}).get("entity")
        )

        if not entity_name:
            return {
                "status": "error",
                "action": "KG_VIEW",
                "message": "SIRIUS: Nebola zadaná žiadna entita pre zobrazenie.",
            }

        # Získanie správneho kanonického kľúča
        canonical_key = self._resolve_canonical_key(str(entity_name))
        all_entities = getattr(active_kg, "entities", {})

        if canonical_key not in all_entities:
            return {
                "status": "not_found",
                "action": "KG_VIEW",
                "entity": entity_name,
                "attributes": {},
                "relations_out": [],
                "relations_in": [],
                "message": f"SIRIUS: Entita '{entity_name}' sa v grafe nenachádza.",
            }

        entity_obj = all_entities[canonical_key]
        attributes = entity_obj.get("attributes", {}) if isinstance(entity_obj, dict) else {}
        display_name = attributes.get("nazov", canonical_key.capitalize())

        # Vyhľadanie relácií s normovaným kľúčom
        rel_out = []
        if hasattr(active_kg, "get_relations_outbound"):
            rel_out = active_kg.get_relations_outbound(canonical_key) or []
        else:
            all_rels = getattr(active_kg, "relations", [])
            rel_out = [r for r in all_rels if str(r.get("source", "")).strip().lower() == canonical_key]

        rel_in = []
        if hasattr(active_kg, "get_relations_inbound"):
            rel_in = active_kg.get_relations_inbound(canonical_key) or []
        else:
            all_rels = getattr(active_kg, "relations", [])
            rel_in = [r for r in all_rels if str(r.get("target", "")).strip().lower() == canonical_key]

        log5(
            f"[KG_VIEW] Entity '{canonical_key}' → "
            f"{len(attributes)} attributes, "
            f"{len(rel_out)} outbound, "
            f"{len(rel_in)} inbound"
        )

        # Formátovanie textového náhľadu pre terminál a UI panel
        view_lines = [f"=== DETAILY ENTITY: {display_name.upper()} ==="]
        if attributes:
            view_lines.append("\n[Atribúty]:")
            for k, v in attributes.items():
                if k not in {"stav", "detail", "zdroj"}:
                    view_lines.append(f"  • {k}: {v}")

        if rel_out:
            view_lines.append("\n[Výstupné relácie]:")
            for r in rel_out:
                view_lines.append(f"  • -[{r.get('relation')}]-> {r.get('target')}")

        if rel_in:
            view_lines.append("\n[Vstupné relácie]:")
            for r in rel_in:
                view_lines.append(f"  • <-[{r.get('relation')}]- {r.get('source')}")

        formatted_summary = "\n".join(view_lines)

        return {
            "status": "ok",
            "action": "KG_VIEW",
            "entity": canonical_key,
            "display_name": display_name,
            "attributes": attributes,
            "attributes_count": len(attributes),
            "relations_out": [
                {
                    "source": r.get("source"),
                    "relation": r.get("relation"),
                    "target": r.get("target"),
                }
                for r in rel_out
            ],
            "relations_out_count": len(rel_out),
            "relations_in": [
                {
                    "source": r.get("source"),
                    "relation": r.get("relation"),
                    "target": r.get("target"),
                }
                for r in rel_in
            ],
            "relations_in_count": len(rel_in),
            "summary": formatted_summary,
            "message": formatted_summary,
        }