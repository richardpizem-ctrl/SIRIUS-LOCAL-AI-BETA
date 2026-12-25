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


# A small, typed grammar for explicit complete sentences. No relation is
# inferred from proximity, Wikipedia title similarity or repeated scans.
# The Auditor validates separately against the original graph and sentence.
_RELATION_SENTENCES = {
    "SK": (
        ("is_a", r"je (?:druh|typ)"),
        ("je", r"(?:je|sú)"),
        ("patrí medzi", r"patr(?:í|ia) medzi"),
        ("obsahuje", r"obsahuj(?:e|ú)"),
        ("používa", r"použív(?:a|ajú)"),
        ("vytvára", r"vytvár(?:a|ajú)"),
        ("potrebuje", r"potrebuj(?:e|ú)"),
        ("žije v", r"ži(?:je|jú) v"),
        ("vyrába sa z", r"sa vyráb(?:a|ajú) z"),
        ("používa sa na", r"sa použív(?:a|ajú) na"),
        ("používa sa na", r"sa využív(?:a|ajú) na"),
        ("používa sa na", r"slúži(?:a)? na"),
        ("vzniká procesom", r"vznik(?:á|ajú) procesom"),
        ("vzniká procesom", r"vznik(?:á|ajú)"),
    ),
    "EN": (
        ("is_a", r"(?:is|are) (?:a|an) (?:type|kind|species) of"),
        ("is_a", r"(?:is|are) (?:a|an)"),
        ("contains", r"contains?"),
        ("uses", r"uses?"),
        ("produces", r"produces?"),
        ("requires", r"requires?"),
        ("lives in", r"lives? in"),
        ("made from", r"(?:is|are) made from"),
        ("made of", r"(?:is|are) made of"),
        ("used for", r"(?:is|are) used for"),
        ("forms through", r"(?:forms?|(?:is|are) formed) (?:by|through)"),
        ("is", r"(?:is|are)"),
    ),
}
_RELATION_FIELDS = ("formation", "zhrnutie", "definition", "definition_brief", "summary")
_ACTIVE_PROPOSAL_LIMIT = 12


def _proposal_text(attrs, field):
    value = attrs.get(field)
    if isinstance(value, dict):
        text = value.get("text")
        source = value
    else:
        text = value
        source = attrs.get(field + "_provenance")
    if not isinstance(text, str) or not text.strip() or len(text) > 4000:
        return None, {}
    provenance = {k: source[k] for k in ("origin", "article_title", "source_url")
                  if isinstance(source, dict) and isinstance(source.get(k), str) and 0 < len(source[k]) <= 500 and source[k].strip()}
    return text, provenance


def _formation_name(text, language):
    # Productive Slovak -cia action nouns, not arbitrary stemming. The
    # Auditor must still bind the resulting name to exactly one real node.
    if language == "SK":
        word, sep, rest = text.partition(" ")
        if word.endswith("ciou"):
            word = word[:-4] + "cia"
        elif word.endswith("cie"):
            word = word[:-3] + "cia"
        return word + sep + rest
    return text


def _material_target(literal, language):
    """Bounded display hint; the Auditor validates the original literal."""
    from inspektor_general.grammar_forms import material_hint
    return material_hint(literal,language)


