"""Read-only, bilingual membership from explicitly sourced local facts."""
from contextlib import nullcontext
from functools import lru_cache
from pathlib import Path
import re
from urllib.parse import urlsplit

from runtime5.TECHNIC import ALIASES, _edges, taxonomy_path
from sirius_knowledge_exchange import strict_json
from . import auditor
from .explanation_contract import (
    PACK_CLASSIFICATION, TAXONOMY_CHAIN, Draft, Claim, Evidence, Request, key, taxonomy_relation,
)
from .general import _result


_PATH = Path(__file__).resolve().parents[1] / "knowledge_packs" / "invertebrate_classification_v1.json"
_OVERVIEW = {
    "SK": re.compile(r"(?:co su bezstavovce|co patri medzi bezstavovce|(?:ktore|ake) (?:zivocichy|zvierata|skupiny zivocichov) patria medzi bezstavovce|(?:uved )?(?:priklady|prehlad) bezstavovcov|co vies o bezstavovcoch|ake su skupiny bezstavovcov|ktore bezstavovce poznas)"),
    "EN": re.compile(r"(?:what are invertebrates|which (?:animals|animal groups) are invertebrates|(?:give )?examples of invertebrates|what animals belong to invertebrates|what do you know about invertebrates)"),
}
_EXAMPLES = {
    "SK": re.compile(r"(?:uved )?priklady (.+?)|(?:ktore|ake) (?:zivocichy|zvierata) patria medzi (.+?)"),
    "EN": re.compile(r"(?:(?:list|give) )?examples of (.+?)|which animals (?:are|belong to) (.+?)"),
}

_SAME_FAMILY = {
    "SK": re.compile(r"(?:patria|patri) (.+?) a (.+?) do (?:tej istej|rovnakej) celade"),
    "EN": re.compile(r"(?:do|does) (.+?) and (.+?) belong to (?:the )?same family|are (.+?) and (.+?) in (?:the )?same family"),
}

_DECLARATIVE = {
    "SK": re.compile(r"(.+?) (je|su|patri medzi|patria medzi|nie je|nie su|nepatri medzi|nepatria medzi) (.+)"),
    "EN": re.compile(r"(.+?) (is not|are not|belongs to|belong to|is|are) (.+)"),
}
_QUESTION = {
    "SK": re.compile(r"(?:(preco) )?(je|su|patri|patria) (.+?) (.+)"),
    "EN": re.compile(r"(?:(why) )?(is|are|do|does) (.+?) (.+)"),
}
_NEGATION = {"nie je", "nie su", "nepatri medzi", "nepatria medzi", "is not", "are not"}


@lru_cache(maxsize=1)
def _load():
    try:
        if _PATH.stat().st_size > 65536:
            return None
        data = strict_json(_PATH.read_bytes())
        if data["schema"] != "sirius.classification.v1":
            return None
        nodes, sources, links, overview = (data[k] for k in ("nodes", "sources", "links", "overview"))
        if not 1 <= len(nodes) <= 64 or not 1 <= len(links) <= 48:
            return None
        aliases = {"SK": {}, "EN": {}}
        for node, names in nodes.items():
            for lang, index in aliases.items():
                if not isinstance(names[lang], list) or not names[lang]:
                    return None
                for name in names[lang]:
                    if not isinstance(name, str) or not key(name) or key(name) in index:
                        return None
                    index[key(name)] = node
        for origin, title, url in sources.values():
            site = urlsplit(url)
            if not origin or not title or site.scheme != "https" or not site.hostname or site.username or site.password:
                return None
        if any(a == b or a not in nodes or b not in nodes or src not in sources for a, b, src in links):
            return None
        if len({(a, b) for a, b, _ in links}) != len(links):
            return None
        groups, examples = overview["groups"], overview["examples"]
        families = overview.get("families", [])
        if (overview["root"] not in nodes or len(groups) > 8 or len(examples) > 16 or len(families) > 8
                or any(n not in nodes for n in groups + examples + families)
                or len(set(families)) != len(families)):
            return None
        return nodes, sources, links, overview, aliases
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _node(index, term, language, *, role=None, labels=None, graph=None):
    if language == "EN":
        term = re.sub(r"^(?:an?|the) ", "", term)
    if role:
        from .grammar_forms import resolve_index_form
        return resolve_index_form(index,term,language,role,labels=labels,graph=graph)
    return index.get(term)


