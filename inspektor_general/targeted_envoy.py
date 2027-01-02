"""Session-scoped use of approved, typed Envoy evidence."""
from dataclasses import dataclass
from copy import deepcopy
import os
import re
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


@dataclass(frozen=True)
class ClaimSearch:
    claim: str
    expires: float
    language: str


def shareable_claim(claim):
    # A single bounded plain-text query, not links, contact details, filenames,
    # markup, or instructions to MediaWiki's advanced search operators.
    return (isinstance(claim, str) and 4 <= len(claim) <= 240
            and re.fullmatch(r"[\w .,()%’'−-]+", claim) is not None
            and any(char.isalpha() for char in claim))


# Explicit evidence gaps eligible for a consented, read-only source search.
# Never offer on a rejected audit, conflicting evidence, ambiguity or a
# missing permissions/denial registry.
_GAP_REASONS = frozenset({
    "missing_evidence", "missing_periodic_table_entry",
    "missing_material_presence_evidence", "missing_mixture_component",
    "missing_mixture_location",
})
_PRIVATE = frozenset({
    "my","mine","our","ours","your","yours","personal","private","confidential",
    "password","passcode","credential","credentials","token","secret","address",
    "phone","email","account","bank","passport","pin","ssn",
    "moj","moja","moje","mojho","moju","mna","mne","nas","nasa","nase","nasu",
    "tvoj","tvoja","tvoje","sukromny","sukromna","sukromne","osobne",
    "heslo","prihlasenie","prihlasovacie","token","tajne","adresa","telefon",
    "email","ucet","bankovy","pas","rodne","pin",
})
_ACTIONS = frozenset({
    "run","execute","delete","download","upload","send","open","install",
    "spusti","vykonaj","vymaz","odstran","stiahni","nahraj","odosli","otvor","nainstaluj",
})


def public_claim(claim):
    """Conservative plain public-topic prefilter; consent still mandatory."""
    from .explanation_contract import key
    if not shareable_claim(claim):return False
    words=set(re.findall(r"[^\W\d_]+",key(claim)))
    if words & (_PRIVATE|_ACTIONS):return False
    # Long identifiers or phone-like sequences never belong in the prompt.
    if re.search(r"\d(?:[ -]?\d){6,}",claim):return False
    return True


def gap_offer(result,original,language,*,wrapped=False):
    """Only one exact, user-readable public factual query, with no network."""
    from .fact_check import extract
    from .direct_fact import is_polar,clean
    trace=result.get("audit_trace") or {}
    reasons=set(trace.get("gaps") or ())
    if (result.get("knowledge_gap") is not True or trace.get("verdict")!="gap"
            or not reasons or not reasons<=_GAP_REASONS
            or result.get("status") in {"NEEDS_CLARIFICATION","ERROR"}
            or result.get("claim_verdict") not in {None,"unknown"}):
        return None
    if wrapped:
        candidate=extract(original)
        if not candidate:return None
    else:
        if not is_polar(original,language) and not (language=="SK" and re.fullmatch(r"(?:ne)?nachádza sa .+? v .+",clean(original),re.I)):return None
        candidate=clean(original)
    if not public_claim(candidate):return None
    return ClaimSearch(candidate, monotonic()+120, language)


def attach_gap_offer(result,pending,language):
    # Keep the original result status and unknown verdict. The command
    # creates a separate, quoted approval; merely saying YES is not consent.
    hint=("If you want possible public sources, type Use Envoy." if language=="EN"
          else "Ak chceš vyhľadať možné verejné zdroje, napíš Použi Envoy.")
    return {**result,"message":result["message"]+"\n"+hint,
            "response":result["message"]+"\n"+hint}


def followup_command(text):
    """Recognize common imperative forms, never a question about Envoy."""
    from .controller import normalize

    return re.fullmatch(
        r"(?:(?:tak |teraz |prosim )?(?:pouzi|skus) envoy|"
        r"(?:tak )?skus to cez envoy|"
        r"(?:tak )?(?:over|hladaj|vyhladaj|dohladaj)(?: to)? cez envoy|"
        r"(?:then |please |now )?(?:use|try) envoy|"
        r"(?:then )?(?:check|verify|look up|search for)(?: that| it)? (?:with|using|via) envoy)",
        normalize(text.strip().strip('"“”„«»'))) is not None


def claim_offer_text(claim, language):
    if language == "EN":
        return f"Send this query to Wikipedia via Envoy to find possible sources?\n“{claim}”\n[YES/NO]"
    return f"Poslať tento dopyt na Wikipédiu cez Envoy a hľadať možné zdroje?\n„{claim}“\n[ÁNO/NIE]"


