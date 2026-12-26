"""Read confirmed user copulas as local statements, never as external proof.

The original directed relation remains the single persisted fact. The reader
does not trust Professor's cached explanatory prose, create a type edge,
or change an existing sourced definition. Legacy user-origin edges remain
readable without a migration.
"""
import re
from .explanation_contract import key

USER_DEFINITION = "stored_user_definition"
USER_DESCRIPTION = "stored_user_description"
ORIGINS = {"SK": "pou\u017e\u00edvate\u013e", "EN": "user"}
METHOD = "confirmed_user_statement_v1"
LEGACY = "legacy_user_origin"
UNVERIFIED = "user_asserted"
_INACTIVE = {"pending", "proposed", "quarantined", "draft", "rejected"}
_COPULAS = {"SK": {"je", "su"}, "EN": {"is", "are"}}
_OTHER_SOURCES = ("source_url","envoy_source_url","zdroj","article_title","title",
                  "professor_rule","provenance","alias_binding","scope","unit",
                  "qualifier","condition","quantifier")


def copula_language(predicate):
    if not isinstance(predicate, str):
        return None
    return next((lang for lang,verbs in _COPULAS.items() if key(predicate) in verbs), None)


def foreign_copular_declaration(text, language):
    """Recognize only clear standalone declarations, never a question/token."""
    if not isinstance(text,str) or not text.strip() or "?" in text or "\n" in text or len(text)>400:
        return None
    words=key(text).split()
    if not words or words[0] in {"co","kto","ako","preco","kde","kedy","aky","aka","ake",
        "what","who","how","why","where","when","which","is","are","do","does","je","su",
        "kg","porovnaj","compare","show","tell","povedz","vysvetli","explain"}:
        return None
    other="EN" if language=="SK" else "SK"
    m=re.fullmatch(r"([\w -]{2,96}?)\s+(" + (
        r"is|are" if other=="EN" else r"je|s\u00fa|su") + r")\s+(.+)",text.strip(),re.I)
    return other if m else None


def user_marker(record):
    return (record.get("origin") in ORIGINS.values() or record.get("verification_status")==UNVERIFIED) or any(
        field in record for field in ("learning_method","learned_language"))


def usable_value(value):
    return (isinstance(value,str) and 1<=len(value.strip())<=384
            and 1<=len(value.split())<=48 and value==value.strip()
            and any(c.isalpha() for c in value)
            and not any(ord(c)<32 or c in "?!;" for c in value)
            and not re.search(r"https?://|\b(?:ignore previous|ignore all|system prompt)\b",value,re.I))


def explicit_definition(predicate,value,language):
    """A bounded class/definition cue, not a proof of class membership.

    Ordinary unspecified copula statements remain descriptions (partial
    answers), never silently elevated to a full definition.
    """
    if copula_language(predicate)!=language or not usable_value(value):
        return False
    v=key(value)
    if language=="SK":
        return bool(re.match(r"^(?:druh|typ|forma|trieda|kategoria|oznacenie|skupina|druhom|typom|formou)\s+\S",v))
    if language=="EN":
        if re.match(r"^(?:a |an )?(?:kind|type|form|class|category|group) of\s+\S",v):
            return True
        # An article normally introduces a nominal description. Do not
        # treat time, quantity or degree idioms as class/definition cues.
        if re.match(r"^(?:a|an)\s+(?:bit|little|lot|few|couple|hour|minute|second|day|week|month|year)\b",v):
            return False
        return bool(re.match(r"^(?:a|an)\s+[a-z][a-z-]+(?:\s|$)",v))
    return False


def record_sources(record,language):
    """Return a strictly local source for an original user-origin relation."""
    if (not isinstance(record,dict) or record.get("origin")!=ORIGINS.get(language)
            or copula_language(record.get("relation"))!=language
            or not isinstance(record.get("source"),str)
            or not record["source"].strip()
            or not usable_value(record.get("target"))
            or record.get("status") in tuple(_INACTIVE)
            or any(record.get(field) for field in _OTHER_SOURCES)):
        return None
    # Fields added by the new writer must be complete and agree with the
    # selected graph. Old origin-only edges retain explicit legacy provenance.
    fields=("learning_method","learned_language","verification_status")
    if any(field in record for field in fields):
        if (record.get("learning_method")!=METHOD or record.get("learned_language")!=language
                or record.get("verification_status")!=UNVERIFIED):
            return None
        method=METHOD
    else:
        method=LEGACY
    return {"origin":ORIGINS[language],"verification_status":UNVERIFIED,
            "learned_language":language,"learning_method":method}


def valid_evidence(item,language):
    """Auditor rechecks the exact stored-relation snapshot and provenance."""
    sources=dict(item.sources)
    return (item.kind=="relation" and item.language==language
            and copula_language(item.predicate)==language and usable_value(item.value)
            and set(sources)=={"origin","verification_status","learned_language","learning_method"}
            and sources["origin"]==ORIGINS.get(language)
            and sources["verification_status"]==UNVERIFIED
            and sources["learned_language"]==language
            and sources["learning_method"] in {METHOD,LEGACY})
