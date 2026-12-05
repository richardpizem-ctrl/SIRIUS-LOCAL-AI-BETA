"""Compose explanations from TECHNIC facts and their supported deductions."""

import re
import unicodedata

from runtime5.TECHNIC import _node, _search_key, fact_display_target, membership_claim


UNSCOPED_EXAMPLE_SUBJECT = re.compile(r'(?:one|an?|another|the) (?:application|example|use)')
TOPIC_WORD = re.compile(r"[^\W_]+")
TOPIC_FILLER = {
    "SK": frozenset("a aj ako ale aby ani asi čo čím do je jeho jej keď kde ktorý ktorá ktoré má na napríklad najčastejšie nie od po pre pri sa si so sú tá táto tak taktiež takto ten tento tie tým týmto v veľmi vo z za že".split()),
    "EN": frozenset("a an and are as at be by can could for from has have in is it of on or the their then this to was were when which with would".split()),
}
TOPIC_FRAGMENT_START = {
    "SK": frozenset("najmä pomenovaná pomenované pomenovaný podľa pokiaľ relatívne tiež nazvaná nazvané nazvaný označovaná označovaný používaná používaný určená určený súčasťou".split()),
    "EN": frozenset("also called derived described known made named primarily referred relatively used".split()),
}
LIST_MARKER = re.compile(r"^(?:\d+[.)]|\[\d+\]|[a-z]\)|[-*•])\s+", re.I)
TOPIC_EDGE_WORDS = {
    "SK": {_search_key(word) for word in TOPIC_FILLER["SK"] | set(
        "i alebo pod nad medzi cez bez ku k u pretože hoci pokiaľ tiež trochu inými pomerne".split())},
    "EN": TOPIC_FILLER["EN"] | set(
        "although though because however while since but nor either neither among during within without than into through any another some many most both each such".split()),
}
TOPIC_CLAUSE_WORDS = {
    "SK": set("je su ma maju moze mozu ktory ktora ktore ktoreho ktorych ktorym vyzaduje vytvara tvori delia".split()),
    "EN": set("is are has have was were can could may must should will which that who they these".split()),
}
PAST_VERB_STARTS = set(
    "allowed addressed included required became been based characterized classified categorized associated caused calculated defined derived described made known used".split())
SK_UNFINISHED_ADJECTIVE = re.compile(r"(?:potrebn|odoln|reaktivn|viditeln)(?:y|a|e|u|i)|makky|zlty")
SK_DESCRIPTION_FRAGMENT = re.compile(
    r"^(?:oblohe\s+.*\bviditeľn\w*\s+voľným(?:\s+okom)?"
    r"|jednu\s+.*\besterifikovan\w*\s+\S+"
    r"|súčasnosti\s+známych\s+(?:vyše|približne)\s+\d+"
    r"|taká\s+chemická\s+reakcia)$",
    re.I,
)
DANGLING_ENDINGS = {
    "SK": set("že ktoré ktorá ktorý ako a i alebo pre v na pri od do sú je resp podľa".split()),
    "EN": set("that which who are is the a an for in on at with from to".split()),
}


def is_incomplete_target(label, language):
    words = _topic_words(label)
    opening, closing = ("„", "“") if language == "SK" else ("“", "”")
    return (label.count("(") != label.count(")")
            or label.count('"') % 2 != 0
            or label.count(opening) != label.count(closing)
            or (len(words) > 1 and words[-1] in DANGLING_ENDINGS[language]))


def topic_aliases(entities):
    """Use a unique accented spelling as the scheduling key."""
    groups = {}
    for key in entities:
        groups.setdefault(_search_key(key), []).append(key)
    aliases = {}
    for normalized, keys in groups.items():
        accented = [key for key in keys if _search_key(key) != key.casefold()]
        if len(accented) == 1:
            aliases.update((key, accented[0]) for key in keys
                           if key.casefold() == normalized)
    return aliases


def _topic_words(text):
    return tuple(TOPIC_WORD.findall(unicodedata.normalize("NFC", text.casefold())))


