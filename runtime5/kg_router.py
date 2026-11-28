# runtime5/kg_router.py
# SIRIUS LOCAL AI — KG Router 5.x (Smart Routing & Envoy Bridge)

from runtime5.kg_core import KnowledgeGraph
from runtime5.kg_reasoner import KGReasoner
from runtime5.logging_5 import log5
from runtime5.error_handler_5 import ErrorHandler5
from runtime5.health_monitor_5 import HealthMonitor5
from runtime5.system_hooks_5 import SystemHooks5


class KGRouter:
    """
    KG Router 5.x — Inteligentný smerovač s podporou prepínania na externú vrstvu (Envoy)
    pri absencii dát alebo geografických dopytoch (napr. výskyt).
    """

    def __init__(self, kg: KnowledgeGraph, reasoner: KGReasoner = None):
        self.kg = kg
        self.reasoner = reasoner if reasoner is not None else KGReasoner(kg)
        log5("[KGRouter] Initialized KG router 5.x (Smart Routing Enabled)")

    # --------------------------------------------------------
    # ROUTE INTENT (Sémantické rozhodovanie o ceste)
    # --------------------------------------------------------
    def route_intent(self, intent: str):
        """
        Vyhodnotí intent a rozhodne, či pôjde do lokálneho KG,
        prípadne vynúti Envoy, ak ide o dopyt na výskyt/lokalitu.
        """

        def _exec():
            if not intent:
                return "DEFAULT"

            # Ak je intent objekt/slovník z parsera (moderný režim)
            if isinstance(intent, dict):
                intent_name = intent.get("intent", "").lower()
                entity = intent.get("entity", "")
                args = intent.get("args", {})
                requested_attr = args.get("attribute", "")

                log5(f"[KGRouter] Smart routing dictionary intent: {intent_name}, entity: {entity}, attr: {requested_attr}")

                # ⭐ INTELIGENTNÉ PREPNUTIE NA ENVOY:
                # Ak sa pýtame na výskyt, lokalitu, alebo atribút chýba v lokálnom grafe
                if intent_name == "kg.query":
                    entity_key = str(entity).strip().lower()
                    
                    # Skontrolujeme, či entita v grafe existuje a či má dáta o výskyte
                    has_entity = entity_key in self.kg.entities
                    has_habitat = False
                    
                    if has_entity:
                        entity_data = self.kg.entities.get(entity_key, {})
                        attributes = entity_data.get("attributes", {})
                        has_habitat = any("vyskyt" in k.lower() or "lokalita" in k.lower() for k in attributes.keys())

                    # Ak entita nemá atribút pre výskyt, alebo ide o geografický dopyt, vynútime Envoy!
                    if requested_attr == "vyskyt" or not has_habitat:
                        log5(f"[KGRouter] Missing habitat or external query requested for '{entity_key}'. Routing to ENVOY_LEVEL1.")
                        return "ENVOY_LEVEL1"

                text = intent_name
            else:
                text = str(intent).lower().strip()

            # ====================================================
            # REASONING ROUTES
            # ====================================================
            if text == "reason.orbits":
                return "REASON_ORBITS"

            if text == "reason.infer":
                return "REASON_INFER"

            if text == "reason.orbits.type" or text == "reason.orbits.category":
                return "REASON_ORBITS"

            if text == "reason.why":
                return "REASON_WHY"

            # ====================================================
            # KG ROUTES
            # ====================================================
            if text.startswith("kg explore"):
                return "KG_EXPLORE"

            if text.startswith("kg explain deep"):
                return "KG_EXPLAIN_DEEP"

            if text.startswith("kg explain"):
                return "KG_EXPLAIN"

            if text.startswith("kg remove_relation") or text.startswith("kg-remove-relation"):
                return "KG_REMOVE_RELATION"

            if text.startswith("kg relate") or text.startswith("kg-relate"):
                return "KG_RELATE"

            if text.startswith("kg add") or text.startswith("kg_add"):
                return "KG_ADD"

            if text.startswith("kg remove") or text.startswith("kg_remove"):
                return "KG_REMOVE"

            if text.startswith("kg set") or text.startswith("kg_set"):
                return "KG_SET"

            if text.startswith("kg get") or text.startswith("kg_get"):
                return "KG_GET"

            if text.startswith("kg unset") or text.startswith("kg_unset"):
                return "KG_UNSET"

            if text.startswith("kg rename") or text.startswith("kg_rename"):
                return "KG_RENAME"

            if text.startswith("kg exists") or text.startswith("kg_exists"):
                return "KG_EXISTS"

            if text.startswith("kg delete") or text.startswith("kg_delete"):
                return "KG_DELETE"

            if text.startswith("kg attributes") or text.startswith("kg_attributes"):
                return "KG_ATTRIBUTES"

            if text.startswith("kg list") or text.startswith("kg_list"):
                return "KG_LIST"

            if text.startswith("kg search") or text.startswith("kg_search"):
                return "KG_SEARCH"

            if text.startswith("kg relations") or text.startswith("kg-relations"):
                return "KG_RELATIONS"

            if text.startswith("kg view") or text.startswith("kg_view"):
                return "KG_VIEW"

            if text.startswith("kg path") or text.startswith("kg_path"):
                return "KG_PATH"

            if text.startswith("kg query") or text.startswith("kg_query"):
                return "KG_QUERY"

            if text.startswith("kg export") or text.startswith("kg_export"):
                return "KG_EXPORT"

            if text.startswith("kg import") or text.startswith("kg_import"):
                return "KG_IMPORT"

            if text.startswith("kg backup") or text.startswith("kg_backup"):
                return "KG_BACKUP"

            if text.startswith("kg restore") or text.startswith("kg_restore"):
                return "KG_RESTORE"

            if text.startswith("kg "):
                return "KG_REASONING"

            return "DEFAULT"

        return ErrorHandler5.safe_execute(
            _exec,
            context=intent,
            fallback="DEFAULT"
        )