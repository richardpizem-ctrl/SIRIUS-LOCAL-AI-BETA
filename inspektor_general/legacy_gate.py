"""Fail closed at the legacy factual-read boundary.

Never certify text emitted by the legacy matcher. Reconstruct the request
from the original words, use the active language graph and publish only
the independent Auditor's result. The old response is not a premise.
"""
import re
from contextvars import ContextVar
DEFER_RENDER=ContextVar("sirius_legacy_render",default=False)
from .explanation_contract import key
from .question_answering import answer_question, route_question

def _gap(language, reason="legacy_no_audited_evidence"):
    en=language=="EN"
    msg=("SIRIUS: I cannot establish this answer from audited local evidence. Please specify the subject or ask a more precise question."
         if en else "SIRIUS: Túto odpoveď neviem doložiť auditovanými lokálnymi podkladmi. Spresni pojem alebo otázku.")
    return {"status":"NOT_FOUND","message":msg,"response":msg,"knowledge_gap":True,
            "audit_trace":{"verdict":"gap","gaps":[reason],"claims":[],"evidence":[]}}

def read_request(runtime,data,result):
    if not isinstance(result,dict) or str(result.get("status","")).upper() not in {"OK","PARTIAL","SUCCESS"}:
        return result
    trace=result.get("audit_trace") or {}
    if trace.get("verdict") in {"audited","gap","rejected"}:
        return result
    raw=data.get("input","").strip()
    if not raw:return result
    language="EN" if str(data.get("language","SK")).upper().startswith("EN") else "SK"
    norm=key(raw).rstrip("?.! ")
    # A reply to a previously approved action/learning request is not a
    # factual read. External sourced previews and consent are distinct.
    if norm in {"yes","no","ano","nie","n","y"}:return result
    if result.get("response_source") in {"wikipedia_envoy","wikipedia_envoy_count"}:
        return result
    # Legacy use/formation/comparison/procedure/direct KG paths can all
    # produce OK with no trace. Never recover the subject from their output.
    action=(result.get("dispatcher_result") or {}).get("action")
    question,_,_=route_question(raw,language)
    factual=bool(question or raw.endswith("?") or re.match(
        r"^(?:co|kto|ako|preco|kde|kedy|aky|aka|ake|kolko|what|who|how|why|where|when|which|tell|povedz|informacie|compare|porovnaj)\b",norm)
        or action in {"KG_QUERY","KG_RELATIONS","PROCEDURAL","KG_EXPLORE"})
    if not factual:
        # A bare graph term is a read, not an asserted sentence. Do not
        # reinterpret explicit tool or learning requests as fact queries.
        try:
            parsed=runtime.parser.parse(raw)
        except (ValueError,TypeError,AttributeError):
            return _gap(language)
        if parsed.get("intent") not in (None,"kg.query","unknown"):
            return result
        if not result.get("entity"):return result
        question={"topic":raw.rstrip("?.! "),"kind":"what","aspect":"definition"}
        factual=True
    if not factual:return result
    if not question or not question.get("topic"):
        return _gap(language)
    graph=runtime.kg_en if language=="EN" else runtime.kg_sk
    try:
        # Never pass guessed aliases or the legacy answer to the Auditor.
        with graph.write_lock:
            audited=answer_question(graph,question,language,raw_text=raw,strict_topic=True)
    except (ValueError,KeyError,TypeError,AttributeError,RuntimeError,OSError):
        return _gap(language,"legacy_audit_failed")
    trace=audited.get("audit_trace") or {}
    if trace.get("verdict")=="audited" and trace.get("claims"):
        # All published content comes from the independently audited result,
        # not the legacy renderer. A labelled local/user context may remain
        # partial, never be represented as newly verified truth.
        return audited
    # Preserve a real auditor rejection/gap if it safely contains no claims.
    if trace.get("verdict") in {"gap","rejected"} and not trace.get("claims"):
        return _gap(language, (trace.get("gaps") or ["legacy_no_audited_evidence"])[0])
    return _gap(language)