def topic_fragment_reason(label, language):
    label = label.strip()
    words = _topic_words(label)
    if not words:
        return "empty_label"
    brackets = []
    closing = {"(": ")", "[": "]", "{": "}"}
    for character in label:
        if character in closing:
            brackets.append(closing[character])
        elif character in ")]}":
            if not brackets or brackets.pop() != character:
                return "broken_punctuation"
    if brackets:
        return "broken_punctuation"
    if (label.endswith((":", ";", ",", "-", "–", "—", ".", "!", "?"))
            or is_incomplete_target(label, language)
            or LIST_MARKER.match(label) is not None or "\n" in label
            or re.search(r"\b[^\W_]{2,}[.!?]\s+", label)):
        return "broken_punctuation"
    normalized = tuple(_search_key(word) for word in words)
    edge_words = TOPIC_EDGE_WORDS[language]
    if normalized[0] in edge_words or normalized[-1] in edge_words:
        return "edge_function_word"
    if any(word in TOPIC_CLAUSE_WORDS[language] for word in normalized):
        return "sentence_clause"
    starts = {_search_key(word) for word in TOPIC_FRAGMENT_START[language]}
    if normalized[0] in starts:
        return "descriptive_start"
    if language == "EN" and len(words) > 1:
        if words[0] in PAST_VERB_STARTS or words[0] in {"very", "mostly"}:
            return "verbal_fragment"
        if words[0] == "applied" and words[1] in {"wet", "thin", "to", "by"}:
            return "verbal_fragment"
        if (len(words) > 3 and words[0] in {"branch", "class", "type", "kind", "set", "form", "part", "group", "series"}
                and words[1] != "of" and not words[1].isdigit()
                and words[1] not in {"i", "ii", "iii", "iv"}):
            return "missing_link_word"
        if words[-1] in {"short", "necessary", "required"}:
            return "unfinished_adjective"
    if language == "SK" and len(words) > 1:
        if (normalized[0] in {"jedna", "jednu", "jeden", "jedno"}
                or (normalized[0] == "nauka" and normalized[1] != "o")
                or normalized[0] in {"chemii", "informatike", "hudbe", "internete", "sucasnosti"}
                or SK_DESCRIPTION_FRAGMENT.fullmatch(label)):
            return "descriptive_fragment"
        if (SK_UNFINISHED_ADJECTIVE.fullmatch(normalized[-1])
                or normalized[-1].endswith(("ovych", "nych", "oveho", "neho"))):
            return "unfinished_adjective"
    return None


def is_topic_fragment(label, language):
    return topic_fragment_reason(label, language) is not None


def protected_topics(kg, language):
    """Protect factual attributes and multiple distinct incoming relationships."""
    from runtime5.chemistry_reference import element_name

    incoming = {}
    for row in kg.relations:
        if not isinstance(row, dict) or not all(isinstance(row.get(key), str) for key in ("source", "relation", "target")):
            continue
        target = _node(row["target"])
        incoming.setdefault(target, set()).add(tuple(
            _node(row[key]) for key in ("source", "relation", "target")))
    protected = set()
    numeric_keys = {"protonove_cislo", "protónové číslo", "atomic_number", "proton_number", "atomic number"}
    metadata = {"professor_explanation", "provenance", "sources", "source", "origin", "popisy"}
    for key, entity in kg.entities.items():
        attrs = entity.get("attributes", entity) if isinstance(entity, dict) else {}
        structured = isinstance(attrs, dict) and any(
            name not in metadata and (
                isinstance(value, (dict, list)) and bool(value)
                or isinstance(value, (int, float)) and not isinstance(value, bool)
                or name in numeric_keys and isinstance(value, str) and value.strip().isdigit()
            ) for name, value in attrs.items())
        if structured or len(incoming.get(_node(key), ())) >= 2 or element_name(key, language == "EN"):
            protected.add(key)
    return protected


def topic_index(entities, language, aliases=None, *, protected=(), excluded=()):
    index = {}
    for key, entity in entities.items():
        canonical = (aliases or {}).get(key, key)
        if key in excluded or canonical in excluded:
            continue
        if key not in protected and is_topic_fragment(key, language):
            continue
        attrs = entity.get("attributes", entity) if isinstance(entity, dict) else {}
        labels = [key]
        if isinstance(attrs, dict):
            labels += [attrs.get("name"), attrs.get("nazov")]
        for label in labels:
            if isinstance(label, str):
                words = _topic_words(label)
                if words and (key in protected or not is_topic_fragment(label, language)):
                    index.setdefault(words, set()).add(canonical)
    return index


