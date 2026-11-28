# runtime5/workflow_steps/kg_comfort/KG_STATS_5.py
# SIRIUS LOCAL AI — KG_STATS Workflow Step (Robust & UI-Ready)

from typing import Any, Dict, Optional
from runtime5.logging_5 import log5
from runtime5.workflow_step_base import WorkflowStepBase


class WorkflowStepKGStats5(WorkflowStepBase):
    """
    Workflow step: KG_STATS
    Zbiera a formátuje štatistiky Knowledge Graphu (entity, atribúty, relácie, izolované uzly).
    Ošetrené s priamym fallback výpočtom z interných dátových štruktúr.
    """

    name = "KG_STATS"

    def __init__(self, runtime=None):
        try:
            super().__init__(name="KG_STATS")
        except TypeError:
            super().__init__()
        self.runtime = runtime
        self.reasoning_output = None

    @property
    def kg(self):
        if self.runtime and hasattr(self.runtime, "kg"):
            return self.runtime.kg
        return None

    def execute(self, reasoning_output: Optional[Dict[str, Any]] = None, runtime: Optional[Any] = None) -> Dict[str, Any]:
        self.reasoning_output = reasoning_output
        target_runtime = runtime or self.runtime
        active_kg = getattr(target_runtime, "kg", None) or self.kg

        log5("[KG_STATS] Collecting Knowledge Graph statistics")

        if not active_kg:
            msg = "SIRIUS: Knowledge Graph nie je inicializovaný."
            return {
                "status": "error",
                "action": "KG_STATS",
                "message": msg,
            }

        # ----------------------------------------------------
        # 1. ENTITY COUNT
        # ----------------------------------------------------
        if hasattr(active_kg, "count_entities") and callable(active_kg.count_entities):
            try:
                entities_count = active_kg.count_entities()
            except Exception:
                entities_count = len(getattr(active_kg, "entities", {}))
        else:
            entities_count = len(getattr(active_kg, "entities", {}))

        # ----------------------------------------------------
        # 2. RELATIONS COUNT
        # ----------------------------------------------------
        if hasattr(active_kg, "count_relations") and callable(active_kg.count_relations):
            try:
                relations_count = active_kg.count_relations()
            except Exception:
                relations_count = len(getattr(active_kg, "relations", []))
        else:
            all_relations = getattr(active_kg, "relations", [])
            if not all_relations and hasattr(active_kg, "get_all_relations"):
                all_relations = active_kg.get_all_relations()
            relations_count = len(all_relations or [])

        # ----------------------------------------------------
        # 3. ATTRIBUTES COUNT
        # ----------------------------------------------------
        if hasattr(active_kg, "count_attributes") and callable(active_kg.count_attributes):
            try:
                attributes_count = active_kg.count_attributes()
            except Exception:
                attributes_count = 0
                all_entities = getattr(active_kg, "entities", {})
                for ent_data in all_entities.values():
                    if isinstance(ent_data, dict):
                        attributes_count += len(ent_data.get("attributes", {}))
        else:
            attributes_count = 0
            all_entities = getattr(active_kg, "entities", {})
            for ent_data in all_entities.values():
                if isinstance(ent_data, dict):
                    attributes_count += len(ent_data.get("attributes", {}))

        # ----------------------------------------------------
        # 4. ORPHANS COUNT (Uzly bez akýchkoľvek väzieb)
        # ----------------------------------------------------
        if hasattr(active_kg, "count_orphans") and callable(active_kg.count_orphans):
            try:
                orphans_count = active_kg.count_orphans()
            except Exception:
                orphans_count = self._calculate_orphans(active_kg)
        else:
            orphans_count = self._calculate_orphans(active_kg)

        log5(f"[KG_STATS] entities={entities_count}, relations={relations_count}, attributes={attributes_count}, orphans={orphans_count}")

        # Čitateľné formátovanie pre terminál a UI panel
        stats_message = (
            f"SIRIUS: Štatistika znalostného grafu:\n"
            f"• Počet entít: {entities_count}\n"
            f"• Počet relácií: {relations_count}\n"
            f"• Celkový počet atribútov: {attributes_count}\n"
            f"• Izolované uzly (siroty bez hrán): {orphans_count}"
        )

        return {
            "status": "ok",
            "action": "KG_STATS",
            "entities": entities_count,
            "attributes": attributes_count,
            "relations": relations_count,
            "orphans": orphans_count,
            "summary": stats_message,
            "message": stats_message,
        }

    def _calculate_orphans(self, kg_instance) -> int:
        """Zistí počet entít, ktoré nemajú ani prichádzajúcu, ani odchádzajúcu hranu."""
        all_entities = getattr(kg_instance, "entities", {})
        if not all_entities or not isinstance(all_entities, dict):
            return 0

        connected_nodes = set()
        all_relations = getattr(kg_instance, "relations", [])
        if not all_relations and hasattr(kg_instance, "get_all_relations"):
            all_relations = kg_instance.get_all_relations()

        for r in (all_relations or []):
            src = str(r.get("source", "")).strip().lower()
            tgt = str(r.get("target", "")).strip().lower()
            if src:
                connected_nodes.add(src)
            if tgt:
                connected_nodes.add(tgt)

        orphans = 0
        for ent_key in all_entities.keys():
            if str(ent_key).strip().lower() not in connected_nodes:
                orphans += 1

        return orphans