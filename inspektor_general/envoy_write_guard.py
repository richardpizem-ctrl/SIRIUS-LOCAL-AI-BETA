"""Read-only Envoy sense preview and a separate, one-use local storage decision.

The user's confirmation identifies the intended article; it is not external
verification of truth. No unqualified redirect aliases or inferred edges.
"""
from dataclasses import dataclass
from time import monotonic
from types import SimpleNamespace
from copy import deepcopy
import re
import unicodedata
from urllib.parse import unquote, urlsplit, parse_qs

from runtime5.envoy_aspects import suitable_topic
from runtime5.envoy_normalizer_5 import complete_article_excerpt, disambiguation_intro
from .explanation_contract import key, Evidence
from .definition_context import classify
from .question_answering import answer_question
from .targeted_envoy import _save_candidate, AspectWrite, commit_aspect

TTL=120

@dataclass(frozen=True)
class Sense:
    requested: str
    entity: str
    title: str
    summary: str
    source: tuple
    language: str
    expires: float
    alias: str | None = None
    scope_kind: str = "exact"

def _title(text):
    # URL identity is stricter than a user-input spelling resolver. Preserve
    # both case and diacritics (for example CO/Co or two similar names).
    return " ".join(unicodedata.normalize("NFC",text).replace("_"," ").split())

def _source_valid(source,title,lang):
    if not isinstance(source,dict) or not all(isinstance(source.get(k),str) and source[k].strip() for k in ("origin","article_title","source_url")):
        return False
    if not isinstance(title,str) or key(source["origin"])!="wikipedia / envoy" or _title(source["article_title"])!=_title(title):
        return False
    try:
        u=urlsplit(source["source_url"])
        if u.scheme!="https" or u.netloc!=lang.lower()+".wikipedia.org" or u.fragment:return False
        if u.path.startswith("/wiki/"):
            return _title(unquote(u.path[6:]))==_title(title)
        if u.path=="/w/index.php":
            params=parse_qs(u.query)
            return (any(len(params.get(k,[]))==1 and params[k][0].isdigit() and int(params[k][0])>0 for k in ("curid","oldid"))
                    or "title" in params) and ("title" not in params or (len(params["title"])==1 and _title(params["title"][0])==_title(title)))
    except (ValueError,TypeError):
        return False
    return False

def _explicit_context(requested,title,scope):
    # A qualified source may bind the exact, explicitly qualified user term,
    # never the bare stem. The existing transport derives this scope only
    # after exact qualified lookup or a named-section match.
    if scope=="qualified":return requested
    if scope=="documented_form":
        a,b=key(requested).split(),key(title).split()
        if a==b:return title.casefold()
        if len(a)==len(b)>=2 and a[:-1]==b[:-1] and a[-1].startswith(b[-1]) and 0<len(a[-1])-len(b[-1])<=2:
            return requested
        return None
    # General explicit parenthetical syntax is accepted only when identical.
    if re.search(r"\s\([^()]+\)$",requested):
        return title.casefold() if key(requested)==key(title) else None
    # The transport may return an ordinary article even if the request supplied
    # a free-form context. Do not silently drop it on persistence.
    if re.search(r"\b(?:in|as|for|v|vo|na|ako|pre)\s+\S",key(requested)) and key(requested)!=key(title):
        return None
    return title.casefold()

def _evidence(candidate):
    return Evidence("candidate",candidate.language,candidate.entity,"attribute","zhrnutie",candidate.summary,
                    candidate.source+(("legacy_acquisition","stored_envoy"),))