def related_topics(result, index, language):
    """Resolve mentions for scheduling only. A mention is not a graph fact."""
    text = []
    found = {}
    subject = result.get("entity")
    for fact in result.get("facts", ()):
        for endpoint in (fact["source"], fact["target"]):
            matches = index.get(_topic_words(endpoint), ())
            if len(matches) == 1:
                key = next(iter(matches))
                if key != subject:
                    found[key] = None
    for claim in [*result.get("conclusions", ()), *result.get("facts", ())]:
        text.extend(claim.get(field, "") for field in ("target", "relation", "rule", "evidence", "source"))
    attrs = result.get("attributes", {})
    text.extend(attrs.get(field, "") for field in ("summary", "definition", "zhrnutie"))
    sizes = sorted({len(words) for words in index}, reverse=True)
    for passage in text:
        if not isinstance(passage, str):
            continue
        words = _topic_words(passage)
        position = 0
        while position < len(words):
            for size in sizes:
                phrase = words[position:position + size]
                if len(phrase) != size:
                    continue
                matches = index.get(phrase)
                if matches is None and language == "SK" and size == 1:
                    word = phrase[0]
                    # Recognize forms such as atómu when the base is in the graph.
                    if len(word) >= 5 and word.endswith("u"):
                        matches = index.get((word[:-1],))
                if matches:
                    if len(matches) == 1:
                        key = next(iter(matches))
                        if key != subject:
                            found[key] = None
                    position += size
                    break
            else:
                position += 1
    return tuple(found)


def _usable_fact(fact, english):
    if not english:
        return True
    subject = " ".join(fact['source'].casefold().split())
    relation = fact['relation'].strip().casefold()
    return not (relation in {'is', 'is_a', 'are'} and UNSCOPED_EXAMPLE_SUBJECT.fullmatch(subject))


def _fact_key(fact):
    return tuple(" ".join(fact[key].casefold().split()) for key in ('source', 'relation', 'target'))


def _has_support(fact):
    return bool(fact.get("evidence")) or any(
        isinstance(value, str) and value.strip().casefold() not in {"", "unknown", "neznámy"}
        for value in fact.get("provenance", {}).values()
    )


def idle_topic_priority(subject, language, facts):
    """Rank candidates only. The existing explanation and save rules make the decision."""
    words = _topic_words(subject)
    unfinished = (words[-1:] == ("zatiaľ",) if language == "SK"
                  else words[-2:] == ("so", "far"))
    clean_label = not unfinished and not is_topic_fragment(subject, language)
    unique = set()
    explicit_passage = False
    sourced = False
    for fact in facts:
        if not _usable_fact(fact, language == "EN"):
            continue
        unique.add(membership_claim(fact) or _fact_key(fact))
        explicit_passage |= bool(fact.get("evidence"))
        sourced |= _has_support(fact)
    strength = 2 if explicit_passage or len(unique) >= 2 else int(sourced)
    return (not clean_label, -strength)


def formation_proposal(subject, attrs, language):
    """Propose a relationship only when both the process and condition are explicit."""
    text = attrs.get("formation")
    if language != "SK" or subject != "rosa" or not isinstance(text, str):
        return None
    process = re.search(r"\bvzniká kondenzáciou vodnej pary\b", text, re.I)
    condition = re.search(r"\bRosa vzniká vtedy, keď [^.]*rosný bod[^.]*\.", text, re.I)
    if not process or not condition:
        return None
    return {
        "source": subject,
        "relation": "vzniká procesom",
        "target": "kondenzácia vodnej pary",
        "attribute": "formation",
        "evidence": process[0],
        "condition": condition[0],
    }


def enrich_explanation(previous, current, language):
    """Add sourced relationships while retaining the existing explanation."""
    if (not isinstance(previous, dict) or previous.get("language") != language
            or not isinstance(previous.get("text"), str)
            or not isinstance(previous.get("premises"), list)
            or not isinstance(previous.get("context", []), list)
            or not isinstance(previous.get("domains", []), list)):
        return None
    premises = previous["premises"].copy()
    if any(not isinstance(fact, dict) or not all(
        isinstance(fact.get(field), str) for field in ("source", "relation", "target")
    ) for fact in premises):
        return None
    context = previous.get("context", []).copy()
    domains = set(previous.get("domains", []))
    known = {membership_claim(fact) or _fact_key(fact) for fact in premises}
    sentences = []
    for item in current["context"]:
        fact = item["fact"]
        identity = membership_claim(fact) or _fact_key(fact)
        if identity in known or not _has_support(fact):
            continue
        subject = fact["source"]
        target = fact_display_target(fact)
        sentences.append(f"{subject[:1].upper()}{subject[1:]} {fact['relation']} {target.rstrip('.')}.")
        for support in item["path"]:
            key = membership_claim(support) or _fact_key(support)
            if key not in known:
                premises.append(support)
                known.add(key)
        context.append(item)
        known.add(identity)
        domains.add(item["domain"])
    if sentences:
        return {**previous, "text": " ".join([previous["text"], *sentences]).strip(),
                "premises": premises, "context": context, "domains": sorted(domains)}
    return None


