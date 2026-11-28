# runtime5/workflow_steps/kg_comfort/KG_SEARCH_5.py
# SIRIUS LOCAL AI — KG_SEARCH Workflow Step (Accent-Insensitive & Fulltext Fallback)

from __future__ import annotations

import unicodedata
from typing import Any, Dict, List, Optional
from runtime5.logging_5 import log5
from runtime5.workflow_step_base import WorkflowStepBase


class WorkflowStepKGSearch5(WorkflowStepBase):
    """
    Workflow step: KG_SEARCH
    Vyhľadáva entity v Knowledge Graphe podľa kľúčového slova, názvu alebo atribútov.
    Podporuje Accent-Insensitive substring match a priamy fallback pri absencii metódy v KG.
    """

    name = "KG_SEARCH"

    def __init__(self, runtime=None):
        try:
            super().__init__(name="KG_SEARCH")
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

        # Extrakcia hľadaného výrazu (z entity alebo args)
        query = None
        if reasoning_output:
            query = reasoning_output.get("entity") or reasoning_output.get("args", {}).get("entity")
            if not query and reasoning_output.get("args", {}).get("query"):
                query = reasoning_output.get("args", {}).get("query")

        if not query:
            return {
                "status": "error",
                "action": "KG_SEARCH",
                "message": "SIRIUS: Chýba hľadaný výraz pre KG_SEARCH.",
            }

        query_str = str(query).strip().strip('"\'')
        query_norm = self._strip_accents(query_str)
        log5(f"[KG_SEARCH] Searching for entity: '{query_str}'")

        if not active_kg:
            return {
                "status": "error",
                "action": "KG_SEARCH",
                "message": "SIRIUS: Knowledge Graph nie je inicializovaný.",
            }

        matched_results: List[Dict[str, Any]] = []

        try:
            # 1. Pokus o natívne volanie kg.search()
            if hasattr(active_kg, "search") and callable(active_kg.search):
                raw_results = active_kg.search(query_str)
                if isinstance(raw_results, list):
                    for item in raw_results:
                        if isinstance(item, dict):
                            matched_results.append(item)
                        elif isinstance(item, str):
                            matched_results.append({"name": item})

            # 2. Vstavaný Accent-Insensitive Fallback (ak natívne nič nenašlo alebo metóda chýba)
            if not matched_results:
                all_entities = getattr(active_kg, "entities", {})
                if isinstance(all_entities, dict):
                    for ent_key, ent_data in all_entities.items():
                        ent_str = str(ent_key)
                        ent_norm = self._strip_accents(ent_str)
                        attrs = ent_data.get("attributes", {}) if isinstance(ent_data, dict) else {}
                        display_name = attrs.get("nazov", ent_str.capitalize())
                        display_norm = self._strip_accents(display_name)
                        summary = str(attrs.get("zhrnutie", ""))
                        summary_norm = self._strip_accents(summary)

                        # Zhoda v kľúči, názve alebo v zhrnutí
                        if (query_norm in ent_norm) or (query_norm in display_norm) or (query_norm in summary_norm):
                            matched_results.append({
                                "key": ent_key,
                                "name": display_name,
                                "snippet": summary[:120] + "..." if len(summary) > 120 else summary,
                            })

            count = len(matched_results)
            log5(f"[KG_SEARCH] Found {count} matching entities for query '{query_str}'")

            # Formátovanie prehľadného textového výstupu pre terminál a UI panel
            if count > 0:
                lines = [f"SIRIUS: Výsledky vyhľadávania pre výraz '{query_str}' ({count}):"]
                for r in matched_results:
                    name = r.get("name") or r.get("key") or "Neznáma entita"
                    snippet = r.get("snippet")
                    if snippet:
                        lines.append(f"• {name} – {snippet}")
                    else:
                        lines.append(f"• {name}")
                formatted_message = "\n".join(lines)
            else:
                formatted_message = f"SIRIUS: Pre výraz '{query_str}' sa v znalostnom grafe nenašli žiadne zodpovedajúce záznamy."

            return {
                "status": "ok",
                "action": "KG_SEARCH",
                "query": query_str,
                "count": count,
                "results": matched_results,
                "summary": formatted_message,
                "message": formatted_message,
            }

        except Exception as e:
            log5(f"[KG_SEARCH] ERROR: {e}")
            return {
                "status": "error",
                "action": "KG_SEARCH",
                "query": query_str,
                "message": f"SIRIUS: Chyba pri vyhľadávaní v grafe: {e}",
            }