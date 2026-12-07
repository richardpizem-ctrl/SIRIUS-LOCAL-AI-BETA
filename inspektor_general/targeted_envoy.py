"""Session-scoped use of approved, typed Envoy evidence."""
from dataclasses import dataclass
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic
from types import SimpleNamespace

from runtime5.envoy_aspects import ASPECTS, exact_source, suitable_topic
from .question_answering import answer_question


@dataclass(frozen=True)
class Offer:
    entity: str
    question: dict
    raw_text: str
    expires: float


def missing_aspect(result):
    trace = result.get("audit_trace") or {}
    aspect = tuple(trace.get("aspect", ()))
    return (result.get("targeted_envoy_eligible") is True and trace.get("verdict") == "gap" and trace.get("gaps") == ["missing_evidence"]
            and result.get("status") == "OK" and aspect in ASPECTS
            and suitable_topic(result.get("entity")))


def offer(runtime, graph, result, question, raw_text):
    if (getattr(runtime, "envoy_execution_layer", None) is None or not missing_aspect(result)
            or result["entity"] not in graph.entities):
        return None
    return Offer(result["entity"], dict(question), raw_text, monotonic() + 120)


def _save_candidate(runtime, graph, language, overlay, entity):
    """Make disk publication precede the in-memory update under the caller's lock."""
    from runtime5.kg_export_import_5 import KGExportImport5
    path = Path(runtime.en_file if language == "EN" else runtime.sk_file).resolve()
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, suffix=".json", delete=False) as handle:
            temporary = Path(handle.name)
        if KGExportImport5(overlay).export_to_file(str(temporary)).get("status") != "ok":
            return False
        os.replace(temporary, path)
        graph.entities[entity] = overlay.entities[entity]
        return True
    except OSError:
        return False
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def approved_lookup(runtime, pending, language):
    graph = runtime.kg_en if language == "EN" else runtime.kg_sk
    en = language == "EN"
    entity = pending.entity

    def answer(snapshot):
        return answer_question(snapshot, pending.question, language,
                               context_entity=entity, raw_text=pending.raw_text)

    def failure(sk, english, status="NOT_FOUND"):
        text = "SIRIUS [Envoy]: " + (english if en else sk)
        return {"entity": entity, "status": status, "message": text, "response": text}

    if monotonic() > pending.expires:
        return failure("Platnosť ponuky vypršala. Zadaj otázku znova.",
                       "The offer expired. Ask the question again.", "EXPIRED")
    current = answer(graph)
    if current.get("entity") != entity:
        return failure("Pojem už nie je jednoznačný. Zadaj otázku znova.",
                       "The topic has changed. Ask the question again.", "NEEDS_CLARIFICATION")
    if not missing_aspect(current):
        return current
    aspect, _, _ = ASPECTS[tuple(current["audit_trace"]["aspect"])]
    result = runtime.envoy_execution_layer.execute({
        "entity": f"envoy://local/{entity}", "language": language,
        "user_approved": True, "targeted_aspect": aspect,
    })
    data = result.get("normalized") or {}
    source, excerpt = data.get("provenance"), data.get("excerpt")
    if (result.get("status") != "envoy-success" or data.get("aspect") != aspect
            or not exact_source(source, entity, language)
            or not isinstance(excerpt, str) or not excerpt.strip() or len(excerpt) > 450):
        return failure("Pre požadovaný údaj som nenašiel použiteľný podklad. Nič som neuložil.",
                       "No usable evidence for that specific question. Nothing was saved.")
    record = graph.entities.get(entity)
    if not isinstance(record, dict) or not isinstance(record.get("attributes"), dict):
        return failure("Pojem sa nedá bezpečne uložiť.", "The topic cannot be saved safely.", "ERROR")
    key = "envoy_aspect_" + aspect
    if key in record["attributes"]:
        return failure("Existujúci záznam som neprepísal.", "The existing record was left unchanged.", "ERROR")
    attrs = {**record["attributes"], key: {"text": excerpt, **source}}
    overlay = SimpleNamespace(entities={**graph.entities, entity: {**record, "attributes": attrs}},
                              relations=graph.relations)
    grounded = answer(overlay)
    trace = grounded.get("audit_trace") or {}
    if (trace.get("verdict") != "audited" or not trace["claims"]
            or not any(c["predicate"] == key for c in trace["claims"])):
        return failure("Podklad neprešiel kontrolou. Nič som neuložil.",
                       "The evidence did not pass the audit. Nothing was saved.")
    if not _save_candidate(runtime, graph, language, overlay, entity):
        return failure("Podklad sa nepodarilo uložiť. Graf som nezmenil.",
                       "The evidence could not be saved. The graph was not changed.", "ERROR")
    return grounded
