"""One-turn, session-local question frame. Never holds an answer or approval.

An explicit question wins. A bounded ellipsis can fill one missing slot only.
A change of subject never copies the previous evidence, result or permission.
"""
from dataclasses import dataclass
import re
from .explanation_contract import key
from . import question_types as types

@dataclass(frozen=True)
class ContextFrame:
    entity: str | None
    aspect: tuple | None
    mode: str = "grounded"
    condition: str | None = None

_CHECK_MODES = {
    ("check","taxonomy"): "taxonomy",
    ("check","material_presence"): "presence",
    ("check","direct_relation"): "direct_relation",
}
# All current single-subject WHAT/HOW/WHY contracts except multi-clause WHY
# and polar checks, whose target/predicate is represented separately.
def carried_aspects():
    from .question_answering import ATTRIBUTES, RELATIONS
    return (set(ATTRIBUTES) | set(RELATIONS) | set(types.REFERENCE_PROPERTIES)
            | {("what","classification"),("what","planet_order_from_sun"),types.MEASURES})

def capture(result, legacy_answer, norm, language, *, selected=None):
    """Derive a frame from the actual delivered, unambiguous resolution."""
    trace=result.get("audit_trace") or {}
    aspect=tuple(trace.get("aspect") or ())
    entity=result.get("entity") or trace.get("entity")
    intent=(result.get("inspektor") or {}).get("intent")
    # Selected Envoy count is already separately validated. It can transfer
    # a count property to a new name but not an unpersisted remote subject.
    if selected and intent=="ENVOY_MEANING_COUNT_ANSWER":
        return selected
    if intent in {"SELF_DESCRIPTION","SELF_CLARIFY","SELF_CANCELLED","PROCEDURE_QUESTION",
                  "SOCIAL_CHITCHAT","ENVOY_RECIPE_RESULT","LOCAL_COMPARISON", "CONTEXT_REQUIRED"}:
        return None
    if not isinstance(entity,str) or not entity.strip():
        return None
    if trace.get("verdict")=="audited" and trace.get("claims"):
        from .scoped_composition import ASPECT as FRACTION_ASPECT, RULE as FRACTION_RULE
        if aspect == FRACTION_ASPECT and trace.get("quantity_basis") in {"volume", "mass"} and trace.get("condition"):
            return ContextFrame(entity, aspect, FRACTION_RULE, trace["condition"])
        from .molecular_composition import ASPECT as MOLECULAR, COUNT_ASPECT
        if aspect in {MOLECULAR,COUNT_ASPECT} and trace.get("quantity_basis") in {"one_molecule","formula_unit","written_formula"}:
            return ContextFrame(entity,aspect,"molecular",trace.get("condition"))
        if aspect in _CHECK_MODES:
            # An elliptical new subject after a negative/complex question
            # is ambiguous. Carry only the subject, not a guessed proposition.
            neg_words={"nie","nepatri","nepatria","nenachadza","nevyskytuje","neobsahuje","nema","nepouziva",
                       "not","isn't","aren't","doesn't","don't","never","preco","why","only","iba","all","vsetky"}
            if not set(norm.replace("’","'").split()) & neg_words and trace.get("condition"):
                mode=_CHECK_MODES[aspect]
                if mode=="direct_relation":
                    family=result.get("fact_question_family")
                    if family and not result.get("fact_question_negated"):
                        return ContextFrame(entity,aspect,"direct:"+family,trace["condition"])
                else:
                    return ContextFrame(entity,aspect,mode,trace["condition"])
            return ContextFrame(entity,None)
        # Fact-check about a count is a proposition, not the same as a
        # "how many" question. Only its subject can bind a new property.
        if intent=="FACT_CHECK":
            return ContextFrame(entity,None)
        if aspect in carried_aspects():
            return ContextFrame(entity,aspect)
        return ContextFrame(entity,None)
    # A missing property may still have a proven resolution. Retain the
    # subject/aspect, never any missing or unverified claim or prior consent.
    if (trace.get("verdict")=="gap" and trace.get("gaps")==["missing_evidence"]
            and trace.get("resolved_entity")==entity and trace.get("resolution_type") in {"direct","normalized"}
            and aspect in carried_aspects()):
        return ContextFrame(entity,aspect)
    if result.get("status")=="OK":
        if (intent in {"RUNTIME","ENVOY_MEANING_ANSWER"}
                and result.get("response_source")=="wikipedia_envoy"
                and (result.get("article_provenance") or {}).get("source_url")):
            return ContextFrame(entity,("what","definition"))
        if (intent=="RUNTIME" and entity==legacy_answer.get("entity")
                and re.match(r"^(?:co je|what is|kto je|who is) ",norm)):
            return ContextFrame(entity,("what","definition"))
        if intent=="RECIPE_QUESTION":
            return ContextFrame(entity,None)
    return None

