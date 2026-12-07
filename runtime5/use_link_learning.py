"""Recognize bounded, affirmative subject-use-object statements for confirmation."""
import re

from inspektor_general.topic_resolution import exact, has_alias_edge, spelling_equivalent, surface
from runtime5.TECHNIC import _attributes, _edges

_NOUN = r"[^\W\d_]+(?:[- ][^\W\d_]+){0,5}"
_SK_USE = re.compile(rf"({_NOUN}?) pou[žz][íi]va(?:j[úu])? ({_NOUN})")
_EN_USE = re.compile(rf"({_NOUN}?) uses? ({_NOUN})")
# Re-use the same explicit relation labels as the inverse and polar question paths.
RELATIONS = {"SK": "používa", "EN": "uses"}
_NON_SUBJECT = {
    "SK": {"čo", "co", "kto", "ktorý", "ktory", "ktoré", "ktore", "ktorá", "ktora",
           "aký", "aky", "aké", "ake", "ako", "prečo", "preco", "kedy", "kde", "či", "ci",
           "povedz", "zisti", "ukáž", "ukaz", "prosím", "prosim", "ja", "ty", "my", "vy",
           "on", "ona", "ono", "oni", "to", "ak", "keď", "ked", "na", "používa", "pouziva",
           "je", "sú", "su", "vieš", "vies", "chcem", "chceš", "chces", "keďže", "kedze"},
    "EN": {"what", "which", "who", "where", "why", "when", "how", "does", "do", "did",
           "is", "are", "can", "could", "would", "should", "will", "please", "tell",
           "show", "find", "use", "i", "you", "we", "they", "it", "he", "she", "if", "whether"},
}
_EXTRA_CLAUSE = {
    "SK": {"a", "alebo", "aj", "nie", "nikdy", "vždy", "vzdy", "možno", "mozno", "údajne",
           "udajne", "len", "iba", "vraj", "občas", "obcas", "používa", "pouziva", "či", "ci",
           "môže", "moze", "môžu", "mozu", "mal", "mala", "by"},
    "EN": {"and", "or", "not", "never", "always", "only", "may", "might", "must",
           "possibly", "allegedly", "sometimes", "uses", "use", "if"},
}


def parse_use_link(raw):
    """Return original names, not the fallback's lemmatized phrase."""
    statement = exact(raw).removesuffix(".").strip()
    for language, pattern in (("SK", _SK_USE), ("EN", _EN_USE)):
        match = pattern.fullmatch(statement)
        if not match:
            continue
        source, target = (surface(part, language) for part in match.groups())
        words = source.split()
        if (not words or not target or words[0] in _NON_SUBJECT[language]
                or set(words + target.split()) & _EXTRA_CLAUSE[language]):
            return None
        return language, source, target
    return None


def bind_use_link(graph, source, target, language):
    """Rebind on confirmation. Alias redirects are never proof for writes."""
    edges = _edges(graph)
    names = graph.entities

    def choose(term, *, allow_new=False, inflect=False):
        if has_alias_edge(term, edges, language):
            return None
        found = [name for name in names if spelling_equivalent(term, name)]
        if not found and inflect and language == "SK" and term.endswith("u"):
            # A bounded accusative ending, requiring a unique existing noun.
            # Do not strip the ending, use edit distance, or create a node.
            candidate = term[:-1] + "a"
            if has_alias_edge(candidate, edges, language):
                return None
            found = [name for name in names if spelling_equivalent(candidate, name)]
        if not found:
            return term if allow_new and " " not in term else None
        if len(found) != 1 or _attributes(names[found[0]]).get("type") == "alias":
            return None
        return found[0]

    left, right = choose(source, allow_new=True), choose(target, inflect=True)
    return (left, RELATIONS[language], right) if left and right and left != right else None