def make_sense(requested,payload,language):
    title=payload.get("title")
    summary=payload.get("summary") or payload.get("content")
    source=payload.get("provenance")
    if (language not in {"SK","EN"} or not suitable_topic(requested) or not suitable_topic(title)
            or not isinstance(summary,str) or not summary.strip() or len(summary)>750
            or complete_article_excerpt(summary,len(summary))!=summary
            or disambiguation_intro(summary) or not _source_valid(source,title,language)):
        return None
    entity=_explicit_context(requested,title,payload.get("scope_kind"))
    if not entity or not suitable_topic(entity):return None
    # Ordinary cross-title responses are not identity evidence. Require a
    # transport-recorded redirect, verified qualified lookup, or documented form.
    # A redirect can offer its precise destination but never assert equivalence.
    alias=None
    if key(requested)!=key(title) and payload.get("scope_kind") not in {"qualified","documented_form","selected"}:
        # Only a literal, delimited alternate name in the recorded article can
        # justify an alias. A redirect or fuzzy search ranking alone cannot.
        from .professor_aliases import _article_alias_proof
        attrs={"stav":"obohatené_cez_envoy","zhrnutie":summary,"zhrnutie_provenance":source}
        if not _article_alias_proof(requested,title,attrs,language):
            return None
        alias=requested
    candidate=Sense(requested,entity,title,summary,tuple((k,source[k]) for k in ("origin","article_title","source_url")),language,monotonic()+TTL,alias,payload.get("scope_kind") or "exact")
    return candidate if classify(_evidence(candidate),entity,language) else None

def _result(candidate,language,**extra):
    en=language=="EN"
    if candidate is None:
        message=("SIRIUS [Envoy]: No complete, topic-bound definition with a matching recorded source; nothing was saved." if en else
                 "SIRIUS [Envoy]: Nemám úplnú definíciu zodpovedajúceho významu s presným zdrojom; nič som neuložil.")
        return dict(status="NOT_FOUND",message=message,response=message)
    source=dict(candidate.source)
    message=(f"SIRIUS [Envoy]: Article found for '{candidate.requested}': {candidate.title}\n{candidate.summary}\n"
             f"Nothing has been saved. Is this the intended meaning? Save it under '{candidate.entity}'? [YES/NO]" if en else
             f"SIRIUS [Envoy]: Pre pojem „{candidate.requested}“ som našiel článok: {candidate.title}\n{candidate.summary}\n"
             f"Nič som neuložil. Je to význam, ktorý myslíš? Uložiť ho pod názvom „{candidate.entity}“? [ÁNO/NIE]")
    if candidate.alias:
        message=message.replace("[YES/NO]",f" (also store the explicitly documented alternate name '{candidate.alias}')? [YES/NO]") if en else message.replace("[ÁNO/NIE]",f" (aj s výslovne doloženým názvom „{candidate.alias}“)? [ÁNO/NIE]")
    return dict(status="pending_confirmation",message=message,response=message,entity=candidate.entity,
                response_source="wikipedia_envoy",article_provenance=source,envoy_write_candidate=candidate,**extra)

def preview(requested,payload,language):
    candidate=make_sense(requested,payload,language)
    if candidate is None and suitable_topic(payload.get("title")) and _source_valid(payload.get("provenance"),payload["title"],language):
        title=payload["title"]
        message=(f"SIRIUS [Envoy]: The article '{title}' does not establish the requested meaning of '{requested}'. Ask a new question with the exact intended meaning. Nothing was saved."
                 if language=="EN" else f"SIRIUS [Envoy]: Článok „{title}“ nedokladá požadovaný význam pojmu „{requested}“. Zadaj novú otázku s presným významom. Nič som neuložil.")
        return dict(status="NEEDS_CLARIFICATION",message=message,response=message)
    return _result(candidate,language)