_PRONOUNS = {
    "SK": {"to","ten","ta","ono","on","ona","tie","ony","oni","neho","nej","nich","toho","tom","nom","ho","ju","ich"},
    "EN": {"it","that","this","they","those","these","them"},
}
# Templates describe a missing SUBJECT, not a domain vocabulary. An explicit
# full question is parsed first and never overwritten by one of these.
_SHORT = {
    "SK": (
        (types.MATERIAL,r"z coho (?:sa )?(?:vyraba|vyrabaju|robi|robia|je vyrobene|je vyrobena|je vyrobeny|su vyrobene)"),
        (types.INGREDIENTS,r"z coho sa (?:sklada|skladaju)|co (?:to )?obsahuje"),
        (types.OXIDE_COMPOSITION,r"ake oxidy (?:to )?obsahuje"),
        (types.MILK_TYPE,r"z akeho mlieka sa vyrab(?:a|aju)"),
        (types.PRODUCTS_FROM,r"co sa z (?:toho|neho|nej|nich) (?:vyraba|vyrabaju)|co sa da z (?:toho|neho|nej|nich) vyrobit"),
        (types.USE,r"na co (?:sa )?(?:pouziva|pouzivaju|sluzi|sluzia)|k comu slu(?:zi|zia)"),
        (types.USERS_OF,r"(?:co|kto|ktory stroj|ktore stroje) (?:ho|ju|to|ich) (?:pouziva|pouzivaju)"),
        (types.ATOMIC_NUMBER,r"kolko (?:ma protonov|protonov ma)|ake (?:ma|je) (?:protonove|atomove) cislo"),
        (types.SYMBOL,r"aku (?:ma )?(?:chemicku )?znacku(?: ma)?|aka je (?:chemicka )?znacka"),
        (types.LATIN_NAME,r"aky (?:ma|je) latinsky nazov|ako sa povie po latinsky"),
        (("what","leg_count"),r"kolko (?:ma noh|noh ma)"),
        (("what","wheel_count"),r"kolko (?:ma kolies|kolies ma)"),
        (("what","seat_count"),r"kolko (?:ma sedadiel|sedadiel ma)"),
        (("what","classification"),r"do akej kategorie patri"),
        (("what","definition"),r"co (?:je|su) (?:to|ten|ta|ono|tie)"),
        (("how","operation"),r"ako funguj(?:e|u)"),
        (("why","operation"),r"preco funguj(?:e|u)"),
        (("where","habitat"),r"kde (?:zije|ziju|sa vyskytuje|sa vyskytuju)"),
        (("what","diet"),r"cim sa (?:zivi|zivia)|co (?:zerie|jedia|je)"),
        (("what","requirements"),r"co (?:potrebuje|potrebuju|vyzaduje|vyzaduju)"),
    ),
    "EN": (
        (types.MATERIAL,r"what (?:is|are) made (?:of|from)|what (?:raw materials|materials) (?:are used to make it|go into making it)"),
        (types.INGREDIENTS,r"what (?:does|do) (?:it|they) consist of|what (?:does|do) (?:it|they) contain"),
        (types.ATOMIC_NUMBER,r"what is (?:its|the) atomic number|how many protons"),
        (types.SYMBOL,r"what is (?:its|the) (?:chemical )?symbol"),
        (types.LATIN_NAME,r"what is (?:its|the) latin name"),
        (("what","leg_count"),r"how many legs"),
        (("what","wheel_count"),r"how many wheels"),
        (("what","seat_count"),r"how many seats"),
        (("what","classification"),r"what category (?:does|do) (?:it|they) belong to"),
        (("what","definition"),r"what (?:is|are) (?:it|that|this|they|these|those)"),
        (("where","habitat"),r"where (?:does|do) (?:it|they) live"),
        (("what","diet"),r"what (?:does|do) (?:it|they) eat|what (?:does|do) (?:it|they) feed on"),
        (("what","requirements"),r"what (?:does|do) (?:it|they) need"),
    ),
}

