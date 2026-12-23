# SIRIUS LOCAL AI — Workflow Engine 5.x (FINAL UNIFIED KG & APP EXECUTION VERSION)

from runtime5.logging_5 import log5
from runtime5.error_handler_5 import ErrorHandler5
from runtime5.workflow_step_registry_5 import WorkflowStepRegistry5

# ⭐ HOOK — import formattera
try:
    from runtime5.output.kg_output_formatter_5 import format_output
except Exception:
    format_output = None


class WorkflowEngine5:
    def __init__(self, runtime):
        self.runtime = runtime
        self.registry = WorkflowStepRegistry5()
        self.registry.init_defaults(runtime)

        # ⭐ ROUTING TABUĽKA — OBSAHUJE VŠETKY KG ROUTES VRÁTANE SYSTEM ACTIONS & ENVOY WORKFLOW
        self.routes = {
            # ⭐ SYSTEM & APP EXECUTION
            "OPEN_APP": "OPEN_APP",
            "system.enable_stranger_mode": "SYSTEM_ACTION",
            "system.disable_stranger_mode": "SYSTEM_ACTION",
            "system.enable_school_mode": "SYSTEM_ACTION",
            "system.disable_school_mode": "SYSTEM_ACTION",
            "system.enable_safe_mode": "SYSTEM_ACTION",
            "system.disable_safe_mode": "SYSTEM_ACTION",

            # ⭐ KG ROUTES
            "kg.add": "KG_ADD",
            "kg.remove": "KG_REMOVE",
            "kg.relate": "KG_RELATE",
            "kg.relations": "KG_RELATIONS",
            "kg.set": "KG_SET",
            "kg.get": "KG_GET",
            "kg.remove_relation": "KG_REMOVE_RELATION",
            "kg.view": "KG_VIEW",
            "kg.query": "KG_QUERY",
            "kg.path": "KG_PATH",
            "kg.export": "KG_EXPORT",
            "kg.import": "KG_IMPORT",
            "kg.backup": "KG_BACKUP",
            "kg.restore": "KG_RESTORE",
            "kg.list": "KG_LIST",
            "kg.search": "KG_SEARCH",
            "kg.attributes": "KG_ATTRIBUTES",
            "kg.unset": "KG_UNSET",
            "kg.rename": "KG_RENAME",
            "kg.exists": "KG_EXISTS",
            "kg.stats": "KG_STATS",
            "kg.delete": "KG_DELETE",
            "kg.merge": "KG_MERGE",

            # ⭐ REASONING ROUTES
            "reason.orbits": "REASON_ORBITS",
            "reason.orbits.type": "REASON_ORBITS",
            "reason.orbits.category": "REASON_ORBITS",
            "reason.infer": "REASON_INFER",
            "reason.why": "REASON_WHY",

            # ⭐ KG EXPLAIN / EXPLORE
            "kg.explain": "KG_EXPLAIN",
            "kg.explain_deep": "KG_EXPLAIN_DEEP",
            "kg.explore": "KG_EXPLORE",

            # ⭐ KG_INFER & INTERACTIVE ENVOY CONTINUATION
            "kg.infer": "KG_INFER",
            "WORKFLOW_CONTINUE": "KG_QUERY",
            "ENVOY_FETCH": "KG_QUERY",
        }

        log5("[WorkflowEngine5] Initialized workflow engine.")

    def _execute_open_app(self, reasoning_output: dict) -> dict:
        """Legacy/runtime/CLI requests cannot mint native approval or launch."""
        en = str(reasoning_output.get("language") or
                 getattr(self.runtime, "language", "SK")).upper().startswith("EN")
        return {"status": "DENIED", "action": "OPEN_APP",
                "message": ("SIRIUS: Opening applications requires explicit confirmation in the local panel."
                            if en else "SIRIUS: Otvorenie aplikácie vyžaduje výslovné potvrdenie v lokálnom paneli.")}

    def _execute_kg_relate(self, reasoning_output: dict) -> dict:
        """Deterministické vykonanie prepojenia dvoch entít v grafe s priamym zápisom."""
        src = (
            reasoning_output.get("source")
            or reasoning_output.get("args", {}).get("source")
            or reasoning_output.get("entity")
        )
        rel = (
            reasoning_output.get("relation")
            or reasoning_output.get("args", {}).get("relation")
        )
        tgt = (
            reasoning_output.get("target")
            or reasoning_output.get("args", {}).get("target")
        )

        raw_in = reasoning_output.get("raw_input", "")
        if (not src or not rel or not tgt) and raw_in:
            parts = raw_in.split()
            tokens = [p for p in parts if p not in {"kg.relate", "kg", "relate"}]
            if len(tokens) >= 3:
                src = src or tokens[0]
                rel = rel or tokens[1]
                tgt = tgt or " ".join(tokens[2:])

        if not src or not rel or not tgt:
            return {
                "status": "error",
                "message": "Missing source/relation/target.",
                "action": "KG_RELATE"
            }

        src_str = str(src).strip()
        rel_str = str(rel).strip()
        tgt_str = str(tgt).strip()

        if hasattr(self.runtime, "_resolve_alias"):
            src_str = self.runtime._resolve_alias(src_str)

        kg = getattr(self.runtime, "kg", None)
        if kg and hasattr(kg, "add_relation"):
            kg.add_relation(src_str, rel_str, tgt_str)
            if hasattr(self.runtime, "autosave_kg"):
                self.runtime.autosave_kg()
            
            msg = f"SIRIUS: Pridaná relácia: {src_str} -[{rel_str}]-> {tgt_str}."
            log5(f"[WorkflowEngine5] {msg}")
            return {
                "status": "ok",
                "message": msg,
                "action": "KG_RELATE",
                "source": src_str,
                "relation": rel_str,
                "target": tgt_str
            }

        return {
            "status": "error",
            "message": "KnowledgeGraph instance nedostupná.",
            "action": "KG_RELATE"
        }

    def _execute_kg_delete(self, reasoning_output: dict) -> dict:
        """Deterministické vymazanie entity a jej relácií zo znalostného grafu."""
        entity_name = (
            reasoning_output.get("entity")
            or reasoning_output.get("args", {}).get("entity")
            or ""
        )
        if not entity_name:
            return {
                "status": "error",
                "message": "SIRIUS: Nebola zadaná entita na vymazanie.",
                "action": "KG_DELETE"
            }

        ent_clean = str(entity_name).strip().lower()
        if hasattr(self.runtime, "_resolve_alias"):
            ent_clean = self.runtime._resolve_alias(ent_clean)

        kg = getattr(self.runtime, "kg", None)
        if not kg:
            return {
                "status": "error",
                "message": "SIRIUS: KnowledgeGraph instance nedostupná.",
                "action": "KG_DELETE"
            }

        all_entities = getattr(kg, "entities", {})
        if not isinstance(all_entities, dict) or ent_clean not in all_entities:
            msg = f"SIRIUS: Entita '{entity_name}' nebola v grafe nájdená."
            log5(f"[WorkflowEngine5] {msg}")
            return {"status": "NOT_FOUND", "message": msg, "action": "KG_DELETE"}

        # Vymazanie entity
        del all_entities[ent_clean]

        # Vyčistenie naviazaných relácií
        all_rels = getattr(kg, "relations", [])
        initial_len = len(all_rels)
        new_rels = [
            r for r in all_rels
            if (self.runtime._resolve_alias(str(r.get("source", "")).strip().lower()) != ent_clean)
            and (self.runtime._resolve_alias(str(r.get("target", "")).strip().lower()) != ent_clean)
        ]
        kg.relations = new_rels
        removed_count = initial_len - len(new_rels)

        if hasattr(self.runtime, "autosave_kg"):
            self.runtime.autosave_kg()

        msg = f"SIRIUS: Entita '{entity_name}' a {removed_count} súvisiacich relácií bolo úspešne vymazaných."
        log5(f"[WorkflowEngine5] {msg}")
        return {
            "status": "ok",
            "message": msg,
            "action": "KG_DELETE",
            "entity": ent_clean,
            "removed_relations_count": removed_count
        }

    def execute(self, reasoning_output: dict):
        def _exec():
            intent = reasoning_output.get("intent")
            route = reasoning_output.get("route") or self.routes.get(intent)
            if route == "DEFAULT":
                route = self.routes.get(intent)

            # ⭐ ZAKOTVENIE PRE WORKFLOW_CONTINUE (ÁNO / ENVOY TRIGGER)
            if not route and intent in ["WORKFLOW_CONTINUE", "ENVOY_FETCH"]:
                route = "KG_QUERY"

            log5(f"[WorkflowEngine5] ROUTE RESOLVE intent='{intent}' → route='{route}'")

            if route == "OPEN_APP":
                return self._execute_open_app(reasoning_output)

            # Priame deterministické vykonanie pre KG_RELATE
            if route == "KG_RELATE":
                return self._execute_kg_relate(reasoning_output)

            # Priame deterministické vykonanie pre KG_DELETE
            if route == "KG_DELETE":
                return self._execute_kg_delete(reasoning_output)

            # Ošetrenie chýbajúceho route (napr. interaktívne zrušenie / odpoveď NIE)
            if not route:
                msg = ""
                if intent == "INTERACTIVE_CANCEL":
                    msg = "SIRIUS: Operácia bola zrušená."
                else:
                    msg = "SIRIUS: Interakcia bola ukončená."

                log5(f"[WorkflowEngine5] Unresolved route for intent='{intent}' -> {msg}")

                result = {"status": "ok", "message": msg}
                if format_output:
                    return format_output(
                        action="INTERACTIVE_CANCEL",
                        entity=reasoning_output.get("entity"),
                        data=result,
                        message=msg
                    )
                return result

            step = self.registry.get_step(route)

            if not step:
                msg = "SIRIUS: Dopyt bol spracovaný bez priradeného workflow kroku."
                log5(f"[WorkflowEngine5] Step for route '{route}' not found in registry.")

                result = {"status": "ok", "message": msg}
                if format_output:
                    return format_output(
                        action=route,
                        entity=reasoning_output.get("entity"),
                        data=result,
                        message=msg
                    )
                return result

            log5(f"[WorkflowEngine5] Executing workflow step: {route}")

            step.reasoning_output = reasoning_output
            result = step.execute(reasoning_output)

            real_message = ""
            if isinstance(result, dict):
                real_message = result.get("message") or result.get("summary") or ""

            if real_message:
                return result

            if format_output and isinstance(result, dict):
                return format_output(
                    action=route,
                    entity=reasoning_output.get("entity"),
                    data=result,
                    message=f"Workflow step '{route}' completed"
                )

            return result

        return ErrorHandler5.safe_execute(
            _exec,
            context={"reasoning_output": reasoning_output},
            fallback={
                "status": "error",
                "error": "WorkflowEngine5 failed.",
                "route": reasoning_output.get("route"),
                "degraded": False
            }
        )