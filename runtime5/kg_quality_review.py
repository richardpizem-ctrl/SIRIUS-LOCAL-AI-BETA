"""Read-only inventory and explicit, record-level quarantine of legacy KG data.

No graph file is rewritten by this module. A reviewed candidate is materialized
separately, with exact archived records; restoring requires the unchanged candidate.
Absence of provenance, weak labels and disambiguations are review signals, not vetoes.
"""
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import argparse
import json

from sirius_knowledge_exchange import canonical, strict_json

SCHEMA = "sirius.kg-quality-review.v1"
FIELDS = ("definition_brief", "definition", "zhrnutie", "text", "envoy_aspect_definition")
BLOCKED = {"pending", "proposed", "quarantined", "draft", "rejected"}


def digest(value):
    return sha256(canonical(value)).hexdigest()


def relation_fingerprint(record):
    return digest(record)


def quarantine_records(data):
    entries = data.get("quality_quarantine", [])
    if not isinstance(entries, list):
        raise ValueError("invalid_quality_quarantine")
    for item in entries:
        if (not isinstance(item, dict) or item.get("kind") not in {"relation", "attribute"}
                or not isinstance(item.get("record"), dict) or not item.get("reason")
                or item.get("fingerprint") != digest(item["record"])):
            raise ValueError("invalid_quality_quarantine_entry")
    return deepcopy(entries)


def is_quarantined(entries, record):
    if not entries:
        return False
    fingerprint = relation_fingerprint(record)
    return any(item.get("kind") == "relation" and item.get("fingerprint") == fingerprint
               for item in entries)


def unsourced_proposal_blocked(entries, record):
    """An unsourced proposal cannot silently resurrect a quarantined assertion."""
    triplet = tuple(record.get(k) for k in ("source", "relation", "target"))
    return any(item.get("kind") == "relation" and tuple(item["record"].get(k) for k in ("source", "relation", "target")) == triplet
               for item in entries)


def blocked_attribute(entries, subject, label, value):
    if not entries or label != "professor_explanation" or not isinstance(value, dict):
        return False
    record = {"subject": subject, "attribute": label, "value": value}
    if any(item.get("kind") == "attribute" and item["fingerprint"] == digest(record) for item in entries):
        return True
    return any(isinstance(p, dict) and unsourced_proposal_blocked(entries, p)
               for p in value.get("premises", []))


def definition_kind(attrs, entity, language):
    """Match the stored-definition gate, without guessing sources or meanings."""
    from runtime5.envoy_normalizer_5 import article_lead, complete_article_excerpt, disambiguation_intro
    seen = []
    for field in FIELDS:
        value = attrs.get(field)
        for item in value if isinstance(value, list) else [value]:
            record = item if isinstance(item, dict) else {"text": item}
            text = record.get("text")
            if not isinstance(text, str) or not text.strip():
                continue
            if record.get("status") in BLOCKED:
                seen.append("inactive_definition")
                continue
            if field == "zhrnutie" and attrs.get("stav") == "obohatené_cez_envoy":
                lead = article_lead(text)
                if disambiguation_intro(lead):
                    seen.append("ambiguous_summary")
                    continue
                if not complete_article_excerpt(lead, len(lead)):
                    seen.append("incomplete_summary")
                    continue
            if field == "envoy_aspect_definition":
                # This field requires exact article identity in the answer path.
                from runtime5.envoy_aspects import exact_source
                if not exact_source(record, entity, language):
                    seen.append("incomplete_source")
                    continue
            return "definition_present"
    return seen[0] if seen else "no_definition"


def inventory(data, language):
    if language not in {"SK", "EN"}:
        raise ValueError("invalid_language")
    from professor.content_quality import classify_content
    from professor.technic_explanation import protected_topics, topic_fragment_reason
    from runtime5.TECHNIC import _attributes
    from inspektor_general.topic_resolution import spelling_equivalent
    graph = SimpleNamespace(entities=data["entities"], relations=data["relations"])
    content = classify_content(graph, language, protected=protected_topics(graph, language))
    outgoing, incoming = defaultdict(list), defaultdict(list)
    candidates, relation_counts = [], Counter()
    seen = Counter()
    known = {name.casefold() for name in graph.entities}
    for i, record in enumerate(graph.relations):
        if not isinstance(record, dict) or not all(isinstance(record.get(k), str) and record[k].strip()
                    for k in ("source", "relation", "target")):
            relation_counts["malformed"] += 1
            continue
        s, r, t = (record[k] for k in ("source", "relation", "target"))
        outgoing[s.casefold()].append(record)
        incoming[t.casefold()].append(record)
        fp = relation_fingerprint(record)
        seen[fp] += 1
        reasons = []
        if r.casefold() == "alias" and not spelling_equivalent(s, t):
            reasons.append("alias_requires_review")
        if s.casefold() not in known or t.casefold() not in known:
            reasons.append("missing_endpoint")
        if content.get(s) == "procedure" or content.get(t) == "procedure":
            reasons.append("procedure_edge")
        if not any(record.get(k) for k in ("origin", "source_url", "provenance", "sources", "zdroj")):
            reasons.append("unrecorded_relation_origin")
        if seen[fp] > 1:
            reasons.append("exact_duplicate")
        # No automatic factual conclusions from lexical heuristics.
        relation_counts.update(reasons)
        if reasons:
            candidates.append({"index": i, "fingerprint": fp, "record": deepcopy(record),
                               "signals": reasons})
    topics, counts = {}, Counter()
    for name, info in graph.entities.items():
        attrs = _attributes(info)
        kind = definition_kind(attrs, name, language)
        fragment = content.get(name) or topic_fragment_reason(name, language)
        if attrs.get("type") == "alias":
            category = "alias"
        elif fragment and kind != "definition_present":
            category = "review_label"
        elif kind == "no_definition" and (outgoing[name.casefold()] or incoming[name.casefold()]):
            category = "edge_only"
        elif kind == "no_definition":
            category = "empty_or_metadata_only"
        else:
            category = kind
        source = any(attrs.get(k) for k in ("source_url", "zhrnutie_provenance", "origin", "sources", "zdroj"))
        counts[category] += 1
        topics[name] = {"category": category, "definition": kind, "label_signal": fragment,
                        "source_marker": bool(source)}
    return {"schema": SCHEMA, "language": language, "snapshot": digest(data),
            "entities": len(graph.entities), "relations": len(graph.relations),
            "categories": dict(counts), "relation_signals": dict(relation_counts),
            "topics": topics, "relation_review": candidates,
            "quarantined": len(quarantine_records(data))}