def _material_members(body, name, language):
    """Separate ingredients/materials from a process aid in one explicit
    manufacture clause; preserve the full original sentence for audit.
    """
    if language == "SK":
        match = re.fullmatch(name+r" (?:je (?:[^.!?;]{1,100}? )?)?"
            r"(?:sa vyráb(?:a|ajú)|vyrában[ýáéí]|vyroben[ýáéí]) z (.+)",body)
        aid_sep=r"\s+(?:pomocou|s použitím)\s+"
        conjunction=r",\s*|\s+a\s+"
        relation,aid_relation="vyrába sa z","vyrába sa pomocou"
    else:
        match = re.fullmatch(name+r" (?:is|are) (?:[^.!?;]{1,100}? )?"
            r"(?:made|produced|brewed) (from|of) (.+)",body)
        aid_sep=r"\s+(?:using|with the aid of)\s+"
        conjunction=r",\s*(?:and\s+)?|\s+and\s+"
        relation,aid_relation="made from","produced using"
        if match and match[1]=="of":relation="made of"
    if not match:
        return ()
    # The entire manufacturing sentence must be affirmative and unqualified.
    if re.search(r"\b(?:not|never|may|might|usually|sometimes|only|or|nie|nikdy|môže|môžu|niekedy|najčastejšie|obvykle|bežne|iba|alebo)\b",body):
        return ()
    components=re.split(aid_sep,match.groups()[-1],maxsplit=1)
    members=[(relation,s.strip()) for s in re.split(conjunction,components[0])]
    if len(components)==2:
        members.extend((aid_relation,s.strip()) for s in re.split(conjunction,components[1]))
    # A single direct material assertion already has a normal grammar route.
    # This route also handles one member in a descriptive participial clause.
    if len(members)>8 or any(not re.fullmatch(r"[^\W\d_]+(?:[ -][^\W\d_]+){0,6}",s,re.UNICODE)
                            for _,s in members):
        return ()
    return tuple(members)



# Bounded class + explicit-use definitions. Keep both original endpoints,
# including qualifiers; never shorten a multiword class or purpose.
_DEFINITION_TERM = r"[^\W\d_]+(?:[ -][^\W\d_]+){0,7}"
_DEFINITION_CLASS_TERM = r"[^\W\d_]+(?:[ -][^\W\d_]+){0,3}"
_DEFINITION_UNSAFE = {
    "SK": set("a i aj alebo nie nikdy nijaký žiadny žiadna každý každá iný iná iné nemôže môže môžu mohol mohli zvyčajne obvykle bežne najčastejšie niekedy iba len výlučne ak keď pokiaľ pretože hoci ale pričom ktorý ktorá ktoré ktorí ktorého ktorých sa je sú má majú nemusí musia môžeš určené používané používaný používaná slúžiace slúžiaca slúžiaci podľa predtým býva".split()),
    "EN": set("and or not never no none neither either all every each any another other cannot may might can could usually sometimes typically normally only solely if when unless because although but while that which who is are was were has have must should used intended designed formerly perhaps possibly based".split()),
}
_DEFINITION_CLASS_EXTRA = {
    "SK": set("na v vo z zo od do pre pri po k ku s so bez podľa môj moja moje tvoj tvoja tvoje jeho jej ich názov pomenovanie označenie symbol skratka".split()),
    "EN": set("of for in on at from to with by without as a an the my your our their his her name term label symbol abbreviation".split()),
}


def _definition_members(body, name, language):
    """Return two candidates only for one explicit, positive class/use clause."""
    if language == "SK":
        # Nominative participle or an explicit agreeing relative pronoun.
        # Genitive modifiers can describe another noun, not the subject.
        connector = (r"(?: (?:slúžiac[iae]|používan[ýáéí])"
                     r"|, (?:ktorý|ktorá|ktoré|ktorí) (?:slúž(?:i|ia)|sa použív(?:a|ajú))) na ")
        pattern = name + r" (?:je|sú) (" + _DEFINITION_CLASS_TERM + r")" + connector + r"(" + _DEFINITION_TERM + r")"
        use = "používa sa na"
    else:
        connector = r"(?: used for|,? (?:that|which) (?:is|are) used for) "
        pattern = name + r" (?:is (?:a|an)|are) (?:(?:type|kind|species) of )?(" + _DEFINITION_CLASS_TERM + r")" + connector + r"(" + _DEFINITION_TERM + r")"
        use = "used for"
    match = re.fullmatch(pattern, body)
    if not match:
        return ()
    kind, purpose = match.groups()
    bad = _DEFINITION_UNSAFE[language]
    if (set(kind.split()) & (bad | _DEFINITION_CLASS_EXTRA[language])
            or set(purpose.split()) & bad
            or kind in {"druh", "typ", "type", "kind", "species"}):
        return ()
    return (("is_a", kind), (use, purpose))

