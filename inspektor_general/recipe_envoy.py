"""Read-only, session-bound Envoy delivery of a complete sourced recipe."""
from dataclasses import dataclass
from time import monotonic

from runtime5.envoy_aspects import suitable_topic
from runtime5.envoy_recipe import recipe_source


@dataclass(frozen=True)
class RecipeOffer:
    entity: str
    expires: float


def recipe_offer(runtime, graph, result, language):
    trace = result.get("audit_trace", {})
    entity = result.get("entity")
    if (getattr(runtime, "envoy_execution_layer", None) is None or not suitable_topic(entity)
            or entity not in graph.entities or result.get("status") != "NOT_FOUND"
            or trace.get("gaps") != ["missing_evidence"]):
        return None
    message = result["message"] + (
        f"\nCheck the Wikipedia article for a recipe for ‘{entity}’ via Envoy? [YES/NO]"
        if language == "EN" else
        f"\nMám cez Envoy hľadať recept na Wikipédii pre pojem „{entity}“? [ÁNO/NIE]")
    return RecipeOffer(entity, monotonic() + 120), message


def approved_recipe(runtime, pending, language):
    from .explanation_contract import Evidence, Request
    from .general import run
    from .procedure_questions import recipe_reply

    en = language == "EN"
    entity = pending.entity
    if monotonic() > pending.expires:
        return {"message": "The offer expired. Ask the question again." if en else
                "Platnosť ponuky vypršala. Zadaj otázku znova.", "status": "EXPIRED"}
    graph = runtime.kg_en if en else runtime.kg_sk
    layer = getattr(runtime, "envoy_execution_layer", None)
    if not suitable_topic(entity) or entity not in graph.entities or layer is None:
        return {"message": "This lookup is no longer available." if en else
                "Toto vyhľadanie už nie je dostupné.", "status": "NOT_FOUND"}
    local = recipe_reply(graph, language, entity)
    if local.get("entity") != entity:
        return {"message": "The topic has changed. Ask the question again." if en else
                "Pojem sa zmenil. Zadaj otázku znova.", "status": "NEEDS_CLARIFICATION"}
    if (local.get("audit_trace") or {}).get("gaps") != ["missing_evidence"]:
        return local
    result = layer.execute({"entity": f"envoy://local/{entity}", "language": language,
                            "targeted_aspect": "recipe", "user_approved": True})
    if result.get("status") == "envoy-success":
        found = result.get("normalized") or {}
        recipe, provenance = found.get("recipe"), found.get("provenance")
        if found.get("aspect") == "recipe" and recipe and recipe_source(provenance, entity, language):
            ingredients = ("Ingredients: " if en else "Suroviny: ") + "; ".join(recipe["ingredients"])
            steps = "\n".join(f"{i}. {item}" for i, item in enumerate(recipe["steps"], 1))
            evidence = Evidence("E1", language, entity, "attribute", "recipe_steps",
                                ingredients + "\n" + steps, tuple(provenance.items()))
            lines, trace = run(Request(language, entity, ("how", "recipe")), (evidence,),
                               attribute_keys=("recipe_steps",))
            if trace["verdict"] == "audited":
                return {"message": "\n".join(lines), "entity": entity, "audit_trace": trace}
    message = ("I found no complete, supported recipe in this Wikipedia lookup. Nothing was saved."
               if en else "V článku na Wikipédii som nenašiel úplný doložený recept. Nič som neuložil.")
    if result.get("status") in {"envoy-error", "envoy-denied", "envoy-pending-approval"}:
        message = ("Envoy could not complete the Wikipedia lookup. Nothing was saved." if en else
                   "Envoy nemohol dokončiť vyhľadanie na Wikipédii. Nič som neuložil.")
    return {**local, "message": message}