def bounded_ellipsis(text,language):
    normalized=key(text.strip().strip('"'+"\u201c\u201d\u201e").rstrip("?! ."))
    normalized=re.sub(r"^and " if language=="EN" else r"^a ","",normalized)
    for (kind,aspect),pattern in _SHORT[language]:
        if re.fullmatch(pattern,normalized):
            return {"topic":None,"kind":kind,"aspect":aspect}
    return None

def missing_subject_question(text, language, parsed):
    # These are complete, anchored grammatical ellipses, with no named topic.
    # A generic definition parser can otherwise mistake "its symbol" for a noun.
    if short := bounded_ellipsis(text,language):
        return short
    if parsed:
        topic=parsed.get("topic")
        if topic is None:
            return parsed
        if key(topic) in _PRONOUNS[language] and parsed.get("aspect")!="use_check":
            return {**parsed,"topic":None}
        return parsed
    return None


def replacement_topic(text,language,*,molecular=False):
    # A molecular frame may transfer its typed question to a written formula.
    # This branch accepts only a complete case-sensitive chemical notation;
    # all identities, provenance and scope are still proved by recheck().
    from .molecular_composition import _formula
    prefix=r"(?:and what about|what about|and) " if language=="EN" else r"(?:a co|a čo|a) "
    match=re.fullmatch(prefix+r"(\S{1,80})\?", " ".join(text.split()),re.I)
    # An unmistakable written formula (subscript/grouping) with no frame
    # must also reach the existing missing-context clarification, not ENVOY.
    # Letter-only tokens need a validated molecular frame to bypass the
    # existing noun-like shape restrictions ("CO" is not the word "čo").
    if match and (molecular or not match[1].isalpha()) and _formula(match[1]):
        return match[1]
    # Reuse the bounded noun-like shape but reject verbal/command-like tails,
    # conjunctions, and bare unanswered pronouns. Never execute it.
    term=types.count_followup_topic(text,language)
    if term is None:
        return None
    blocked={"potom","teraz","tak","inak","ok","ano","nie","este","dalej","otvor","zavri","spusti","vymaz",
             "odstran","uloz","posli","napis","oprav","sprav","urob","vysvetli","povedz","porovnaj","priprav",
             "cim","sa","robi","robis","potrebuje","funguje","je","vyraba","sklada","zivi",
             "then","now","next","please","yes","no","open","close","run","execute","delete","remove","save","send",
             "repair","fix","make","prepare","tell","explain","compare","show","do","does","need","works","help"}
    if set(key(term).split()) & (blocked | _PRONOUNS[language]):
        return None
    return term