def relationship_proposals(subject, attrs, language):
    """Propose typed links from complete explicit sentences, read-only.

    Unbound, conditional or unsourced proposals remain diagnostics, never
    graph assertions. Scope/identity and provenance are checked by Auditor.
    """
    from inspektor_general.topic_resolution import exact, spelling_equivalent
    if language not in _RELATION_SENTENCES or not isinstance(attrs, dict):
        return ()
    names = {subject}
    for label in (attrs.get("nazov"), attrs.get("name")):
        if isinstance(label, str) and spelling_equivalent(subject, label):
            names.add(label)
    name = "(?:" + "|".join(re.escape(exact(x)) for x in sorted(names)) + ")"
    if language=="EN":
        name = r"(?:(?:a|an|the) )?" + name
    seen = set()
    result = []
    for field in _RELATION_FIELDS:
        text, provenance = _proposal_text(attrs, field)
        if not text:
            continue
        sentences = re.split(r"(?<=[.!?])\s+|(?<=[.!?][\u201c\u201d\x22])\s+", text.strip())
        condition = next((s.strip() for s in sentences if re.match(
            name + (r" vznik(?:á|ajú) vtedy, keď\b" if language == "SK"
                    else r" (?:forms?|(?:is|are) formed) when\b"), exact(s))), "")
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence.endswith(".") or len(sentence) > 300:
                continue
            body = exact(sentence[:-1])
            definition_members = _definition_members(body, name, language)
            if definition_members:
                for relation, literal in definition_members:
                    ident=(relation,literal,literal,field,sentence,"")
                    if ident not in seen:
                        seen.add(ident)
                        result.append({"language":language,"source":subject,"relation":relation,
                                       "target":literal,"literal_target":literal,"attribute":field,
                                       "evidence":sentence,"condition":"","provenance":provenance})
                continue
            # A relative clause can follow a complete main assertion:
            # "X contains Y, which ...". Keep the original sentence.
            main = re.split(r",\s+(?:ktor(?:ý|á|é|í|ej|ého|ých)|which|who|that)\s+", body, maxsplit=1)[0]
            members = _material_members(main,name,language)
            if members:
                for relation,literal in members:
                    if language=="EN":
                        literal=re.sub(r"^(?:a|an|the)\s+","",literal)
                    target=_material_target(literal,language)
                    ident=(relation,target,literal,field,sentence,"")
                    if ident not in seen:
                        seen.add(ident)
                        result.append({"language":language,"source":subject,"relation":relation,
                                       "target":target,"literal_target":literal,"attribute":field,
                                       "evidence":sentence,"condition":"","provenance":provenance})
                continue
            for relation, verb in _RELATION_SENTENCES[language]:
                subject_pattern = name
                if relation in {"je","is"}:
                    # An alternate name in an article title is a review
                    # candidate, not an accepted alias or taxonomic fact.
                    subject_pattern += r"(?: (?:alebo|or) [^,.;]{1,40})?"
                matched = re.fullmatch(subject_pattern + r"\s+(?:" + verb + r")\s+(.+)", main)
                if not matched:
                    continue
                literal = matched[1]
                embedded = ""
                if relation in {"vzniká procesom", "forms through"}:
                    parts = re.split(r",?\s+(?:keď|when|if|ak)\s+", literal, maxsplit=1)
                    if len(parts) == 2:
                        literal, embedded = parts
                    if language == "SK" and verb == r"vznik(?:á|ajú)" and not literal.split()[0].endswith("ciou"):
                        continue
                if language == "EN":
                    literal = re.sub(r"^(?:a|an|the)\s+", "", literal)
                # No clauses, lists, quotations, qualified fragments, etc.
                if (not re.fullmatch(r"[^\W\d_]+(?:[ -][^\W\d_]+){0,7}", literal, re.UNICODE)
                        or any(w in literal.split() for w in {"a", "alebo", "and", "or", "not", "never",
                            "nie", "nikdy", "môže", "may", "might", "usually", "sometimes", "iba", "only"})):
                    continue
                target = _formation_name(literal, language) if relation in {"vzniká procesom","forms through"} else literal
                ident = (relation, target, literal, field, sentence, embedded or condition)
                if ident in seen:
                    break
                seen.add(ident)
                result.append({"language": language, "source": subject, "relation": relation,
                               "target": target, "literal_target": literal, "attribute": field,
                               "evidence": sentence, "condition": embedded or (condition if relation in
                               {"vzniká procesom", "forms through"} else ""),
                               "provenance": provenance})
                break
        if field == "formation" and not any(p["attribute"] == field and p["relation"] in
                {"vzniká procesom","forms through"} for p in result):
            for sentence in sentences:
                body = exact(sentence.strip())
                if not re.match(name + r" ", body):
                    continue
                match = (re.search(r"\bktor(?:á|ý|é) vzniká ([^\W\d_]+ciou(?: [^\W\d_]+){0,4})(?= z |[,.\"“”]|$)",body)
                         if language=="SK" else re.search(r"\bwhich (?:forms|is formed) (?:by|through) ([^\W\d_]+(?: [^\W\d_]+){0,4})(?=[,.]|$)",body))
                if not match:
                    continue
                literal=match[1]
                target=_formation_name(literal,language)
                result.append({"language": language,"source": subject,
                               "relation":"vzniká procesom" if language=="SK" else "forms through",
                               "target":target,"literal_target":literal,"attribute":field,
                               "evidence":sentence.strip(),"condition":condition,
                               "provenance":provenance})
                break
    # Keep alternate evidence for the same assertion, and every bounded
    # source sentence. A per-batch budget is applied during auditing rather
    # than dropping later candidates at extraction time.
    groups = {}
    for proposal in result:
        groups.setdefault((proposal["relation"], proposal["target"]), []).append(proposal)
    def documented(p):
        return all(p["provenance"].get(k) for k in ("origin", "article_title", "source_url"))
    return tuple(candidate for group in groups.values()
                 for candidate in sorted(group, key=documented, reverse=True))