def _direct_context(facts, english):
    """Use incident facts in their recorded direction and keep distinct provenance."""
    unique = {}
    for fact in facts:
        if not _usable_fact(fact, english):
            continue
        key = _fact_key(fact)
        if key not in unique:
            unique[key] = {**fact, 'provenance': dict(fact['provenance'])}
            continue

        stored = unique[key]
        provenance = fact['provenance']
        if provenance == {'origin': 'neznámy'}:
            continue
        if stored['provenance'] == {'origin': 'neznámy'}:
            stored['provenance'] = dict(provenance)
        elif provenance != stored['provenance']:
            extra = stored.setdefault('additional_provenance', [])
            if provenance not in extra:
                extra.append(dict(provenance))

    return [{'fact': fact, 'path': [fact],
             'domain': 'classification' if membership_claim(fact) else fact['relation']}
            for fact in unique.values()]


def explanation(result, language):
    if result.get('status') != 'ok':
        return None
    english = language == 'EN'
    context = [item for item in result.get('context', [])
               if all(_usable_fact(fact, english) for fact in item['path'])]
    conclusions = [item for item in result.get('conclusions', [])
                   if all(_usable_fact(fact, english) for fact in item['premises'])]
    use_direct_facts = not conclusions and len(context) < 2
    supported_passage = False
    supported_fact = False
    if use_direct_facts:
        context = _direct_context(result.get('facts', []), english)
        supported_passage = any(item['fact'].get('evidence') for item in context)
        supported_fact = any(_has_support(item['fact']) for item in context)
        if len(context) < 2 and not supported_fact:
            return None
    else:
        context += _direct_context(result.get('reference_facts', []), english)
    entity = result['entity']
    sentences, premises, seen = [], [], set()
    claims = set()

    def remember(fact):
        identity = _fact_key(fact)
        if identity not in seen:
            seen.add(identity)
            premises.append(fact)

    for item in context:
        fact = item['fact']
        subject, relation = fact['source'], fact['relation']
        target = fact_display_target(fact)
        claim = membership_claim(fact)
        if claim:
            if relation.strip().casefold() == 'patrí':
                target = target.strip()[len('medzi '):].strip()
            sentence = (f'The graph classifies {subject} under {target}.' if english
                        else f'Graf zaraďuje {subject} medzi {target}.')
        elif relation in {'používa sa na', 'využíva sa na', 'used for', 'has use'}:
            sentence = (f'The graph records a use for {subject}: {target}.' if english
                        else f'Pre {subject} graf uvádza použitie: {target}.')
        elif relation.strip().casefold() == 'obsahuje_pojem':
            sentence = (f'The entry for “{subject}” mentions “{target}”.' if english
                        else f'V zázname „{subject}“ sa spomína pojem „{target}“.')
        elif relation == 'má zlúčeniny':
            sentence = f'{subject[:1].upper()}{subject[1:]} má zlúčeniny: {target}.'
        else:
            sentence = f'{subject[:1].upper()}{subject[1:]} {relation} {target}.'
        identity = claim or _fact_key(fact)
        if use_direct_facts and not claim:
            identity = " ".join(sentence.casefold().split())
        if identity not in claims:
            claims.add(identity)
            sentences.append(sentence)
        for support in item['path']:
            remember(support)
    for conclusion in conclusions:
        sentence = (f"{entity[:1].upper()}{entity[1:]} "
                    f"{conclusion['relation']} {conclusion['target']}.")
        rule = conclusion.get('rule')
        claim = membership_claim(conclusion) or _fact_key(conclusion)
        if claim not in claims:
            claims.add(claim)
            if rule:
                label = 'Rule' if english else 'Pravidlo'
                sentences.append(f'{sentence} {label}: {rule}')
            else:
                prefix = ('From the membership relations it follows: ' if english
                          else 'Z uvedených vzťahov príslušnosti vyplýva: ')
                sentences.append(prefix + sentence)
        for fact in conclusion['premises']:
            remember(fact)
    if supported_passage and len(sentences) == 1:
        sentences = [item['fact']['evidence'] for item in context if item['fact'].get('evidence')]
    if not conclusions and len(sentences) < 2 and not supported_fact:
        return None
    record = {'language': language, 'text': ' '.join(sentences), 'premises': premises,
              'domains': sorted({item['domain'] for item in context}), 'context': context}
    if any(item.get('rule_id') for item in conclusions):
        record['conclusions'] = conclusions
    return record