def lookup_claim_candidates(runtime, pending, language):
    en = language == "EN"
    if pending.language != language or not public_claim(pending.claim):
        return ("The claim scope is invalid; nothing was sent." if en else "Neplatný rozsah dopytu; nič som neodoslal."), "NOT_SUPPORTED"
    if monotonic() > pending.expires:
        return ("The offer expired. Ask the question again." if en else
                "Platnosť ponuky vypršala. Zadaj otázku znova."), "EXPIRED"
    layer = getattr(runtime, "envoy_execution_layer", None)
    if layer is None:
        return ("Envoy is unavailable." if en else "Envoy nie je dostupný."), "NOT_SUPPORTED"
    result = layer.execute({"claim_search": pending.claim, "language": language, "user_approved": True})
    if result.get("status") != "envoy-candidates":
        return ("Envoy could not search for sources. Nothing was saved." if en else
                "Envoy nemohol vyhľadať zdroje. Nič som neuložil."), "NOT_FOUND"
    rows = result["candidates"]
    if not rows:
        return ("Envoy found no candidate articles. The claim is not verified. Nothing was saved." if en else
                "Envoy nenašiel možné články. Tvrdenie nie je overené. Nič som neuložil."), "NOT_FOUND"
    head = ("Possible articles from Wikipedia (not verification of the claim):" if en else
            "Možné články z Wikipédie (nie overenie tvrdenia):")
    lines = [f"• {row['title']} — {row['url']}" for row in rows]
    return "\n".join([head, *lines, "Nothing was saved." if en else "Nič som neuložil."]), "OK"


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


def _save_candidate(runtime, graph, language, overlay, entity, *, alias=None):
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
        if alias:
            graph.entities[alias] = overlay.entities[alias]
            graph.relations = overlay.relations
            graph.relation_index = overlay.relation_index
        return True
    except OSError:
        return False
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


@dataclass(frozen=True)
class AspectWrite:
    offer: Offer
    source: tuple
    excerpt: str
    aspect: str
    language: str
    expires: float

def _aspect_result(runtime, candidate, language, *, save=False):
    from .envoy_write_guard import _source_valid
    graph=runtime.kg_en if language=="EN" else runtime.kg_sk
    en=language=="EN"
    entity=candidate.offer.entity
    def failure(sk,english,status="NOT_FOUND"):
        text="SIRIUS [Envoy]: "+(english if en else sk)
        return dict(entity=entity,status=status,message=text,response=text)
    if candidate.language!=language or monotonic()>=candidate.expires:
        return failure("Ponuka uloženia vypršala. Nič som neuložil.","The save offer expired. Nothing was saved.","EXPIRED")
    source=dict(candidate.source)
    if not exact_source(source,entity,language) or not _source_valid(source,source.get("article_title"),language):
        return failure("Zdroj nezodpovedá pojmu.","The source does not match the topic.")
    from runtime5.envoy_normalizer_5 import complete_article_excerpt
    if complete_article_excerpt(candidate.excerpt,len(candidate.excerpt))!=candidate.excerpt:
        return failure("Neúplný podklad.","Incomplete evidence.")
    if candidate.aspect=="definition":
        # In a known topic, reject an unrelated defining sentence, as in the
        # shared definition gate. The source title alone is not evidence.
        from .envoy_write_guard import make_sense
        if make_sense(entity,{"title":source["article_title"],"summary":candidate.excerpt,
                             "provenance":source,"scope_kind":"exact"},language) is None:
            return failure("Definícia nezodpovedá pojmu.","The definition does not match the topic.")
    def answer(snapshot):
        return answer_question(snapshot,candidate.offer.question,language,
                               context_entity=entity,raw_text=candidate.offer.raw_text)
    with graph.write_lock:
        current=answer(graph)
        if current.get("entity")!=entity or not missing_aspect(current):
            return current
        record=graph.entities.get(entity)
        if not isinstance(record,dict) or not isinstance(record.get("attributes"),dict):
            return failure("Pojem sa nedá bezpečne uložiť.","The topic cannot be saved safely.","ERROR")
        key="envoy_aspect_"+candidate.aspect
        if key in record["attributes"]:
            return failure("Existujúci záznam som neprepísal.","The existing record was left unchanged.","ERROR")
        attrs={**record["attributes"],key:{"text":candidate.excerpt,**source}}
        overlay=SimpleNamespace(entities={**graph.entities,entity:{**record,"attributes":attrs}},
            relations=graph.relations,quality_quarantine=getattr(graph,"quality_quarantine",[]))
        grounded=answer(overlay)
        trace=grounded.get("audit_trace") or {}
        if trace.get("verdict")!="audited" or not trace["claims"] or not any(c["predicate"]==key for c in trace["claims"]):
            return failure("Podklad neprešiel kontrolou. Nič som neuložil.","The evidence did not pass the audit. Nothing was saved.")
        if save:
            if not _save_candidate(runtime,graph,language,overlay,entity):
                return failure("Podklad sa nepodarilo uložiť. Graf som nezmenil.","The evidence could not be saved. The graph was not changed.","ERROR")
            saved_message=grounded["message"]+"\n"+("Evidence saved." if en else "Podklad uložený.")
            return {**grounded,"message":saved_message,"response":saved_message}
        question=(f"Is this the intended meaning of '{entity}'? Save this evidence from '{source['article_title']}'? [YES/NO]"
                  if en else f"Je toto význam pojmu „{entity}“, ktorý myslíš? Uložiť podklad z článku „{source['article_title']}“? [ÁNO/NIE]")
        msg=grounded["message"]+"\n"+("Nothing has been saved. " if en else "Nič som neuložil. ")+question
        return {**grounded,"status":"pending_confirmation","message":msg,"response":msg,"envoy_write_candidate":candidate,
                "preview_candidate_predicate":key}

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
    candidate=AspectWrite(deepcopy(pending),tuple(source.items()),excerpt,aspect,language,monotonic()+120)
    return _aspect_result(runtime,candidate,language)

def commit_aspect(runtime,candidate,language):
    return _aspect_result(runtime,candidate,language,save=True)