def preview(data, language, selections):
    """Selections are exact index+hash+reason, not lowercase assertion keys."""
    if language not in {"SK", "EN"} or not isinstance(selections, list):
        raise ValueError("invalid_review")
    chosen = []
    indexes = set()
    for item in selections:
        i = item.get("index")
        why = item.get("reason")
        if (type(i) is not int or i in indexes or not 0 <= i < len(data["relations"])
                or not isinstance(why, str) or not why.strip()):
            raise ValueError("invalid_selection")
        record = data["relations"][i]
        if item.get("fingerprint") != relation_fingerprint(record):
            raise ValueError("stale_record")
        indexes.add(i)
        chosen.append({"kind": "relation", "index": i, "fingerprint": digest(record),
                       "record": deepcopy(record), "reason": why.strip()})
    return {"schema": SCHEMA, "language": language, "snapshot": digest(data), "selected": chosen}


def stage(data, review, *, approved_checksum):
    if digest(review) != approved_checksum or review.get("snapshot") != digest(data):
        raise ValueError("stale_or_unapproved_review")
    expected = preview(data, review.get("language"), review.get("selected"))
    if expected != review:
        raise ValueError("invalid_review")
    candidate = deepcopy(data)
    archived = quarantine_records(candidate)
    selected = review["selected"]
    indices = {item["index"] for item in selected}
    candidate["relations"] = [r for i, r in enumerate(candidate["relations"]) if i not in indices]
    archived.extend(deepcopy(selected))
    # Cached Professor explanations depend on premises, not just display text.
    # Archive only caches that actually cite a removed assertion, and retain all
    # other attributes and the complete original record.
    affected = {tuple(item["record"].get(k) for k in ("source", "relation", "target"))
                for item in selected}
    for subject, entity in candidate["entities"].items():
        attrs = entity.get("attributes", entity)
        cached = attrs.get("professor_explanation")
        if not isinstance(cached, dict):
            continue
        premises = cached.get("premises", [])
        if any(isinstance(p, dict) and tuple(p.get(k) for k in ("source", "relation", "target")) in affected
               for p in premises):
            record = {"subject": subject, "attribute": "professor_explanation", "value": deepcopy(cached)}
            archived.append({"kind": "attribute", "record": record, "fingerprint": digest(record),
                             "reason": "cached_explanation_depends_on_quarantined_relation"})
            del attrs["professor_explanation"]
    candidate["quality_quarantine"] = archived
    receipt = {"schema": SCHEMA, "language": review["language"], "original": digest(data),
               "candidate": digest(candidate), "review": digest(review)}
    return candidate, receipt


def restore(candidate, original, receipt):
    if (receipt.get("schema") != SCHEMA or digest(candidate) != receipt.get("candidate")
            or digest(original) != receipt.get("original")):
        raise ValueError("stale_restore")
    return deepcopy(original)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    parser.add_argument("--language", required=True, choices=["SK", "EN"])
    parser.add_argument("--report", type=Path, required=True, help="New report file, never overwrites")
    parser.add_argument("--review", type=Path, help="Explicit reviewed selection JSON")
    parser.add_argument("--approved-checksum", help="SHA256 of canonical reviewed selection")
    parser.add_argument("--candidate", type=Path, help="New candidate file; never the original")
    args = parser.parse_args()
    graph = strict_json(args.graph.read_bytes())
    if args.review or args.candidate or args.approved_checksum:
        if not all((args.review, args.candidate, args.approved_checksum)):
            parser.error("Staging requires review, approved checksum and new candidate path")
        review = strict_json(args.review.read_bytes())
        if review.get("language") != args.language or args.candidate.resolve() == args.graph.resolve():
            parser.error("Wrong language or attempted source overwrite")
        if args.report.exists() or args.candidate.exists():
            parser.error("Report and candidate must be new paths")
        candidate, receipt = stage(graph, review, approved_checksum=args.approved_checksum)
        with args.candidate.open("x", encoding="utf-8") as stream:
            json.dump(candidate, stream, ensure_ascii=False, indent=2)
        with args.report.open("x", encoding="utf-8") as stream:
            json.dump(receipt, stream, ensure_ascii=False, indent=2)
        print(json.dumps(receipt))
        return
    report = inventory(graph, args.language)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print(json.dumps({key: report[key] for key in ("entities", "relations", "categories", "relation_signals")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
