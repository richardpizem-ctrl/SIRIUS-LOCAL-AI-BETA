"""Conservative one-hop name resolution for Professor proposals.

The graph alias is a candidate, not evidence. Require an explicit alternate
name in a recorded article or an exact, reviewed relation-context source.
Never broaden a specific name to a general equivalence.
"""
from functools import lru_cache
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, unquote

from .topic_resolution import exact, exact_label_matches, qualified_candidates, spelling_equivalent
from runtime5.TECHNIC import ALIASES, _attributes, _node

_INACTIVE = {"pending", "proposed", "quarantined", "draft", "rejected"}


@lru_cache(maxsize=1)
def _contexts():
    path = Path(__file__).resolve().parents[1] / "knowledge_packs" / "professor_alias_contexts_v1.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema") != "sirius.professor-alias-contexts.v1":
            return ()
        rows = data["bindings"]
        fields = {"language", "subject", "relation", "alias", "canonical",
                  "source_title", "source_url", "evidence"}
        for row in rows:
            if (set(row) != fields or row["language"] not in {"SK", "EN"}
                    or not all(isinstance(v, str) and 0 < len(v.strip()) <= 500 for v in row.values())
                    or exact(row["alias"]) == exact(row["canonical"])):
                return ()
            url = urlsplit(row["source_url"])
            if url.scheme != "https" or not url.hostname or url.username or url.password:
                return ()
        return tuple(rows)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return ()


def _article_alias_proof(alias, canonical, attrs, language):
    from runtime5.envoy_normalizer_5 import article_lead, complete_article_excerpt, disambiguation_intro
    text, source = attrs.get("zhrnutie"), attrs.get("zhrnutie_provenance")
    if (attrs.get("stav") != "obohatené_cez_envoy" or not isinstance(text, str)
            or not text or len(text) > 4000 or not isinstance(source, dict)
            or source.get("status") in tuple(_INACTIVE) or source.get("negated") is True
            or source.get("polarity") == "negative"):
        return None
    title, url = source.get("article_title"), source.get("source_url")
    if (not isinstance(title, str) or not isinstance(url, str)
            or exact(title) != exact(canonical)
            or _node(source.get("origin", "")) not in {"wikipédia / envoy", "wikipedia / envoy", "wikipedia"}):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if (parts.scheme != "https" or parts.netloc != language.lower()+".wikipedia.org"
            or parts.fragment or parts.query or not parts.path.startswith("/wiki/")
            or exact(unquote(parts.path[6:]).replace("_", " ")) != exact(title)):
        return None
    lead = article_lead(text)
    if disambiguation_intro(lead) or complete_article_excerpt(lead, len(lead)) != lead:
        return None
    first = re.split(r"(?<=[.!?])\s+", lead, maxsplit=1)[0]
    if len(first) > 300 or not first.endswith("."):
        return None
    prefix = re.escape(exact(title))
    suffix = re.escape(exact(alias))
    indicator = (r"(?:also known as|also called)" if language == "EN"
                 else r"(?:známy aj ako|známa aj ako|známe aj ako|nazývaný aj|nazývaná aj|nazývané aj|tiež nazývaný|tiež nazývaná)")
    copula = r"(?:is|are)" if language == "EN" else r"(?:je|sú)"
    # Delimit the name, so a shared word, uncertain/multiple or qualified
    # alternate label cannot accidentally bind.
    pattern = prefix + r"(?:, " + indicator + " " + suffix + r",| \(" + indicator + " " + suffix + r"\)) " + copula + r"\s+.+\."
    if re.fullmatch(pattern, exact(first)):
        return {"alias_source_title": title, "alias_source_url": url,
                "alias_evidence": first, "alias_binding": "explicit_stored_alternate_name"}
    return None


def resolve_alias(entities, edges, language, subject, relation, alias):
    """Return canonical key and recorded evidence, or no binding.

    The caller must independently verify the literal grammatical form in
    the original assertion. A conflicting direct key, homonym, alias chain,
    inactive edge or multiple targets is never silently selected.
    """
    if not isinstance(alias, str) or len(exact(alias)) < 3 or qualified_candidates(alias, entities, language):
        return None
    name = exact(alias)
    if exact_label_matches(name, entities, edges, language):
        return None
    # A real concept with the same spelling cannot be silently hidden by an
    # outgoing alias edge, even if exact_label_matches excludes its source.
    from runtime5.TECHNIC import _label
    if any(_attributes(info).get("type") != "alias" and
           (exact(k) == name or exact(_label(k, entities)) == name)
           for k, info in entities.items()):
        return None
    aliases = [e for e in edges if _node(e["relation"]) in ALIASES and exact(e["source"]) == name]
    if len(aliases) != 1:
        return None
    edge = aliases[0]
    if (edge.get("status") in tuple(_INACTIVE) or edge.get("negated") is True
            or edge.get("polarity") == "negative"
            or _attributes(entities.get(edge["source"])).get("type") != "alias"):
        return None
    target = edge["target"]
    if target not in entities or exact_label_matches(target, entities, edges, language) != [target]:
        return None
    if (qualified_candidates(target, entities, language) or
            any(_node(e["relation"]) in ALIASES and exact(e["source"]) == exact(target) for e in edges)):
        return None
    attrs = _attributes(entities[target])
    label = attrs.get("nazov") or attrs.get("name") or target
    if not isinstance(label, str) or not spelling_equivalent(target, label):
        return None
    proof = _article_alias_proof(name, label, attrs, language)
    if proof is None:
        rows = [r for r in _contexts() if r["language"] == language and
                exact(r["alias"]) == name and exact(r["canonical"]) == exact(target) and
                exact(r["subject"]) == exact(subject) and exact(r["relation"]) == exact(relation)]
        if len(rows) != 1:
            return None
        row = rows[0]
        proof = {"alias_source_title": row["source_title"], "alias_source_url": row["source_url"],
                 "alias_evidence": row["evidence"], "alias_binding": "reviewed_relation_context"}
    return target, {"alias_name": name, **proof}


def binding_current(edge, entities, edges, language):
    if not edge.get("alias_binding"):
        return True
    if (edge.get("professor_rule") != "explicit_stored_sentence_v1"
            or not all(isinstance(edge.get(k),str) and edge[k].strip()
                       for k in ("source","relation","target","alias_name","alias_binding",
                                 "alias_source_title","alias_source_url","alias_evidence"))):
        return False
    result = resolve_alias(entities, edges, language, edge["source"], edge["relation"], edge.get("alias_name"))
    return bool(result and result[0] == edge["target"] and
                all(edge.get(k) == v for k,v in result[1].items()))
