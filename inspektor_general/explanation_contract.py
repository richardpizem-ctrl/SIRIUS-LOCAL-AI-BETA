"""Immutable contract for BETA's read-only explanation path."""
from dataclasses import dataclass
import re
import unicodedata


ATTRIBUTE = "stored_attribute"
RELATION = "stored_relation"
NEGATIVE_RELATION = "stored_negative_relation"
DIRECT_RELATION = ("check", "direct_relation")
TAXONOMY = "taxonomy_two_steps"
TAXONOMY_CHAIN = "sourced_taxonomy_chain"
PACK_CLASSIFICATION = ("check", "taxonomy")
PRESENCE = ("check", "material_presence")
PRESENCE_CHAIN = "sourced_material_presence"
MIXTURE_COMPONENT = "component_of_mixture"
MIXTURE_PRESENT = "mixture_present_in"
PRESENT = "present_in"
RELATED_DESCRIPTION = "related_topic_description"
CLASSIFICATION = ("what", "classification")
CONDITIONAL_CAUSE = ("why", "condition")
LIMIT = 64


def key(text):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                           if not unicodedata.combining(c)).split())


@dataclass(frozen=True)
class Evidence:
    id: str
    language: str
    subject: str
    kind: str
    predicate: str
    value: str
    sources: tuple
    negative: bool = False

    def text(self):
        if self.kind == "attribute":
            return self.value
        return f"{self.subject} — {self.predicate} → {self.value}." if not self.negative else (
            ("Záporný podklad: " if self.language == "SK" else "Negative evidence: ") +
            f"{self.subject} — {self.predicate} → {self.value}.")

    def as_record(self):
        common = {"evidence_id": self.id, "text": self.text(), "provenance": dict(self.sources)}
        if self.kind == "attribute":
            return {**common, "attribute": self.predicate}
        return {**common, **({"negative": True} if self.negative else {}), "relation": {"source": self.subject, "relation": self.predicate,
                                      "target": self.value}}


@dataclass(frozen=True)
class Claim:
    rule: str
    subject: str
    predicate: str
    value: str
    evidence_ids: tuple

    def as_record(self, claim_id):
        return {"claim_id": claim_id, "subject": self.subject, "predicate": self.predicate,
                "value": self.value, "rule_id": self.rule, "evidence_ids": list(self.evidence_ids)}


@dataclass(frozen=True)
class TopicResolution:
    requested_term: str
    resolved_entity: str
    resolution_type: str
    route: str
    matched_label: str | None = None


@dataclass(frozen=True)
class Request:
    language: str
    entity: str
    aspect: tuple
    resolution: TopicResolution | None = None
    condition: str | None = None
    condition_auxiliary: str | None = None


@dataclass(frozen=True)
class Draft:
    request: Request
    claims: tuple
    gaps: tuple = ()


def taxonomy_relation(predicate):
    # Narrower than TECHNIC's generic membership exploration: "belongs to"
    # might describe a group, owner or place, not a subclass.
    from runtime5.TECHNIC import membership_claim
    if key(predicate) not in {"je druh", "is a type of", "is a kind of", "is_a"}:
        return False
    return membership_claim({"source": "a", "relation": predicate, "target": "b"}) is not None


def definition_relation(predicate, value, language):
    if taxonomy_relation(predicate):
        return True
    if language == "SK":
        return key(predicate) == "je" and key(value) in {
            "chemicky prvok", "chemicky prvok periodickej tabulke prvkov",
            "chemicky prvok periodickej tabulky prvkov",
        }
    return key(predicate) == "is" and key(value) in {"chemical element", "a chemical element"}


def overview_relation(predicate, language):
    """Predicates allowed for an explicit outgoing overview edge."""
    allowed = {"vytvara", "uvolnuje", "pouziva sa na"} if language == "SK" else {
        "produces", "releases", "is used for"}
    return key(predicate).replace("_", " ") in allowed


_CONDITION_MODIFIERS = frozenset({"not", "never", "always", "only", "sometimes", "often", "usually",
                                 "ever", "still", "already", "also", "even", "just", "barely"})


def condition_matches(request, stored):
    """Allow only the leading verb's present tense inflection after do/does."""
    asked = request.condition
    if not asked or not isinstance(stored, str):
        return False
    if asked == stored:
        return True
    if request.language != "EN" or request.condition_auxiliary not in {"do", "does"}:
        return False
    verb, sep, rest = asked.partition(" ")
    if not re.fullmatch(r"[a-z]{2,}", verb) or verb in _CONDITION_MODIFIERS:
        return False
    irregular = {"have": "has", "go": "goes", "do": "does"}
    if verb in irregular:
        third_person = irregular[verb]
    elif re.search(r"[^aeiou]y$", verb):
        third_person = verb[:-1] + "ies"
    elif verb.endswith(("s", "sh", "ch", "x", "zz")):
        third_person = verb + "es"
    else:
        third_person = verb + "s"
    return stored == third_person + sep + rest


def assertion(language, subject, predicate, value):
    if definition_relation(predicate, value, language) and not taxonomy_relation(predicate):
        return (language, key(subject), "taxonomy", key("chemický prvok" if language == "SK" else "chemical element"))
    semantic_predicate = "taxonomy" if predicate == "taxonomy" or taxonomy_relation(predicate) else key(predicate)
    return (language, key(subject), semantic_predicate, key(value))