def formation_proposal(subject, attrs, language):
    """Compatibility diagnostic, now using the general bilingual grammar."""
    return next((p for p in relationship_proposals(subject, attrs, language)
                 if p["relation"] in {"vzniká procesom", "forms through"}), None)


_QUEUE_SCHEMA = "sirius.professor-relationship-proposals.v1"


def _read_relationship_queue(path):
    from sirius_knowledge_exchange import strict_json
    try:
        with path.open("rb") as stream:
            raw = stream.read(512 * 1024 + 1)
    except FileNotFoundError:
        return {"schema": _QUEUE_SCHEMA, "items": []}
    if len(raw) > 512 * 1024:
        raise ValueError("relationship_queue_too_large")
    data = strict_json(raw)
    if (not isinstance(data, dict) or set(data) != {"schema", "items"}
            or data["schema"] != _QUEUE_SCHEMA or not isinstance(data["items"], list)
            or len(data["items"]) > 256):
        raise ValueError("invalid_relationship_queue")
    for item in data["items"]:
        if (not isinstance(item, dict) or set(item) != {"language","source","relation","target","evidence","reason","provenance"}
                or item["language"] not in ("SK","EN")
                or not all(isinstance(item[k],str) and len(item[k])<=500 for k in
                           ("source","relation","target","evidence","reason"))
                or not isinstance(item["provenance"],dict)
                or any(k not in {"origin","article_title","source_url"} or not isinstance(v,str) or len(v)>500
                       for k,v in item["provenance"].items())):
            raise ValueError("invalid_relationship_queue_item")
    return data