def _pair(body, language, index, wrapped, *, labels=None, graph=None):
    """Match only known curated names. Leave unrelated questions untouched."""
    norm = key(body.strip().rstrip("?.! "))
    candidates = []
    if (wrapped or body.rstrip().endswith("?")) and (match := _DECLARATIVE[language].fullmatch(norm)):
        left, verb, right = match.groups()
        candidates.append((left, right, verb in _NEGATION, False))
    if (match := _QUESTION[language].fullmatch(norm)) and not wrapped:
        why, verb, left, right = match.groups()
        if verb in {"patri", "patria"}:
            if " medzi " in norm:
                phrase = norm.removeprefix("preco ").split(maxsplit=1)[1]
                left, right = phrase.split(" medzi ", 1)
            else:
                return None
        elif verb in {"do", "does"}:
            if " belong to " in norm:
                phrase = norm.removeprefix("why ").split(maxsplit=1)[1]
                left, right = phrase.split(" belong to ", 1)
            else:
                return None
        elif language == "EN" and left in {"a", "an", "the"} and " " in right:
            head, right = right.split(" ", 1)
            left += " " + head
        # The subject and category can be multi-word known names.
        words = (left + " " + right).split()
        candidates.extend((" ".join(words[:i]), " ".join(words[i:]), False, bool(why))
                          for i in range(1, len(words)))
    from .topic_resolution import original_term
    matches = {
        (a, b, negated, why) for left, right, negated, why in candidates
        if (a := _node(index, original_term(body,left), language,role="membership",labels=labels,graph=graph))
        and (b := _node(index, original_term(body,right), language,role="membership",labels=labels,graph=graph)) and a != b
    }
    return next(iter(matches)) if len(matches) == 1 else None


def _snapshot(data, graph, language):
    nodes, sources, links, _, aliases = data
    labels = {node: names[language][0] for node, names in nodes.items()}
    snapshot = []
    for a, b, src in links:
        origin, title, url = sources[src]
        snapshot.append(Evidence(f"E{len(snapshot)+1}", language, labels[a], "relation", "is_a", labels[b],
                                 (("origin", origin), ("title", title), ("source_url", url))))
    index = aliases[language]
    disputed = set()
    for edge in _edges(graph):
        if edge.get("status") in {"pending", "proposed", "quarantined", "draft", "rejected"}:
            continue
        a, b = index.get(key(edge["source"])), index.get(key(edge["target"]))
        if a and key(edge["relation"]) in ALIASES and b != a:
            disputed.add(labels[a])
        if (a and b and taxonomy_relation(edge["relation"])
                and (edge.get("negated") is True or edge.get("polarity") == "negative")):
            snapshot.append(Evidence(f"E{len(snapshot)+1}", language, labels[a], "relation", "is_a", labels[b], (), True))
    return labels, tuple(snapshot), disputed


def _audit(subject, target, language, evidence, denied, disputed):
    request = Request(language, subject, PACK_CLASSIFICATION, condition=target)
    if denied is None:
        return _result(request, (), (), "rejected", 0, ("anti_graph_unavailable",))[1]
    if subject in disputed or target in disputed:
        return _result(request, (), (), "rejected", 0, ("alias_topic_mismatch",))[1]
    path = taxonomy_path(subject, target, evidence)
    if not path:
        return _result(request, (), (), "gap", 0, ("missing_evidence",))[1]
    if any(item.subject in disputed or item.value in disputed for item in evidence if item.id in path):
        return _result(request, (), (), "rejected", 0, ("alias_topic_mismatch",))[1]
    claim = Claim(TAXONOMY_CHAIN, subject, "taxonomy", target, path)
    verdict = auditor.inspect(request, evidence, Draft(request, (claim,)), denied)
    return _result(request, evidence, verdict.claims, verdict.status, 0, verdict.reasons)[1]