def recheck(frame,topic,graph,language):
    """Rebuild only a typed predicate/target; always call a fresh verifier."""
    en=language=="EN"
    target=frame.condition
    if frame.mode=="molecular":
        from .molecular_composition import MolecularQuestion, reply_question
        return reply_question(graph,language,MolecularQuestion(topic,target),force=True)
    if frame.mode=="presence" and target in {"zemská atmosféra","Earth's atmosphere"}:
        from .material_presence import reply
        return reply(graph,language,f"Is {topic} present in the Earth's atmosphere?" if en
                     else f"Nachádza sa {topic} v zemskej atmosfére?")
    if frame.mode=="taxonomy":
        from .classification_pack import reply as taxonomy
        from .element_classification import reply as element
        if key(target) in {"chemical element","a chemical element","chemical elements","chemicky prvok","chemicke prvky"}:
            q=f"Is {topic} a chemical element?" if en else f"Je {topic} chemický prvok?"
        else:
            q=f"Does {topic} belong to {target}?" if en else f"Patrí {topic} medzi {target}?"
        return element(graph,language,q) or taxonomy(graph,language,q)
    if frame.mode.startswith("direct:"):
        from .fact_check import check
        family=frame.mode.split(":",1)[1]
        forms=({"type":"Is {a} a {b}?","possession":"Does {a} have {b}?","component":"Does {a} contain {b}?",
                "composition":"Does {a} consist of {b}?","use":"Does {a} use {b}?",
                "material_input":"Is {a} made from {b}?","material":"Is {a} made of {b}?",
                "membership":"Does {a} belong among {b}?"} if en else
               {"type":"Je {a} {b}?","possession":"Má {a} {b}?","component":"Obsahuje {a} {b}?",
                "use":"Používa {a} {b}?","material":"{a} sa vyrába z {b}?","membership":"Patrí {a} medzi {b}?"})
        if family in forms:
            with graph.write_lock:
                return check(graph,language,forms[family].format(a=topic,b=target),direct=True)
    return None

def bind_polar_pronoun(text,language,previous):
    """Only subject pronouns immediately following a polar auxiliary.

    Returns None for unrelated input; an empty string requests clarification.
    No substitution into an action, quote, arbitrary clause or topic name.
    """
    pattern=(r"(is|are|does|do|isn't|aren't|doesn't|don't) (it|they|this|that) (.+)" if language=="EN"
             else r"(je|sú|su|má|ma|majú|maju|obsahuje|používa|pouziva|patrí|patri|nie je|nemá|nema) (to|ono|on|ona|oni|tie|ony) (.+)")
    clean=" ".join(text.strip().rstrip("?! .").split()).replace("’","'")
    match=re.fullmatch(pattern,clean,re.I)
    if not match or (language=="EN" and key(match[3]).startswith("true")) or (language=="SK" and re.match(r"^pravda\b",key(match[3]))):
        return None
    if not previous or not previous.entity:
        return ""
    # No cross-topic/condition inheritance; the remaining explicit predicate
    # and object are parsed afresh by the ordinary fact checker.
    if not re.fullmatch(r"[\w .()'’/-]{1,96}",previous.entity):
        return ""
    return f"{match[1]} {previous.entity} {match[3]}?"


def audited_comparison_subject(result, language):
    """Only capture a single unambiguous, fully audited identity, never an answer."""
    trace=result.get("audit_trace") or {}
    intent=(result.get("inspektor") or {}).get("intent")
    entity=result.get("entity") or trace.get("entity")
    claims=trace.get("claims") or ()
    if (result.get("status")!="OK" or result.get("knowledge_gap") or
            trace.get("verdict")!="audited" or trace.get("language")!=language or
            trace.get("retries") or trace.get("gaps") or
            intent in {"SELF_DESCRIPTION","PROCEDURE_QUESTION","SOCIAL_CHITCHAT",
                       "LOCAL_COMPARISON","PROVENANCE","FACT_CHECK"} or
            not isinstance(entity,str) or not re.fullmatch(r"[\w .()'/-]{1,96}",entity) or
            not claims or not all(c.get("subject")==entity and c.get("evidence_ids") for c in claims)):
        return None
    if trace.get("entity")!=entity or (trace.get("resolved_entity") not in {None,entity}):
        return None
    return entity


def recent_comparison_topics(previous, result, language):
    """Bounded two-topic context; a third distinct subject starts a fresh pair.

    Context contains names only, never evidence, answer text or authority.
    Unknown, partial, denied, non-factual or ambiguous turns clear it.
    """
    entity=audited_comparison_subject(result,language)
    if entity is None:
        return ()
    if not previous:
        return (entity,)
    if key(previous[-1])==key(entity):
        return previous
    if len(previous)==1:
        return (previous[0],entity)
    return (entity,)