def _save_relationship_queue(language, processed, pending):
    """Separate local review list, not the knowledge graph or a truth flag."""
    from pathlib import Path
    from tempfile import NamedTemporaryFile
    import json
    import os
    from sirius_paths import DATA_ROOT
    path = DATA_ROOT / "professor_relationship_proposals.json"
    old = _read_relationship_queue(path)
    retained = [item for item in old["items"]
                if item["language"] != language or item["source"] not in processed]
    current = [item for item in retained if item["language"] == language] + pending
    other = [item for item in retained if item["language"] != language]
    # Keep useful sourced missing-target proposals ahead of old unsourced
    # diagnostic fragments when the bounded review list fills up.
    def priority(item):
        return (bool(item["provenance"].get("source_url")),
                item["reason"] in {"unbound_target", "reference_target_ready"},
                item["reason"] != "copula_needs_review")
    current = sorted(current,key=priority)
    new = {"schema": _QUEUE_SCHEMA, "items": other[-128:] + current[-128:]}
    if new == old or (not new["items"] and not path.exists()):
        return
    data = json.dumps(new, ensure_ascii=False, indent=2).encode("utf-8")
    if len(data) > 512 * 1024:
        raise ValueError("relationship_queue_too_large")
    path.parent.mkdir(parents=True,exist_ok=True)
    temp = None
    try:
        with NamedTemporaryFile(dir=path.parent,suffix=".json",delete=False) as f:
            temp=Path(f.name)
            f.write(data)
        os.replace(temp,path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def relationship_queue_summary(language):
    from sirius_paths import DATA_ROOT
    en = language=="EN"
    try:
        data = _read_relationship_queue(DATA_ROOT / "professor_relationship_proposals.json")
    except (OSError,ValueError,TypeError):
        return ("The local review list is unavailable. Nothing was changed." if en else
                "Lokálny zoznam návrhov nie je dostupný. Nič som nezmenil.")
    items=[x for x in data["items"] if x["language"]==language]
    if not items:
        return ("No pending Professor relationship proposals." if en else
                "Professor zatiaľ nemá čakajúce návrhy vzťahov.")
    reason_labels = {
        "unbound_target":("chýba alebo nie je jednoznačný cieľ", "target missing or ambiguous"),
        "reference_target_ready":("nájdený doložený cieľ v lokálnych referenciách, čaká na kontrolu", "documented local reference target found; awaiting review"),
        "missing_source":("chýba doložený zdroj", "no documented source"),
        "missing_or_changed_source":("zdroj nie je doložený alebo sa zmenil","source missing or changed"),
        "conditional_needs_review":("podmienka vyžaduje kontrolu","condition needs review"),
        "copula_needs_review":("typ vzťahu nie je jednoznačný","relation type is ambiguous"),
        "conflicting_record":("rozpor s uloženým záznamom","conflicting record"),
        "denied_by_anti_graph":("zamietnuté v Anti-Grafe","denied by Anti-Graph"),
        "membership_cycle":("vznikla by cyklická príslušnosť","would create a membership cycle"),
    }
    out=[(f"Pending proposals ({len(items)}; not stored graph facts):" if en else
          f"Čakajúce návrhy ({len(items)}; nie sú uloženými faktmi grafu):")]
    for item in reversed(items[-8:]):
        why=reason_labels.get(item["reason"],("vyžaduje kontrolu","requires review"))[int(en)]
        out.append(f"{item['source']} → {item['relation']} → {item['target']} [{why}]")
        out.append(("Excerpt: " if en else "Podklad: ") +item["evidence"])
        url = item["provenance"].get("source_url","")
        if url.startswith(f"https://{language.lower()}.wikipedia.org/wiki/"):
            out.append(("Recorded source (needs review): " if en else "Zaznamenaný zdroj (na kontrolu): ")+url)
    return "\n".join(out)


def _pending_preference(item):
    reason = item["reason"]
    strong = reason in {"contradictory_or_modal_source", "conditional_needs_review",
                        "denied_by_anti_graph", "quarantined_assertion",
                        "conflicting_record", "membership_cycle"}
    documented = all(item["provenance"].get(k) for k in ("origin", "article_title", "source_url"))
    return (strong, documented, reason in {"unbound_target", "reference_target_ready"},
            reason != "copula_needs_review")


def relationship_batch(owner, kg, language, graph_path, foreground_pending):
    """Bounded offline proposal pass, separate from the explanation scan.

    Prioritize new/changed article text; revisit unchanged unbound proposals
    when possible endpoint identities change. An audited edge and its original
    excerpt are written atomically, never a speculative new entity.
    """
    from collections import Counter
    from contextlib import nullcontext
    from copy import deepcopy
    from hashlib import sha256
    import json
    import os
    from pathlib import Path
    from tempfile import NamedTemporaryFile
    from inspektor_general.auditor import audit_professor_relationship
    from inspektor_general.professor_reference import discover, reference_catalog
    from inspektor_general.unified_audit import approve_reference
    from runtime5.TECHNIC import ALIASES, _attributes, _edges, _node
    from runtime5.diagnostics import professor_decision
    from runtime5.kg_export_import_5 import KGExportImport5

    if foreground_pending():
        return
    scan = getattr(owner, "_professor_relation_scan", {})
    old = scan.get(language, {})
    # Per-subject continuation is transient; old committed relations survive
    # restart and are re-audited before the finite cursor advances again.
    progress_by_language = getattr(owner, "_professor_relation_progress", {})
    old_progress = progress_by_language.get(language, {})
    # Hash stored identity information, not definitions; no network or new
    # source material. New confirmed names may unlock older proposals.
    identity = [(k, _attributes(v).get("nazov"), _attributes(v).get("name"),
                 _attributes(v).get("type")) for k,v in sorted(kg.entities.items())]
    alias_edges = [e for e in _edges(kg) if _node(e["relation"]) in ALIASES]
    identity += [(e, _attributes(kg.entities.get(e["target"])).get("zhrnutie"),
                  _attributes(kg.entities.get(e["target"])).get("zhrnutie_provenance"))
                 for e in alias_edges]
    digest = lambda value: sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                               default=str).encode("utf-8")).hexdigest()
    epoch = digest(identity)
    fresh, revisit = [], []
    for subject, entity in reversed(tuple(kg.entities.items())):
        attrs = _attributes(entity)
        if not any(field in attrs for field in _RELATION_FIELDS):
            continue
        if attrs.get("type") == "alias" or is_topic_fragment(subject,language):
            continue
        snapshot = {field: attrs.get(field) for field in _RELATION_FIELDS}
        snapshot.update({field+"_provenance": attrs.get(field+"_provenance") for field in _RELATION_FIELDS})
        fingerprint = digest(snapshot)
        state = (fingerprint, epoch)
        previous = old.get(subject)
        if previous == state:
            continue
        row = (subject, state)
        (fresh if previous is None or previous[0] != fingerprint else revisit).append(row)
    from sirius_paths import DATA_ROOT
    pending_ready = set()
    candidate_cache = {}
    catalog = None
    def candidates_for(subject):
        if subject not in candidate_cache:
            candidate_cache[subject] = relationship_proposals(subject,_attributes(kg.entities[subject]),language)
        return candidate_cache[subject]
    try:
        queue = _read_relationship_queue(DATA_ROOT / "professor_relationship_proposals.json")
        from inspektor_general.grammar_forms import known_matches, literal_matches
        current_names = set(kg.entities)
        waiting_subjects = {subject for subject,_ in fresh+revisit}
        graph_edges = _edges(kg)
        for item in queue["items"]:
            subject=item["source"]
            if (item["language"] != language or item["reason"] not in {"unbound_target", "reference_target_ready"}
                    or subject not in waiting_subjects):
                continue
            if item["target"] in current_names:
                pending_ready.add(subject)
                continue
            # Reconstruct the proposal from current stored evidence, not the
            # queue's possibly truncated display hint. Match a new inflected
            # candidate directly so it needn't wait for an entire KG scan.
            for p in candidates_for(subject):
                if (p["relation"] != item["relation"] or p["evidence"] != item["evidence"] or
                        item["target"] not in (p["target"],p["literal_target"])):
                    continue
                literal=p["literal_target"]
                possible=known_matches(literal,kg.entities,graph_edges,language,p["relation"])
                aliases=[e for e in alias_edges if literal_matches(literal,e["source"],language,p["relation"])]
                if possible or aliases:
                    pending_ready.add(subject)
                    break
    except (OSError, ValueError, TypeError):
        pass
    ordered = fresh + revisit
    work = ([(subject,state) for subject,state in ordered if subject in pending_ready] +
            [(subject,state) for subject,state in ordered if subject not in pending_ready])[:16]
    if not work:
        return

    counts = Counter()
    updated = old.copy()
    progressed = old_progress.copy()
    saved = []
    pending = []
    backup = None
    temp_path = None
    # Do not mutate test doubles or invalid graphs. Production KG uses its
    # single writer lock; rollback preserves relation_index object sharing.
    with getattr(kg,"write_lock",nullcontext()):
        try:
            for subject, state in work:
                if foreground_pending():
                    if backup is not None:
                        kg.entities, kg.relations, kg.relation_index = backup
                    return
                proposals = candidates_for(subject)
                continuation = old_progress.get(subject)
                if continuation is not None and continuation[0] == state:
                    cursor, previous_pending, previous_resolved = continuation[1:]
                    review = previous_pending.copy()
                    resolved = previous_resolved.copy()
                else:
                    cursor, review, resolved = 0, {}, set()
                attempts = 0
                while cursor < len(proposals) and attempts < _ACTIVE_PROPOSAL_LIMIT:
                    if foreground_pending():
                        if backup is not None:
                            kg.entities, kg.relations, kg.relation_index = backup
                        return
                    proposal = proposals[cursor]
                    cursor += 1
                    ident = (proposal["relation"], proposal["target"])
                    if ident in resolved:
                        continue
                    attempts += 1
                    counts["proposed"] += 1
                    if proposal["relation"] in {"vzniká procesom","forms through"}:
                        professor_decision(language,subject,"formation_relation_proposed",proposal=proposal)
                    else:
                        professor_decision(language,subject,"relationship_proposed",proposal=proposal)
                    reason, edge = audit_professor_relationship(kg,language,proposal)
                    ready_target = None
                    reference_identity = None
                    if reason == "unbound_target":
                        if catalog is None:
                            catalog = reference_catalog(language)
                        candidate = discover(kg,language,proposal,catalog=catalog)
                        if candidate:
                            ready_target = candidate[0]
                            reason = "reference_target_ready"
                            if approve_reference(kg,language,proposal,candidate):
                                _, anchor, edge = candidate
                                reference_identity = {
                                    "layer": anchor.layer, "subject": anchor.subject,
                                    "predicate": anchor.predicate, "value": anchor.value,
                                    "provenance": dict(anchor.sources),
                                }
                                reason = "audited"
                    counts[reason] += 1
                    if not edge:
                        if reason == "already_stored":
                            resolved.add(ident)
                            review.pop(ident, None)
                        else:
                            item = {**{k: proposal[k] for k in
                                ("language","source","relation","target","evidence","provenance")},
                                **({"target":ready_target or proposal["literal_target"]} if reason in {"unbound_target", "reference_target_ready"} else {}),
                                "reason":reason}
                            if ident not in review or _pending_preference(item) > _pending_preference(review[ident]):
                                review[ident] = item
                            professor_decision(language,subject,"relationship_withheld",
                                               reason_code=reason,relation=proposal["relation"],
                                               target=proposal["target"])
                        continue
                    if not all(hasattr(kg,k) for k in ("add_relation","find_relation","relation_index","write_lock")):
                        raise ValueError("relationship writes require the production knowledge graph")
                    if foreground_pending():
                        if backup is not None:
                            kg.entities, kg.relations, kg.relation_index = backup
                        return
                    if backup is None:
                        backup = deepcopy((kg.entities,kg.relations,kg.relation_index))
                    if reference_identity is not None:
                        # Both new identity and audited edge are in the same
                        # rollback/export transaction, never a partial save.
                        if edge["target"] in kg.entities:
                            raise ValueError("reference target changed before save")
                        kg.add_entity(edge["target"], {"nazov":edge["target"],
                            "reference_identity":reference_identity}, silent=True)
                        if kg.get_attributes(edge["target"]).get("reference_identity") != reference_identity:
                            raise ValueError("reference identity could not be saved")
                    if not kg.add_relation(edge["source"],edge["relation"],edge["target"],
                                           silent=True,record=edge):
                        raise ValueError("knowledge graph declined audited relationship")
                    stored = kg.find_relation(edge["source"],edge["relation"],edge["target"])
                    if stored is None:
                        raise ValueError("audited relationship was not added")
                    stored.update(edge)
                    saved.append(edge)
                    resolved.add(ident)
                    review.pop(ident, None)
                # Retain earlier review candidates while the next slice is
                # pending. Queue storage is already capped at 128 per language.
                review = dict(sorted(review.items(), key=lambda row: _pending_preference(row[1]))[-128:])
                pending.extend(review.values())
                if cursor == len(proposals):
                    updated[subject] = state
                    progressed.pop(subject, None)
                else:
                    progressed[subject] = (state, cursor, review, resolved)
                    updated.pop(subject, None)
            if backup is not None:
                if foreground_pending():
                    kg.entities, kg.relations, kg.relation_index = backup
                    return
                graph_path = Path(graph_path)
                if not graph_path.is_file():
                    raise FileNotFoundError(graph_path)
                with NamedTemporaryFile(dir=graph_path.parent,suffix=".json",delete=False) as tmp:
                    temp_path = Path(tmp.name)
                result = KGExportImport5(kg).export_to_file(str(temp_path.resolve()))
                if result.get("status") != "ok":
                    raise RuntimeError(result.get("error","Graph export failed"))
                if foreground_pending():
                    kg.entities, kg.relations, kg.relation_index = backup
                    return
                os.replace(temp_path,graph_path)
        except Exception:
            if backup is not None:
                kg.entities, kg.relations, kg.relation_index = backup
            raise
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
    for edge in saved:
        professor_decision(language,edge["source"],"relationship_saved",
                           relation=edge["relation"],target=edge["target"],
                           source_url=edge["source_url"])
    if foreground_pending():
        return
    if hasattr(kg,"write_lock"):
        try:
            _save_relationship_queue(language,{subject for subject,_ in work},pending)
        except (OSError,ValueError,TypeError) as error:
            print(f"[PROFESSOR RELATIONS] Local review queue unavailable: {type(error).__name__}")
            # Do not mark the source as scanned; retry on a subsequent idle pass.
            return
    scan[language] = updated
    owner._professor_relation_scan = scan
    # Publish continuation only after the graph/queue transaction has
    # succeeded. Interruption and export failure leave it retryable.
    progress_by_language[language] = progressed
    owner._professor_relation_progress = progress_by_language
    print(f"[PROFESSOR RELATIONS] {language}: checked={len(work)}, proposed={counts['proposed']}, "
          f"audited={counts['audited']}, linked={len(saved)}, "
          f"withheld={counts['proposed']-counts['audited']-counts['already_stored']}")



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