def commit(runtime,candidate,language):
    if isinstance(candidate,AspectWrite):
        return commit_aspect(runtime,candidate,language)
    en=language=="EN"
    def fail(sk,english,status="NOT_FOUND"):
        msg="SIRIUS [Envoy]: "+(english if en else sk)
        return dict(status=status,message=msg,response=msg)
    if not isinstance(candidate,Sense) or candidate.language!=language or monotonic()>=candidate.expires:
        return fail("Ponuka uloženia vypršala. Nič som neuložil.","The save offer expired. Nothing was saved.","EXPIRED")
    if (not _source_valid(dict(candidate.source),candidate.title,language)
        or complete_article_excerpt(candidate.summary,len(candidate.summary))!=candidate.summary
        or not classify(_evidence(candidate),candidate.entity,language)):
        return fail("Podklad neprešiel kontrolou; nič som neuložil.","The evidence failed review; nothing was saved.")
    graph=runtime.kg_en if en else runtime.kg_sk
    entity=candidate.entity
    with graph.write_lock:
        # Never overwrite existing definitions, user assertions, or a
        # differently spelled/ambiguous spelling of a known subject.
        from .topic_resolution import qualified_candidates
        if candidate.scope_kind not in {"qualified","selected"} and "(" not in entity and qualified_candidates(entity,graph.entities,language):
            return fail("Existujú iné doložené významy. Zadaj presný názov; nič som neuložil.","Other stored meanings exist. Ask for the exact title; nothing was saved.")
        colliding=[name for name in graph.entities if key(name)==key(entity) and name!=entity]
        if colliding:
            return fail("Názov koliduje s uloženým pojmom. Nič som neuložil.","Name conflicts with a stored topic. Nothing was saved.")
        old=deepcopy(graph.entities.get(entity,{"name":entity,"attributes":{},"relations":[]}))
        attrs=old.get("attributes")
        if not isinstance(attrs,dict):
            return fail("Záznam sa nedá bezpečne uložiť.","The record cannot be saved safely.","ERROR")
        if any(attrs.get(k) for k in ("definition","definition_brief","definicia","definícia","zhrnutie","summary","overview","text")) or attrs.get("type")=="alias":
            return fail("Existujúci poznatok som neprepísal.","The existing record was left unchanged.")
        source=dict(candidate.source)
        updated={**old,"attributes":{**attrs,"stav":"obohatené_cez_envoy","nazov":entity,
                "zhrnutie":candidate.summary,"zhrnutie_provenance":source}}
        from runtime5.kg_quality_review import blocked_attribute
        if any(blocked_attribute(graph.quality_quarantine,entity,k,v) for k,v in updated["attributes"].items() if attrs.get(k)!=v):
            return fail("Podklad je v karanténe. Nič som neuložil.","Evidence is quarantined. Nothing was saved.")
        if candidate.alias:
            from .professor_aliases import _article_alias_proof
            from .topic_resolution import qualified_candidates
            if (not _article_alias_proof(candidate.alias,candidate.title,updated["attributes"],language)
                    or any(key(n)==key(candidate.alias) for n in graph.entities)
                    or qualified_candidates(candidate.alias,graph.entities,language)):
                return fail("Alternatívny názov nie je jednoznačný. Nič som neuložil.","Alternate name is ambiguous. Nothing was saved.")
            overlay=deepcopy(graph)
            overlay.entities[entity]=updated
            overlay.add_entity(candidate.alias,{"type":"alias"})
            if not overlay.add_relation(candidate.alias,"alias",entity,record={"source":candidate.alias,"relation":"alias","target":entity,
                "origin":source["origin"],"source_url":source["source_url"],"article_title":source["article_title"]}):
                return fail("Alternatívny názov sa nedá bezpečne pridať.","Alternate name cannot be safely added.")
        else:
            overlay=SimpleNamespace(entities={**graph.entities,entity:updated},relations=graph.relations,
                                    quality_quarantine=getattr(graph,"quality_quarantine",[]))
        # Independently reconstruct the definition against the exact scoped
        # topic, not the raw user's words or already rendered text.
        answer=answer_question(overlay,{"kind":"what","aspect":"definition","topic":entity},language,
            raw_text=("What is " if en else "Čo je ")+entity+"?",strict_topic=True)
        trace=answer.get("audit_trace") or {}
        claims=trace.get("claims") or []
        if trace.get("verdict")!="audited" or not claims or not any(c.get("subject")==entity and c.get("predicate")=="zhrnutie" for c in claims):
            return fail("Audítor neschválil konkrétny poznatok; nič som neuložil.","The Auditor did not approve this exact evidence; nothing was saved.")
        if not _save_candidate(runtime,graph,language,overlay,entity,alias=candidate.alias):
            return fail("Uloženie zlyhalo. Graf som nezmenil.","Saving failed. The graph was not changed.","ERROR")
        runtime._alias_dict_cache=None
        message=answer["message"]+"\n"+(f"Saved under '{entity}'." if en else f"Uložené pod názvom „{entity}“.")
        return {**answer,"message":message,"response":message}