def reply(graph, language, body, *, wrapped=False):
    data = _load()
    if not data or len(body) > 180:
        return None
    nodes, _, _, info, aliases = data
    norm = key(body.strip().rstrip("?.! "))
    overview = bool(not wrapped and _OVERVIEW[language].fullmatch(norm))
    analogy = None
    if not wrapped and (match := _SAME_FAMILY[language].fullmatch(norm)):
        left, right = (_node(aliases[language], term, language) for term in match.groups() if term)
        analogy = (left, right) if left and right and left != right else None
    examples_of = None
    if not overview and not wrapped and (match := _EXAMPLES[language].fullmatch(norm)):
        examples_of = _node(aliases[language], next(x for x in match.groups() if x), language)
    pair = None if overview or examples_of else _pair(body, language, aliases[language], wrapped, labels={n:v[language][0] for n,v in nodes.items()}, graph=graph)
    # Dietary classes are a separate semantic axis, never taxonomic ranks.
    diets = info.get("logic", {}).get("diet_groups", ())
    if pair and any(node in diets for node in pair[:2]):
        pair = None
    if examples_of in diets:
        examples_of = None
    if not overview and not examples_of and analogy is None and pair is None:
        return None
    en = language == "EN"
    from sirius_paths import DATA_ROOT
    try:
        denied = auditor.read_anti_graph(DATA_ROOT / "anti_graph.json")
    except (OSError, ValueError):
        denied = None
    with getattr(graph, "write_lock", nullcontext()):
        labels, evidence, disputed = _snapshot(data, graph, language)
    if denied is not None:
        index = aliases[language]
        denied = denied | {
            (lang, key(labels[a]), predicate, key(labels[b]))
            for lang, source, predicate, target in denied
            if lang == language and predicate == "taxonomy"
            and (a := index.get(source)) and (b := index.get(target))
        }

    def audit(a, b):
        return _audit(labels[a], labels[b], language, evidence, denied, disputed)

    if analogy:
        # Comparison is explanatory only: each named entity must have a separate,
        # audited direct link to the same explicitly designated family.
        a, b = analogy
        families = []
        for example in analogy:
            supported = {}
            for family in info.get("families", ()):
                trace = audit(example, family)
                if trace["verdict"] == "audited" and len(trace["evidence"]) == 1:
                    supported[family] = trace
            families.append(supported)
        if len(families[0]) == len(families[1]) == 1 and families[0].keys() == families[1].keys():
            family = next(iter(families[0]))
            message = (f"Yes. {labels[a].capitalize()} and {labels[b]} belong to the same family: {labels[family]}."
                       if en else f"Áno. {labels[a].capitalize()} a {labels[b]} patria do rovnakej čeľade: {labels[family]}.")
            parts = [{"label": labels[example], "audit_trace": traces[family]}
                     for example, traces in zip(analogy, families)]
        else:
            message = ("I cannot verify a shared family from my local evidence."
                       if en else "Spoločnú čeľaď neviem potvrdiť z miestnych podkladov.")
            parts = []
        return {"entity": labels[a], "message": message, "response": message, "status": "OK",
                "knowledge_gap": not parts, "comparison_audit": parts,
                "inspektor": {"intent": "CLASSIFICATION_COMPARISON", "language": language}}

    if overview:
        parts, rows = [], []
        root = info["root"]
        for group in info["groups"]:
            gtrace = audit(group, root)
            if gtrace["verdict"] != "audited":
                continue
            examples = []
            parts.append({"label": labels[group], "audit_trace": gtrace})
            for example in info["examples"]:
                # Require the proposal to pass through the displayed group.
                if not audit(example, group)["claims"]:
                    continue
                trace = audit(example, root)
                if trace["verdict"] == "audited":
                    examples.append(labels[example])
                    parts.append({"label": labels[example], "audit_trace": trace})
            rows.append(f"• {labels[group].capitalize()}" + (": " + ", ".join(examples) if examples else ""))
        header = "Examples of invertebrate groups (not a complete list):" if en else "Príklady skupín bezstavovcov (nie úplný zoznam):"
        message = "\n".join([header, *rows]) if rows else ("I have no supported examples." if en else "Nemám doložené príklady.")
        return {"entity": labels[root], "status": "OK" if rows else "NOT_FOUND",
                "message": message, "response": message, "comparison_audit": parts,
                "inspektor": {"intent": "CLASSIFICATION_OVERVIEW", "language": language}}

    if examples_of:
        # Inverse lookup lists only descendants whose forward paths survive audit.
        # It never reverses the type-of predicate or implies a complete list.
        target = labels[examples_of]
        parts = []
        for example in labels:
            if example == examples_of:
                continue
            trace = audit(example, examples_of)
            if trace["verdict"] == "audited":
                parts.append({"label": labels[example], "audit_trace": trace})
            if len(parts) == 12:
                break
        if parts:
            prefix = "Supported examples (not exhaustive): " if en else "Doložené príklady (neúplný zoznam): "
            message = prefix + ", ".join(part["label"] for part in parts) + "."
        else:
            message = "I have no supported examples." if en else "Nemám doložené príklady."
        return {"entity": target, "status": "OK" if parts else "NOT_FOUND",
                "message": message, "response": message, "comparison_audit": parts,
                "inspektor": {"intent": "CLASSIFICATION_OVERVIEW", "language": language}}

    a, b, negated, why = pair
    trace = audit(a, b)
    if trace["verdict"] == "audited":
        path = [labels[a]] + [item["relation"]["target"] for item in trace["evidence"]]
        relation = " → ".join(path)
        message = (("No. " if negated else "" if why else "Yes. ") + "Supported classification: " + relation + "."
                   if en else ("Nie. " if negated else "" if why else "Áno. ") + "Doložené zaradenie: " + relation + ".")
        disposition = "contradicted" if negated else "supported"
    else:
        message = ("I cannot verify that classification from my local evidence."
                   if en else "Toto zaradenie z miestnych podkladov neviem potvrdiť.")
        disposition = "unknown"
    result = {"entity": labels[a], "status": "OK", "message": message, "response": message,
              "audit_trace": trace, "evidence": trace["evidence"], "knowledge_gap": disposition == "unknown",
              "inspektor": {"intent": "FACT_CHECK" if wrapped else "CLASSIFICATION_CHECK", "language": language}}
    if wrapped:
        result["claim_verdict"] = disposition
    return result
