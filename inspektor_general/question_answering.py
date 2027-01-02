"""Read-only question routing; names and question intent are separate.

Only explicitly labelled causes/mechanisms are evidence. Definitions and
associations must never stand in for an explanation of a different question.
"""
import re
import unicodedata
from . import question_types as types
from runtime5.envoy_aspects import ASPECTS as ENVOY_ASPECTS, exact_source


def knowledge_view(graph, language, *, include_causes=False, include_counts=False):
    from .knowledge_index import aspect_view
    return aspect_view(graph, language, include_causes=include_causes, include_counts=include_counts)


def reference_topic_view(entities, graph, language, reference_topic, *, role="definition"):
    """Read-only identity candidates from sourced typed reference relations.

    The same view is used before routing and inside the audited handler.
    Exact local identities and unresolved local alias/qualifier conflicts
    take precedence. Reviewed taxon forms are request-scoped only.
    """
    if not reference_topic:
        return entities
    from .topic_resolution import surface,has_alias_edge,qualified_candidates,reference_classification_forms,spelling_equivalent
    from runtime5.TECHNIC import _edges,_attributes
    from .grammar_forms import graph_form_matches
    term=surface(reference_topic,language)
    edges=_edges(graph)
    if (not term or resolve_topic(term,entities,edges,language)
            or has_alias_edge(term,edges,language)
            or qualified_candidates(term,entities,language)):
        return entities
    local_forms=graph_form_matches(reference_topic,entities,edges,language,role)
    if local_forms and (role!="comparison" or len(local_forms)>1):
        return entities
    from .knowledge_index import build
    from .explanation_contract import taxonomy_relation
    from types import SimpleNamespace
    inventory=build(SimpleNamespace(entities={},relations=[]),language)
    name=inventory.resolve(term)
    reviewed=reference_classification_forms(reference_topic,language,role)
    generated_reference_form=False
    if name and spelling_equivalent(term,name):
        candidates=(name,)
    elif reviewed and not local_forms and set(inventory.names(term)).issubset(set(reviewed)):
        candidates=reviewed
    elif role=="comparison":
        # Reference-only operands (including geometry) need the same
        # whole-label form resolver as graph operands. Do not promote a
        # form collision to an alias or infer a new canonical identity.
        from .grammar_forms import resolve_entity_form
        labels={rec.subject:rec.subject for rec in inventory.records
                if inventory.resolve(rec.subject)==rec.subject}
        tier,hits=resolve_entity_form(reference_topic,language,labels,role=role)
        candidates=hits if hits and set(inventory.names(term)).issubset(hits) else ()
        generated_reference_form=tier=="form" or tier=="ambiguous"
    else:
        candidates=()
    # Do not silently interpret the known unqualified homonym Mercury as
    # chemistry; the same limitation already exists for comparison.
    if language=="EN" and term=="mercury":
        return entities
    result=dict(entities)
    for name in candidates:
        rows=inventory.for_topic(name)
        if not any(rec.subject==name and rec.kind=="relation" and taxonomy_relation(rec.predicate)
                   and rec.traceable and not rec.scope and not rec.negative
                   and dict(rec.sources).get("verification_status") not in {"user_asserted","unverified_input","unknown","unverified"}
                   for rec in rows):
            continue
        if has_alias_edge(name,edges,language):
            continue
        old=result.get(name,{})
        attrs=dict(_attributes(old))
        if attrs.get("type")=="alias" or attrs.get("status") in {"pending","proposed","quarantined","draft","rejected"}:
            continue
        if generated_reference_form and not spelling_equivalent(term,name):
            # The stored canonical form is sufficient; ordinary audited
            # entity-form routing independently checks the original operand.
            result.setdefault(name,{"attributes":{}})
        elif not spelling_equivalent(term,name):
            # Scope a reviewed form to this temporary request view only.
            existing=attrs.get("aliases",[])
            attrs["aliases"]=[*(existing if isinstance(existing,list) else []),reference_topic,term]
            result[name]={"attributes":attrs,"_reference_classification_binding":True}
        else:
            result.setdefault(name,{"attributes":{}})
    return result


def normalize(text):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                           if not unicodedata.combining(c)).split()).rstrip("?!. ")


# An explicit request to explain a named concept uses the existing definition
# contract. A bounded nominal object is required; do not strip an arbitrary
# sentence, pronoun, instruction, or an interrogative clause to a fake name.
def explanation_topic(norm, language):
    en = language == "EN"
    pattern = (r"(?:please[, ]+)?(?:(?:can|could|would) you (?:please )?)?explain(?: to me)? (?:the (?:concept of|term) )?(.+)" if en else
               r"(?:prosim(?: ta)?[, ]+)?(?:(?:mozes|vies|mohol by si)(?: mi)? vysvetlit|vysvetli(?: mi)?) (?:pojem |termin )?(.+)")
    match = re.fullmatch(pattern, norm)
    if not match:
        return None
    topic = match[1]
    forbidden = ({"and","or","but","then","because","what","how","why","when","where","who","is","are","do","does","you","your","yourself","it","that","this","me","more","simply","please"} if en else
                 {"a","alebo","ale","potom","pretoze","co","ako","preco","kedy","kde","kto","je","su","mi","ty","teba","sebe","svoje","tvoj","tvoje","tvojich","to","toto","viac","jednoduchsie","prosim"})
    words = topic.strip(_QUOTES).split()
    if (1 <= len(words) <= 6 and len(topic) <= 96
            and all(word.replace("-", "").isalpha() for word in words)
            and not forbidden.intersection(words)):
        return topic
    return None


def parse_question(text, language):
    """Return the supported aspect without discarding the question's predicate."""
    norm = normalize(text)
    en = language == "EN"
    norm = re.sub(r"^and " if en else r"^a ", "", norm)
    # Polar questions are not requests for a topic's definition. The
    # caller preserves the wording and filters evidence to both endpoints.
    raw_question = text.rstrip().endswith("?")
    if raw_question:
        use_case = re.fullmatch(r"(?:does|do) (.+?) use (.+)", norm) if en else re.fullmatch(
            r"(?:pouziva|pouzivaju) (.+)", norm)
        if use_case:
            return {"topic": use_case[1], "kind": "what", "aspect": "use_check",
                    "consumer": use_case[1] if en else None, "tool": use_case[2] if en else None}
    typed = types.parse(norm, language)
    if typed is not None:
        return typed
    if (topic := explanation_topic(norm, language)) is not None:
        return {"topic": topic, "kind": "what", "aspect": "definition", "explanation_request": True}
    classification = (r"what category does (.+?) belong to" if en else
                      r"do akej kategorie patri (.+)")
    match = re.fullmatch(classification, norm)
    if match:
        return {"topic": match[1], "kind": "what", "aspect": "classification"}
    principle = (r"what is (?:the )?operating principle of (.+)" if en else
                 r"(?:aky je princip fungovania|na akom principe funguje) (.+)")
    match = re.fullmatch(principle, norm)
    if match:
        return {"topic": match[1], "kind": "how", "aspect": "operation"}
    # Keep WHAT, products, existence, cause and mechanism as separate contracts.
    aspects = (
        (r'(?:what is|what are|who is|who are) (.+)', 'what', 'definition'),
        (r'what does (?:the term )?(.+?) mean', 'what', 'definition'),
        (r'(?:tell me about|general overview of|what do you know about|what can you tell me about) (.+)', 'what', 'overview'),
        (r'what (?:do|does) (.+?) (?:produce|release)', 'what', 'products'),
        (r'why (?:do|does|did) (.+?) exist', 'why', 'existence'),
    ) if en else (
        (r'(?:co je|co su|kto je|kto su|co znamena(?: pojem)?|co znamenaju(?: pojmy)?) (.+)', 'what', 'definition'),
        (r'(?:povedz mi o|vseobecny prehlad o|co (?:vies(?: povedat)? o|mi povies o)) (.+)', 'what', 'overview'),
        (r'co sa (?:zo|z) (.+?) (?:vytvara|uvolnuje)', 'what', 'products'),
        (r'co (?:vytvara|uvolnuje) (.+)', 'what', 'products'),
        (r'co (.+?) (?:vytvara|uvolnuje)', 'what', 'products'),
        (r'preco (?:existuje|existuju) (.+)', 'why', 'existence'),
        (r'preco (.+?) (?:existuje|existuju)', 'why', 'existence'),
    )
    contextual_aspects = (
        (r'(?:tell me about|what do you know about|what can you tell me about) (?:it|that|this)', 'what', 'overview'),
        (r'what (?:do|does) (?:it|they|this|that) (?:produce|release)', 'what', 'products'),
        (r'what (?:is formed|is produced|is released|forms) during (?:it|this|that)', 'what', 'products'),
        (r'why (?:do|does|did) (?:it|they|this|that) exist', 'why', 'existence'),
    ) if en else (
        (r'(?:povedz mi o|co vies(?: povedat)? o|co mi povies o) (?:tom|nom|nej)', 'what', 'overview'),
        (r'co (?:vytvara|uvolnuje)', 'what', 'products'),
        (r'co pri (?:nom|nej|nich|tom) (?:vznika|vznikaju|sa vytvara|sa uvolnuje)', 'what', 'products'),
        (r'co (?:vznika|vznikaju|sa vytvara|sa uvolnuje) pri (?:nom|nej|nich|tom)', 'what', 'products'),
        (r'co sa (?:z nej|z neho|z toho|z nich) (?:vytvara|uvolnuje)', 'what', 'products'),
        (r'preco (?:existuje|existuju)(?: (?:ona|on|ono|to|tie))?', 'why', 'existence'),
    )
    for pattern, kind, aspect in contextual_aspects:
        if re.fullmatch(pattern, norm):
            return {'topic': None, 'kind': kind, 'aspect': aspect}
    for pattern, kind, aspect in aspects:
        match = re.fullmatch(pattern, norm)
        if match:
            return {'topic': match[1], 'kind': kind, 'aspect': aspect}
    # Operation is neither formation nor a generic cause. Match only
    # supported predicates; leave other HOW routes (e.g. HOW TO) unchanged.
    if en:
        pronoun = r"(?:it|they|this|that|these|those)"
        contextual_operation = rf"(why|how) (?:do|does|did) {pronoun} (?:work|operate|function)"
        operation_patterns = (
            r"(why|how) (?:do|does|did) (.+?) (?:work|operate|function)",
        )
    else:
        verb = r"(?:funguje|funguju|fungoval|fungovala|fungovalo|fungovali)"
        pronoun = r"(?:to|ten|ta|ona|on|ono|ony|oni|tie)"
        contextual_operation = rf"(preco|ako) (?:{pronoun} {verb}|{verb}(?: {pronoun})?)"
        operation_patterns = (
            rf"(preco|ako) {verb} (.+)",
            rf"(preco|ako) (.+?) {verb}",
        )
    match = re.fullmatch(contextual_operation, norm)
    if match:
        return {"topic": None, "kind": "why" if match[1] in {"why", "preco"} else "how",
                "aspect": "operation"}
    for pattern in operation_patterns:
        match = re.fullmatch(pattern, norm)
        if match:
            return {"topic": match[2], "kind": "why" if match[1] in {"why", "preco"} else "how",
                    "aspect": "operation"}
    sk_formation = r"(?:vznika|vznikaju|vznikol|vznikla|vzniklo|vznikli)"
    patterns = (
        (r"why (?:do|does|did) (.+?) form", "why", "formation"),
        (r"how (?:do|does|did) (.+?) form", "how", "formation"),
        (r"what causes (?:the )?formation of (.+)", "why", "formation"),
    ) if en else (
        (rf"preco {sk_formation} (.+)", "why", "formation"),
        (rf"ako {sk_formation} (.+)", "how", "formation"),
        (r"co sposobuje vznik (.+)", "why", "formation"),
        (rf"preco (.+?) {sk_formation}", "why", "formation"),
        (rf"ako (.+?) {sk_formation}", "how", "formation"),
    )
    if en:
        reference = r"(?:do|does|did) (?:it|they|this|that|these|those) form"
        contextual = r"(why|how) " + reference
    else:
        pronoun = r"(?:to|ten|ta|ona|on|ono|ony|oni|tie)"
        contextual = rf"(preco|ako) (?:{pronoun} {sk_formation}|{sk_formation}(?: {pronoun})?)"
    match = re.fullmatch(contextual, norm)
    if match:
        return {"topic": None, "kind": "why" if match[1] in {"why", "preco"} else "how",
                "aspect": "formation"}
    generic_followup = (
        r"why(?: (?:do|does|did) (?:it|they|this|that) (?:happen|occur))?" if en else
        r"preco(?: sa (?:to|tak) (?:deje|stalo))?"
    )
    if re.fullmatch(generic_followup, norm):
        return {"topic": None, "kind": "why", "aspect": "general"}
    for pattern, kind, aspect in patterns:
        match = re.fullmatch(pattern, norm)
        if match:
            return {"topic": match[1], "kind": kind, "aspect": aspect}
    # Other WHY requests must not fall through to a definition lookup. Do not
    # guess the predicate: only an exact graph name supports generic causes.
    prefix = "why " if en else "preco "
    if norm.startswith(prefix):
        return {"topic": norm[len(prefix):], "kind": "why", "aspect": "general"}
    return None


_QUOTES = "\"'„“”‚‘’«»"


def _unwrap_question(text):
    """Strip only an outer quotation mark, without touching interior quotes."""
    clean = text.strip()
    leading = bool(clean and clean[0] in _QUOTES)
    if leading:
        clean = clean[1:].lstrip()
    match = re.search(r"([" + re.escape(_QUOTES) + r"])([?!.]*)$", clean)
    if match and (leading or not any(c in _QUOTES for c in clean[:match.start()])):
        clean = clean[:match.start()].rstrip() + match[2]
    return clean


def _one_edit(a, b):
    """Exactly one insertion, deletion, replacement or adjacent transposition."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    if len(a) < len(b):
        i = next((i for i, pair in enumerate(zip(a, b)) if pair[0] != pair[1]), len(a))
        return a[i:] == b[i + 1:]
    positions = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    return (len(positions) == 1 or (len(positions) == 2 and positions[1] == positions[0] + 1
            and a[positions[0]] == b[positions[1]] and a[positions[1]] == b[positions[0]]))


_VOCATIVE = re.compile(r'^sirius(?: local ai(?: beta)?)?\s*[:,]\s*', re.I)
_SELF_OBJECTS = {
    "SK": r"(?:sebe|tebe|sirius(?:e|u)?(?: local ai(?: beta)?)?|tvoj\w+ .+)",
    "EN": r"(?:you|yourself|sirius(?: local ai(?: beta)?)?|your .+)",
}


# Surface-level conversational grammar. Never normalize the subject itself:
# its spelling, case, punctuation and qualifiers belong to the identity check.
_POLITE_HEAD = {
    "SK": r"(?:(?:pros[ií]m(?:\s+[tť]a)?[, ]+)?(?:vie[sš]\s+mi\s+(?:poveda[tť]|vysvetli[tť])|m[oô][zž]e[sš]\s+mi\s+(?:poveda[tť]|vysvetli[tť])|(?:vysvetli|povedz)(?:\s+mi)?)(?:\s+pros[ií]m(?:\s+[tť]a)?)?[, ]+|pros[ií]m(?:\s+[tť]a)?[, ]+)",
    "EN": r"(?:please[, ]+)?(?:(?:can|could|would)\s+you\s+(?:please\s+)?(?:tell\s+me|explain)|explain(?:\s+to\s+me)?|tell\s+me)(?:\s+please)?[, ]+|please[, ]+",
}



def discourse_body(text, language):
    """Recognize only a comma-separated conversational acknowledgement."""
    prefix = (r"^(?:okay|ok|well|right)\s*,\s*(?:and\s+)?" if language == "EN" else
              r"^(?:dobre|ok|tak dobre|jasn[eé])\s*,\s*(?:a\s+)?")
    body = re.sub(prefix, "", text, count=1, flags=re.I)
    return body if body != text else None

def conversational_surface(text, language):
    """Recover a read-only question, not a command, statement or approval.

    A prefix is only removable when the remaining clause is a recognized
    question. No fuzzy matching of names, numbers, formulas or consent.
    """
    from .comparison_questions import natural_pair, modal_comparison
    clean = _unwrap_question(text)
    inner = _VOCATIVE.sub("", clean, count=1)
    if len(inner) > 220 or re.search(r"[;:\\/\r\n]", inner) or "?" in inner.rstrip("?"):
        return text
    # A discourse acknowledgement is not part of the subject. Only strip
    # it if a complete supported question remains, not a command or consent.
    candidate = discourse_body(inner, language)
    discourse_removed = candidate is not None and bool(
        parse_question(candidate, language) or natural_pair(candidate, language))
    if discourse_removed:
        inner = candidate
    # Modal comparison with two explicit operands is a read-only task.
    # Preserve the operands, including their original case and diacritics.
    if pair := modal_comparison(inner, language):
        return ("Compare " + " and ".join(pair) if language == "EN"
                else "Porovnaj " + " a ".join(pair)) + "?"
    body = re.sub(_POLITE_HEAD[language], "", inner, count=1, flags=re.I)
    wrapped = body != inner
    if wrapped and language == "EN" and re.match(r"about\s+\S", body, re.I):
        body = "Tell me " + body
    elif wrapped and language == "SK" and re.match(r"o\s+\S", body, re.I):
        body = "Povedz mi " + body
    if wrapped:
        body = re.sub(r"[, ]+pros[ií]m(?:\s+[tť]a)?(?=[?!. ]*$)" if language == "SK"
                      else r"[, ]+please(?=[?!. ]*$)", "", body, flags=re.I)
        # English embedded copula: "what gravity is" -> "what is gravity".
        # Do not invert an already direct question or discard any modifier.
        if language == "EN":
            match = re.fullmatch(r"(what|who)\s+(.+?)\s+(is|are)[?!. ]*", body, re.I)
            if match and not re.match(r"(?:is|are)\b", match[2], re.I):
                body = f"{match[1]} {match[3]} {match[2]}?"
            else:
                # The same typed predicates also have embedded word order.
                # Preserve subject and every qualifier; do not infer new facts.
                indirect = re.fullmatch(r"what\s+(.+?)\s+(is|are)\s+(used for|made of|made from|classified as)[?!. ]*", body, re.I)
                if indirect and not re.match(r"(?:is|are)\b", indirect[1], re.I):
                    body = f"What {indirect[2]} {indirect[1]} {indirect[3]}?"
                else:
                    indirect = re.fullmatch(r"(how|why)\s+(.+?)\s+(works?|operates?|functions?|forms?)[?!. ]*", body, re.I)
                    if indirect and not re.match(r"(?:do|does|did|is|are)\b", indirect[2], re.I):
                        verb = indirect[3].lower()
                        singular = verb.endswith("s")
                        body = f"{indirect[1]} {'does' if singular else 'do'} {indirect[2]} {verb[:-1] if singular else verb}?"
                    else:
                        indirect = re.fullmatch(r"(where|what)\s+(.+?)\s+(lives?|eats?|needs?|requires?|consists? of|contains?|uses?)[?!. ]*", body, re.I)
                        if indirect and not re.match(r"(?:do|does|did|is|are)\b", indirect[2], re.I):
                            verb = indirect[3].lower().split()
                            singular = verb[0].endswith("s")
                            verb[0] = verb[0][:-1] if singular else verb[0]
                            if (indirect[1].lower() == "where") == (verb[0] == "live"):
                                body = f"{indirect[1]} {'does' if singular else 'do'} {indirect[2]} {' '.join(verb)}?"
    # Repeated letters in an interrogative predicate, not in an entity.
    # Limit to a closed vocabulary of grammatical words and whole tokens.
    pattern = (r"^((?:na\s*[cč]o|k\s+[cč]omu)\s+(?:sa\s+)?)([\w]+)(\s+.+)"
               if language == "SK" else r"^((?:what|how)\s+)([\w]+)(\s+.+)")
    match = re.fullmatch(pattern, body, re.I)
    if match:
        word = match[2]
        allowed = {"sluzi", "sluzia", "pouziva", "pouzivaju", "vyuziva", "vyuzivaju"} if language == "SK" else {"is", "are", "many", "does", "do"}
        folded = normalize(word)
        repairs = {folded[:i] + folded[i+1:] for i in range(1,len(folded))
                   if folded[i] == folded[i-1]} & allowed
        if folded not in allowed and len(repairs) == 1:
            body = match[1] + repairs.pop() + match[3]
    if language == "SK":
        body = re.sub(r"^[cč]o\s+znamen[áa](?:\s+pojem)?\s+", "Čo je ", body, count=1, flags=re.I)
    else:
        body = re.sub(r"^what\s+does\s+(?:the\s+term\s+)?(.+?)\s+mean[?!. ]*$", r"What is \1?", body, count=1, flags=re.I)
    if not wrapped and body == inner and not discourse_removed:
        return text
    body = body.rstrip("?!. ") + "?"
    if parse_question(body, language) is not None or natural_pair(body, language):
        return body
    if discourse_removed:
        # The complete explicit explanation request was recognized before
        # removing the polite head; preserve its nominal-object grammar.
        return inner.rstrip("?!. ") + "?"
    # Leave unsupported/action wording exactly as received.
    return text


def route_question(text, language):
    """Distinguish a named subject from addressing SIRIUS by name."""
    cleaned = _unwrap_question(text)
    inner = _VOCATIVE.sub("", cleaned, count=1)
    question, repaired = parse_input_question(inner if inner != cleaned else text, language)
    topic = question.get("topic") if question else None
    if question and question["aspect"] == "overview" and topic is None:
        return question, repaired, True
    # An accented astronomical name is not the local product name.
    astronomical_name = bool(topic and re.fullmatch(r"sirius(?:e|u)?", topic)
                             and re.search(r"\bsírius(?:e|u)?\b", inner.casefold()))
    explicit = bool(topic and (question["aspect"] == "overview" or question.get("explanation_request") or inner != cleaned)
                    and (astronomical_name or not re.fullmatch(_SELF_OBJECTS[language], topic))
                    and not (language == "EN" and topic in {"it", "that", "this"})
                    and not (language == "SK" and topic in {"tom", "nom", "nej"}))
    return question, repaired, explicit


# Only question prefixes and one missing boundary; never rewrite commands,
# quoted filenames, approvals, or arbitrary words throughout a sentence.
_JOINED_DEFINITION = {
    "SK": (r"(čo|co|kto)(je|sú|su)\s+(.+)", r"(čo|co|kto)\s+(je|sú|su)([^\s]+(?:\s+.+)?)"),
    # "What island?" must not be reinterpreted as "What is land?".
    "EN": (r"(what|who)(is|are)\s+(.+)", r"(what|who)\s+(is|are)((?:the|an?)\s+.+)"),
}


def _joined_definition(text, language):
    if not text.endswith("?") or len(text) > 160:
        return None
    for pattern in _JOINED_DEFINITION[language]:
        match = re.fullmatch(pattern, text[:-1].rstrip(), flags=re.IGNORECASE)
        if not match:
            continue
        head, verb, topic = match.groups()
        words = topic.split()
        if not 1 <= len(words) <= 6 or not all(word.isalpha() for word in words):
            continue
        parsed = parse_question(f"{head} {verb} {topic}?", language)
        if parsed and parsed["aspect"] == "definition" and parsed["topic"]:
            return {**parsed, "topic": topic, "joined_prefix": True}
    return None


def parse_input_question(text, language):
    """Read-only interpretation. Raw text remains available to other routes."""
    cleaned = _unwrap_question(text)
    question = parse_question(cleaned, language)
    repaired = cleaned != text.strip()
    if question and question["aspect"] != "general":
        topic = question["topic"]
        quoted_topic = bool(topic and len(topic) >= 2 and topic[0] in _QUOTES and topic[-1] in _QUOTES)
        return question, repaired or quoted_topic
    if question is None and (joined := _joined_definition(cleaned, language)):
        return joined, True
    if len(cleaned) > 160 or not cleaned.rstrip().endswith("?"):
        return question, repaired
    words = normalize(cleaned).split()
    if not words:
        return question, repaired
    en = language == "EN"
    first = 1 if words[0] == ("and" if en else "a") else 0
    if first >= len(words):
        return question, repaired
    heads = ("what", "who", "how", "why") if en else ("co", "kto", "ako", "preco")
    words_to_check = {first: heads}
    if words[first] in heads and len(words) > first + 1:
        verbs = ("work", "operate", "function", "form") if en else (
            "funguje", "funguju", "vznika", "vznikaju")
        if en:
            words_to_check[first + 1] = ("do", "does", "did", "is")
        if not en or len(words) > first + 2:
            words_to_check[len(words) - 1] = verbs
        if not en:
            words_to_check[first + 1] = verbs
    candidates = {}
    for idx, vocabulary in words_to_check.items():
        word = words[idx]
        if word in vocabulary or not word.isalpha() or len(word) < 3:
            continue
        for target in vocabulary:
            if len(target) < 3 or not _one_edit(word, target):
                continue
            variant = words[:]
            variant[idx] = target
            parsed = parse_question(" ".join(variant), language)
            if parsed and (parsed["aspect"] != "general" or parsed["topic"] is None):
                candidates[(parsed["topic"], parsed["kind"], parsed["aspect"])] = parsed
    if len(candidates) == 1:
        return next(iter(candidates.values())), True
    return question, repaired


# Only recognized, explicitly stored aspects may extend a topic overview.
OVERVIEW = ("what", "overview")
OVERVIEW_DETAILS = ("overview_note", "products", "produkty", "operation_mechanism",
                    "mechanizmus_fungovania", "formation_process", "proces_vzniku",
                    "uses", "pouzitie", "examples", "priklad")
OVERVIEW_MAX_DETAILS = 6

# Attribute names are explicit contracts, not keywords searched in a summary.
ATTRIBUTES = {
    ('what', 'definition'): {'definition_brief', 'definition', 'zhrnutie', 'text', 'summary', 'overview', 'overview_intro'},
    OVERVIEW: {'zhrnutie', 'overview', 'definition', 'definition_brief', 'text', 'summary', 'overview_intro', *OVERVIEW_DETAILS},
    ('what', 'examples'): {'examples', 'example', 'priklad'},
    ('what', 'simple'): {'simple_explanation'},
    ('what', 'products'): {'products', 'produces', 'produkty', 'vytvara'},
    ('why', 'existence'): {'existence_causes', 'priciny_existencie'},
    ("why", "formation"): {"formation_causes", "priciny_vzniku"},
    ("how", "formation"): {"formation", "formation_process", "vznik", "proces_vzniku"},
    ("how", "operation"): {"operation_mechanism", "mechanizmus_fungovania"},
    ("why", "operation"): {"operation_causes", "priciny_fungovania"},
    ("why", "general"): {"cause", "causes", "reason", "pricina", "priciny"},
}
ATTRIBUTES = {**ATTRIBUTES, **types.ATTRIBUTE_KEYS}
for _aspect, (_name, _sk_label, _en_label) in ENVOY_ASPECTS.items():
    ATTRIBUTES[_aspect] = {*ATTRIBUTES[_aspect], "envoy_aspect_" + _name}
RELATIONS = {
    ('what', 'products'): {'vytvara', 'uvolnuje', 'produces', 'releases'},
    ('why', 'existence'): {'existuje v dosledku', 'exists because of'},
    ("why", "formation"): {"vznika v dosledku", "vznika pretoze", "is formed because of"},
    ("how", "formation"): {"vznika procesom", "forms through", "formation process"},
    ("how", "operation"): {"funguje pomocou", "works by", "operates by"},
    ("why", "operation"): {"funguje vdaka", "works because of", "operates because of"},
    ("why", "general"): {"ma pricinu", "is caused by", "caused by"},
}

RELATIONS.update(types.RELATION_KEYS)

def resolve_topic(topic, entities, edges, language):
    from runtime5.TECHNIC import _resolve
    from .topic_resolution import exact_label_matches, exact
    # Explicit accents can disambiguate; omitted accents cannot. Preserve
    # all original competing senses for accentless queries.
    if language == "SK" and exact(topic) != normalize(topic):
        direct = exact_label_matches(topic, entities, edges, language)
        if direct:
            return direct
    matches = _resolve(topic, entities, edges, prefer_key=language == "EN")
    if language == "EN" and not matches:
        without_article = re.sub(r"^(?:a|an|the)\s+", "", topic)
        if without_article != topic:
            matches = _resolve(without_article, entities, edges, prefer_key=True)
            topic = without_article
    if not matches:
        from runtime5.TECHNIC import _attributes
        matches = sorted(key for key, record in entities.items()
                         if any(normalize(alias) == normalize(topic)
                                for alias in _attributes(record).get('aliases', [])
                                if isinstance(alias, str)))
    return matches


def resolve_causal_subject(subject, entities, edges, language):
    """Deduplicate a legacy accentless storage key only if labels agree."""
    from runtime5.TECHNIC import _label
    from .topic_resolution import exact, has_alias_edge, spelling_equivalent

    subject = subject.strip(_QUOTES)
    matches = resolve_topic(subject, entities, edges, language)
    if len(matches) > 1 and not has_alias_edge(subject, edges, language):
        labels = {exact(_label(item, entities)) for item in matches}
        if len(labels) == 1:
            canonical = [item for item in matches if exact(item) in labels]
            if len(canonical) == 1 and all(spelling_equivalent(item, canonical[0]) for item in matches):
                return canonical
    return matches


def find_question_topics(topic, entities, edges, language):
    """Exact names take precedence. One-edit ties are reported, never ranked."""
    from .topic_resolution import has_alias_edge as has_alias_edge
    if topic and len(topic) >= 2 and topic[0] in _QUOTES and topic[-1] in _QUOTES:
        topic = topic[1:-1].strip()
    matches = resolve_topic(topic, entities, edges, language)
    if matches:
        return matches, False
    query = re.sub(r"^(?:a|an|the)\s+", "", topic) if language == "EN" else topic
    query = normalize(query)
    if language == "SK" and not has_alias_edge(topic, edges, language):
        matches = types.multiword_inflected_topics(query, entities, normalize)
        if matches:
            return matches, False
    if not 5 <= len(query) <= 96 or not all(word.isalpha() for word in query.split()):
        return [], False
    from runtime5.TECHNIC import _attributes, _label
    candidates = set()
    for key, record in entities.items():
        aliases = _attributes(record).get("aliases")
        if not isinstance(aliases, (tuple, list)):
            aliases = ()
        for name in (key, _label(key, entities), *aliases):
            if not isinstance(name, str) or abs(len(name) - len(query)) > 2:
                continue
            spelling = normalize(name)
            if spelling == query:
                return [], False  # A known but unresolved alias (e.g. cycle) is not a typo.
            # Changing a word's initial letter can turn a valid, locally
            # unknown term into a different known term (e.g. sleet/fleet).
            # Keep the original request rather than silently assuming a typo.
            initial_substitution = (
                len(query) == len(spelling) and any(
                    a != b and (i == 0 or query[i - 1] == " ")
                    for i, (a, b) in enumerate(zip(query, spelling))
                ) and sum(a != b for a, b in zip(query, spelling)) == 1
            )
            if not initial_substitution and _one_edit(query, spelling):
                candidates.add(name)
    candidates = sorted(candidates)
    # On a crowded vocabulary ask for an exact name instead of choosing a subset.
    if len(candidates) > 8:
        return candidates[:8], True
    matches = sorted({key for name in candidates for key in resolve_topic(name, entities, edges, language)})
    return matches, bool(matches)


def _question_form_matches(token,entities,edges,language,role):
    from .grammar_forms import graph_form_matches
    return graph_form_matches(token,entities,edges,language,role)


def _specific_oxide_composition(graph, request, entities, edges):
    """Use only the exact, field-sourced finished oxide composition.

    A broad composition gap may use this narrower aspect, never manufacturing
    inputs, a different subject, a condition-specific sample, or an inferred
    exhaustive list. The ordinary independent Auditor receives the unchanged
    typed evidence and the actual narrower question contract.
    """
    from dataclasses import replace
    from urllib.parse import urlsplit
    from runtime5.TECHNIC import _attributes
    from runtime5.kg_quality_review import quarantine_records
    from . import general
    from .topic_resolution import _bundled_aliases, exact, surface, spelling_equivalent

    # A curated exact alias (e.g. a finished-product label) may identify its
    # documented node; a fuzzy or generic-to-specific alias may not.
    resolution = request.resolution
    if resolution is not None:
        asked = surface(resolution.requested_term, request.language)
        target = request.entity
        if not (spelling_equivalent(asked, target) or resolution.route == "context"
                or (request.language, normalize(asked), normalize(target)) in _bundled_aliases()):
            return None
    attrs = _attributes(entities[request.entity])
    raw = attrs.get("oxide_composition")
    if raw is None:
        return None
    narrower = replace(request, aspect=types.OXIDE_COMPOSITION)

    def reject(reason):
        return general._result(narrower, (), (), "rejected", 0, (reason,))

    try:
        # Do not let a supplementary pack silently reintroduce a quarantined
        # exact composition attribute.
        if any(item["kind"] == "attribute" and
               exact(str(item["record"].get("subject", ""))) == exact(request.entity) and
               item["record"].get("attribute") in {"oxide_composition", "composition", "ingredients"}
               for item in quarantine_records({"quality_quarantine": getattr(graph, "quality_quarantine", [])})):
            return reject("quarantined_assertion")
    except (TypeError, ValueError):
        return reject("anti_graph_unavailable")
    sources = []
    for record in raw if isinstance(raw, list) else (raw,):
        if not isinstance(record, dict):
            return reject("unverified_relation_origin")
        if record.get("status") in {"pending", "proposed", "quarantined", "draft", "rejected"}:
            continue
        if record.get("negated") or record.get("negative") or record.get("polarity") == "negative":
            return reject("missing_evidence")
        if (any(record.get(field) for field in ("scope", "unit", "qualifier", "condition", "quantifier"))
                or record.get("subject", request.entity) != request.entity
                or str(record.get("language", request.language)).upper() != request.language
                or record.get("verification_status") in {"user_asserted", "unverified_input", "unverified", "unknown"}):
            return reject("wrong_question_aspect")
        text, origin, source_url = (record.get(field) for field in ("text", "origin", "source_url"))
        if not all(isinstance(value, str) and value.strip() for value in (text, origin, source_url)):
            return reject("unverified_relation_origin")
        try:
            url = urlsplit(source_url)
        except (ValueError, TypeError):
            return reject("unverified_relation_origin")
        if not (url.scheme == "https" and url.hostname and not url.username and not url.password
                and normalize(origin) not in {"user", "pouzivatel", "unknown", "neznamy"}):
            return reject("unverified_relation_origin")
        words = normalize(text)
        if re.search(r"\b(?:raw materials?|input materials?|batch for|made from|vstupne suroviny|vyraba sa z|vyrobne suroviny)\b", words):
            # A mislabeled or mixed manufacturing input paragraph is not a
            # finished-product composition source.
            return reject("wrong_question_aspect")
        sources.append((text.strip(), origin, source_url))
    if not sources:
        return reject("missing_evidence")
    if len(set(sources)) != 1:
        return reject("contradictory_evidence")
    evidence = _collect_evidence(narrower, entities, edges)
    # No inherited source metadata, substituted prose or secondary topic.
    if not evidence or any(
        item.subject != narrower.entity or item.language != narrower.language
        or item.kind != "attribute" or item.predicate != "oxide_composition" or item.negative
        or (item.value, dict(item.sources).get("origin"), dict(item.sources).get("source_url")) not in sources
        for item in evidence
    ):
        return reject("missing_or_changed_premise")
    lines, trace = general.run(narrower, evidence,
                               attribute_keys=ATTRIBUTES.get(types.OXIDE_COMPOSITION, ()),
                               relation_keys=())
    if trace["verdict"] != "audited":
        return [], trace
    if not lines or trace["retries"]:
        return reject("missing_or_changed_premise")
    return lines, trace


def answer_question(graph, question, language, *, context_entity=None, raw_text=None, strict_topic=False, comparison_operand=False):
    from runtime5.TECHNIC import _edges
    from .topic_resolution import build_resolution, has_alias_edge, nearby_graph_alias, original_term
    from .explanation_contract import CONDITIONAL_CAUSE, Request, taxonomy_relation
    from .documented_names import lookup, resolve as resolve_documented

    en = language == "EN"
    if (question["kind"], question["aspect"]) in {types.MEASURES, types.MEASURED_BY, types.USE}:
        from .measurement_purpose import answer as measured_answer
        measured = measured_answer(graph, question, language, context_entity=context_entity, raw_text=raw_text)
        if measured is not None:
            return measured
    base = {"action": "QUESTION_ANSWER", "question": dict(question), "evidence": []}
    topic = question["topic"]
    form_role = ("comparison" if comparison_operand else "overview" if question["aspect"]=="overview" else
                 "explanation" if question.get("explanation_request") else "definition")
    try:
        if topic and question["kind"] == "why" and question["aspect"] == "general":
            entities = knowledge_view(graph, language, include_causes=True)
        elif (question["kind"], question["aspect"]) in types.COUNT_LABELS:
            entities = knowledge_view(graph, language, include_counts=True)
        else:
            ref_topic=original_term(raw_text,topic).strip(_QUOTES).strip() if topic and (question["kind"],question["aspect"]) in {("what","definition"),OVERVIEW} else None
            if not topic and context_entity and (question["kind"],question["aspect"]) in {("what","definition"),OVERVIEW}:
                ref_topic=context_entity
            entities = reference_topic_view(knowledge_view(graph, language),graph,language,ref_topic,role=form_role)
        edges = _edges(graph)
    except (OSError, ValueError, TypeError, AttributeError):
        message = ("SIRIUS: The local evidence could not be read safely." if en else
                   "SIRIUS: Uložené podklady sa nedajú bezpečne načítať.")
        return {**base, "status": "NEEDS_CLARIFICATION", "knowledge_gap": True,
                "message": message, "response": message}
    guessed = False
    route = "name"
    indirect_alias = False
    condition = None
    condition_auxiliary = None
    # Preserve dedicated formation, operation and existence routes. For an
    # otherwise generic WHY, check exact subject names at clause boundaries.
    # An entire known SK name (e.g. a two-word concept) stays a generic WHY.
    if topic and question["kind"] == "why" and question["aspect"] == "general":
        parts = types.causal_clause(topic, language)
        sk_copula = not en and topic.startswith(("je ", "su "))
        known_whole = not en and not sk_copula and parts and resolve_topic(topic, entities, edges, language)
        if parts and not known_whole:
            clauses = [(subject, predicate, keys)
                       for subject, predicate in parts
                       if (keys := resolve_causal_subject(subject, entities, edges, language))]
            if len(clauses) != 1 and clauses:
                message = ("Several subjects could fit. Please name the topic separately." if en else
                           "Do otázky sa hodí viac pojmov. Napíš, prosím, ktorý chceš vysvetliť.")
                return {**base, "status": "AMBIGUOUS", "knowledge_gap": True,
                        "message": "SIRIUS: " + message}
            if clauses:
                head = topic.split(maxsplit=1)[0]
                condition_auxiliary = head if en and head in {"do", "does"} else None
                topic, condition, matches = clauses[0]
                question = {**question, "topic": topic, "aspect": CONDITIONAL_CAUSE[1], "condition": condition}
                base["question"] = dict(question)
    consumer = None
    if question["aspect"] == "use_check":
        from .topic_resolution import has_alias_edge, surface

        def local_endpoint(term):
            direct = resolve_topic(term, entities, edges, language)
            if not direct and not en:
                direct = types.inflected_topic(normalize(term), entities, normalize)
            if len(direct) != 1 or has_alias_edge(term, edges, language):
                return None
            name = direct[0]
            mode = "name" if normalize(surface(term, language)) == normalize(name) else "inflection"
            from .topic_resolution import check_topic
            resolution = build_resolution(term, name, language, route=mode)
            return name if not check_topic(Request(language, name, types.USERS_OF, resolution)) else None

        words = topic.split()
        candidates = ((question["consumer"], question["tool"]),) if en else tuple(
            (" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))
        ) if len(words) <= 12 else ()
        pairs = [(consumer_name, equipment, surface_term)
                 for actor, surface_term in candidates
                 if (consumer_name := local_endpoint(actor)) and (equipment := local_endpoint(surface_term))]
        if len(pairs) != 1:
            message = ("I cannot verify a use relation between those topics. Specify both names."
                       if en else "Neviem overiť, či jeden pojem používa druhý. Spresni oba názvy.")
            return {**base, "status": "NEEDS_CLARIFICATION", "knowledge_gap": True,
                    "message": "SIRIUS: " + message}
        consumer, equipment, topic = pairs[0]
        question = {"topic": topic, "kind": "what", "aspect": "users_of", "consumer": consumer}
        base["question"] = dict(question)
    if condition is None and topic is None:
        route = "context"
        matches = []
        if context_entity:
            from .topic_resolution import exact, has_alias_edge
            from runtime5.TECHNIC import _attributes
            if (question["kind"],question["aspect"]) in types.REFERENCE_PROPERTIES:
                from runtime5.chemistry_reference import reference_lookup
                matches = reference_lookup(context_entity,en)
                route = "reference"
                # A canonical IUPAC name is independently resolved by the
                # exact reference table; a legacy graph alias cannot redirect it.
                matches = [name for name in matches if exact(name)==exact(context_entity)]
            else:
                matches=[n for n in entities if exact(n)==exact(context_entity)
                         and _attributes(entities[n]).get("type")!="alias"
                         and not has_alias_edge(n,edges,language)]
        if len(matches)==1:
            base["question"]["topic"] = matches[0]
    elif condition is None:
        aspect = (question["kind"], question["aspect"])
        requested_name = original_term(raw_text, topic).strip(_QUOTES).strip()
        documented = lookup(requested_name, language, aspect, include_elements=True)
        from .documented_names import notation_warning
        options = notation_warning(requested_name, language, aspect)
        if options and documented is None:
            message = ("Check the exact chemical notation: " if en else "Spresni presný chemický zápis: ") + ", ".join(options) + "."
            if aspect in types.REFERENCE_PROPERTIES and requested_name in options:
                message = ("This notation does not identify a single chemical element." if en else
                           "Tento zápis neoznačuje jeden chemický prvok.")
            return {**base, "status": "NEEDS_CLARIFICATION", "knowledge_gap": True,
                    "candidates": list(options), "message": "SIRIUS: " + message}
        # Preserve the typed subject spelling through exact identity search.
        from .topic_resolution import exact, exact_label_matches
        if not en and exact(requested_name) != normalize(requested_name) and exact_label_matches(requested_name, entities, edges, language):
            topic = requested_name
        if documented is not None and aspect in types.COUNT_LABELS:
            from runtime5.TECHNIC import _attributes
            from .topic_resolution import exact, spelling_equivalent, surface
            spelling = surface(requested_name, language)
            direct_counts = [name for name, row in graph.entities.items()
                             if spelling_equivalent(spelling, name)
                             and any(normalize(f) in types.ATTRIBUTE_KEYS[aspect] for f in _attributes(row))]
            if len(direct_counts) == 1 and exact(direct_counts[0]) != exact(documented.canonical):
                documented = None
        if question.get("joined_prefix"):
            # A recovered boundary may only look up a uniquely matching local
            # name. Do not recover a second typo or follow an alias from it.
            from runtime5.TECHNIC import _attributes
            from .topic_resolution import exact, spelling_equivalent, surface
            spelling = surface(topic, language)
            eligible = [name for name, info in entities.items()
                        if spelling_equivalent(spelling, name) and _attributes(info).get("type") != "alias"]
            matches = sorted(name for name in eligible if exact(name) == spelling) or sorted(eligible)
        elif documented is not None:
            entity, problem = resolve_documented(documented, requested_name, entities, edges)
            if problem == "conflict":
                message = ("Several topics conflict with this name. Please specify the term." if en else
                           "Pri tomto názve sa údaje rozchádzajú. Spresni, prosím, ktorý pojem myslíš.")
                return {**base, "status": "AMBIGUOUS", "message": "SIRIUS: " + message}
            if problem == "missing" and documented.match in {"formula", "element_symbol"}:
                from runtime5.chemistry_reference import _elements, element_definition
                if any(r["znacka"] == documented.alias for r in _elements().values()):
                    entity, problem = documented.canonical, None
                    if aspect == ("what", "definition"):
                        entities[entity] = {"attributes": {"definition": element_definition(entity, en)}}
                # Compounds need their separately sourced definition, not an invented fact.
            if problem == "missing":
                message = (f"I have no local entry under the documented name ‘{documented.canonical}’. Try that name."
                           if en else f"Pod doloženým názvom „{documented.canonical}“ nemám lokálny záznam. Skús tento názov.")
                return {**base, "status": "NOT_FOUND", "knowledge_gap": True, "message": "SIRIUS: " + message}
            if aspect == ("what", "definition") and documented.match in {"formula", "element_symbol"}:
                from runtime5.chemistry_reference import _elements, element_definition
                if any(r["znacka"] == documented.alias for r in _elements().values()):
                    from runtime5.TECHNIC import _attributes
                    attrs = dict(_attributes(entities.get(entity, {})))
                    attrs.setdefault("definition", element_definition(entity, en))
                    entities[entity] = {"attributes": attrs}
            matches = [entity]
            route = "documented_name"
        elif aspect in types.REFERENCE_PROPERTIES:
            from runtime5.chemistry_reference import reference_lookup
            route = "reference"
            matches = reference_lookup(topic, en)
        elif aspect in {("what","definition"),("what","overview")} and not resolve_topic(requested_name,entities,edges,language) and not has_alias_edge(requested_name,edges,language) and (form_hits := _question_form_matches(requested_name,entities,edges,language, form_role)):
            matches=list(form_hits)
            route="entity_form_"+form_role
        elif question.get("explanation_request"):
            # A nominal command may not recover a guessed typo or a second
            # unrelated grammatical transformation.
            matches = resolve_topic(requested_name, entities, edges, language)
        elif strict_topic or aspect in types.NEW_ASPECTS:
            matches = resolve_topic(topic, entities, edges, language)
            if not matches and not en:
                route = "inflection"
                asked = topic.strip(_QUOTES).strip()
                matches = (types.inflected_topic(normalize(asked), entities, normalize)
                           if not strict_topic or not has_alias_edge(asked, edges, language) else [])
                indirect_alias = any(has_alias_edge(name, edges, language) for name in matches)
                matches = sorted({key for match in matches for key in resolve_topic(match, entities, edges, language)})
        else:
            matches = []
            if not en:
                asked = topic.strip(_QUOTES).strip()
                if not resolve_topic(asked, entities, edges, language) and not has_alias_edge(asked, edges, language):
                    matches = types.multiword_inflected_topics(normalize(asked), entities, normalize)
                    if matches:
                        route = "inflection"
                        indirect_alias = any(has_alias_edge(name, edges, language) for name in matches)
                        matches = sorted({key for name in matches
                                          for key in resolve_topic(name, entities, edges, language)})
            if not matches and aspect == ("what", "overview") and not en:
                asked = topic.strip(_QUOTES).strip()
                matches = resolve_topic(asked, entities, edges, language)
                if not matches:
                    forms = types.inflected_topic(normalize(asked), entities, normalize)
                    if forms:
                        route = "inflection"
                        indirect_alias = any(has_alias_edge(name, edges, language) for name in forms)
                        matches = sorted({key for form in forms
                                          for key in resolve_topic(form, entities, edges, language)})
            if not matches:
                matches, guessed = find_question_topics(topic, entities, edges, language)
                if guessed:
                    route = "typo"
                    indirect_alias = nearby_graph_alias(topic, edges, language)
    if len(matches)==1 and topic and (question["kind"],question["aspect"]) in {("what","definition"),OVERVIEW}:
        # An empty placeholder must not shadow a documented equivalent term.
        # Only the reviewed pack alias may supply this route, not a local guess.
        from .topic_resolution import _bundled_aliases, key, surface
        from runtime5.TECHNIC import _attributes
        old=matches[0]
        if not _attributes(entities.get(old,{})) and not any(e["source"]==old for e in edges):
            alias_hits=[n for n in entities if (language,key(surface(topic,language)),key(n)) in _bundled_aliases() and n!=old]
            if len(alias_hits)==1:
                matches=alias_hits
                route="name"
    if len(matches) != 1:
        if matches:
            message = ("Ambiguous name. Please specify: " if en else "Nejednoznačný názov. Spresni: ") + ", ".join(matches) + "."
        elif question.get("joined_prefix"):
            message = ("I could not match the topic locally after separating the words. "
                       "Please repeat the question with spaces."
                       if en else "Po oddelení slov som pojem nenašiel. Zopakuj otázku s medzerou.")
        else:
            message = ("I cannot identify the topic. Please specify the topic and what you want explained."
                       if en else "Neviem spoľahlivo určiť pojem. Spresni pojem a čo chceš vysvetliť.")
        return {**base, "status": "AMBIGUOUS" if matches else "NEEDS_CLARIFICATION", "message": "SIRIUS: " + message}
    from . import general

    entity = matches[0]
    aspect = question["kind"], question["aspect"]
    requested = original_term(raw_text, topic) if topic else entity
    requested = requested.strip(_QUOTES).strip()
    from runtime5.TECHNIC import _label
    from .topic_resolution import exact_label_matches
    direct_label = entity in exact_label_matches(requested, entities, edges, language)
    if (topic and aspect in {("what","definition"),OVERVIEW} and
            entities.get(entity,{}).get("_reference_classification_binding")):
        route="reference_classification_"+form_role
    resolution = build_resolution(requested, entity, language,
                                  graph_alias=indirect_alias or bool(topic and route != "reference"
                                                   and has_alias_edge(requested, edges, language) and not direct_label),
                                  route=route, stored_label=_label(entity, entities) if direct_label or route.startswith("entity_form_") else None)
    request = Request(language, entity, aspect, resolution, condition, condition_auxiliary)
    from .auditor import check_topic
    if check_topic(request):
        _, trace = general.run(request, ())
        message = (f"SIRIUS: I cannot verify the topic ‘{requested}’. Please specify the term." if en else
                   f"SIRIUS: Pojem „{requested}“ neviem spoľahlivo priradiť. Spresni, prosím, čo myslíš.")
        # A rejected generic-to-specific alias may help the user clarify,
        # but it supplies neither identity proof nor evidence for an answer.
        from .topic_resolution import narrower_alias_candidate
        if resolution.resolution_type == "alias" and narrower_alias_candidate(requested, entity, language):
            message = (
                f"SIRIUS: Do you mean '{requested}' in general, or the specific entry '{entity}'? "
                "Reply 'I mean …' with the full term." if en else
                f'SIRIUS: Myslíš „{requested}“ všeobecne alebo konkrétne „{entity}“? '
                'Napíš „Myslím …“ s celým názvom.'
            )
            base["candidates"] = [requested, entity]
        return {**base, "status": "NEEDS_CLARIFICATION", "knowledge_gap": True,
                "message": message, "response": message, "audit_trace": trace}
    if aspect in {types.USE_DIRECTION, types.CONTENT_DIRECTION}:
        # Slovak "čo [verb] X" can denote either endpoint. An inflected
        # object cannot be a nominative subject here. For an ambiguous
        # spelling use only the single evidenced direction, or clarify.
        from dataclasses import replace
        usage = aspect == types.USE_DIRECTION
        outgoing, incoming = ((types.INPUTS_USED, types.USERS_OF) if usage
                              else (types.CONTENTS, types.CONTAINERS_OF))
        verb = "používa" if usage else "obsahuje"
        candidates = (incoming,) if route == "inflection" else (outgoing, incoming)
        supported = [candidate for candidate in candidates
                     if _collect_evidence(replace(request, aspect=candidate), entities, edges)]
        # Do not silently substitute an incoming edge for a possible
        # nominative subject with no outgoing fact (e.g. "čo používa páka").
        # The reverse is available explicitly, or with a resolved object case.
        if len(candidates) != 1 and supported != [outgoing]:
            reverse = "Kto používa" if usage else "Kto alebo čo obsahuje"
            message = (f'SIRIUS: Spresni smer otázky. Napíš „Čo {entity} {verb}?“ '
                       f'alebo „{reverse} {entity}?“.')
            return {**base, "status": "NEEDS_CLARIFICATION", "knowledge_gap": True,
                    "message": message, "response": message}
        aspect = supported[0] if supported else candidates[0]
        question = {**question, "aspect": aspect[1]}
        base["question"] = dict(question)
        request = replace(request, aspect=aspect)
    elif not en and route == "inflection" and aspect in {types.CONTENTS, types.INPUTS_USED, types.MEMBERSHIP}:
        # A non-nominative form is not an explicit subject of these questions.
        message = f'SIRIUS: Spresni podmet otázky celým názvom „{entity}“.'
        return {**base, "status": "NEEDS_CLARIFICATION", "knowledge_gap": True,
                "message": message, "response": message}
    snapshot = _collect_evidence(request, entities, edges)
    if aspect in {("what","definition"), OVERVIEW}:
        from .definition_context import SHARED_FIELDS, classify, SUMMARY_DEFINITION
        explicit=any(e.kind=="attribute" and e.predicate not in SHARED_FIELDS for e in snapshot)
        if not explicit or aspect==OVERVIEW:
            from .knowledge_index import build
            try:
                # The local typed edges were already read from the resolved
                # graph snapshot. For reference adapters only, use a small
                # view of the exact selected entity to avoid copying the
                # entire graph on every definition or overview.
                from types import SimpleNamespace
                scoped=SimpleNamespace(entities={entity:entities[entity]},relations=[])
                inventory=build(scoped,language)
                if inventory.resolve(entity)==entity:
                    extra=[]
                    seen={(e.subject,e.predicate,e.value,e.negative) for e in snapshot}
                    for rec in inventory.for_topic(entity):
                        ident=(rec.subject,rec.predicate,rec.value,rec.negative)
                        if (ident not in seen and rec.subject==entity and rec.kind=="relation"
                                and taxonomy_relation(rec.predicate) and rec.traceable and not rec.scope
                                and dict(rec.sources).get("verification_status") not in {"user_asserted","unverified_input","unknown","unverified"}
                                and normalize(dict(rec.sources).get("origin","")) not in {"user","pouzivatel","unknown","neznamy"}):
                            extra.append(rec.evidence(f"E{len(snapshot)+len(extra)+1}"))
                            seen.add(ident)
                    if len(extra)+len(snapshot)<=64:
                        snapshot+=tuple(extra)
            except (OSError,ValueError,TypeError,AttributeError,KeyError):
                # If the shared inventory cannot safely be read, do not
                # manufacture a reference claim. Existing local evidence stays.
                pass
    if consumer is not None:
        snapshot = tuple(item for item in snapshot if item.subject == consumer)
    lines, trace = general.run(request, snapshot, attribute_keys=ATTRIBUTES.get(aspect, ()),
                               relation_keys=RELATIONS.get(aspect, ()))
    if trace["verdict"] == "rejected":
        reason = general.explain_trace(trace, language)
        message = "SIRIUS: " + reason
        return {**base, "status": "NEEDS_CLARIFICATION", "entity": entity,
                "knowledge_gap": True, "message": message, "response": message,
                "audit_trace": trace}
    # A generic composition question can use an independently audited,
    # exact narrower oxide aspect. Keep its explicit scope and never call
    # an input/material field the chemical composition of finished goods.
    if aspect == types.INGREDIENTS and not lines and not snapshot and trace["verdict"] == "gap":
        if specific := _specific_oxide_composition(graph, request, entities, edges):
            oxide_lines, oxide_trace = specific
            if oxide_trace["verdict"] != "audited":
                message = "SIRIUS: " + general.explain_trace(oxide_trace, language)
                return {**base, "status": "NEEDS_CLARIFICATION", "entity": entity,
                        "question": {**question, "aspect": types.OXIDE_COMPOSITION[1]},
                        "evidence": [], "audit_trace": oxide_trace, "knowledge_gap": True,
                        "message": message, "response": message}
            header = ("Documented oxide composition (not a complete analysis):" if en else
                      "Doložené oxidové zloženie (nie úplný rozbor):")
            message = "SIRIUS: " + header + "\n" + "\n".join(oxide_lines)
            return {**base, "status": "PARTIAL", "entity": entity,
                    "question": {**question, "aspect": types.OXIDE_COMPOSITION[1]},
                    "evidence": oxide_trace["evidence"], "audit_trace": oxide_trace,
                    "knowledge_gap": True, "message": message, "response": message}
    # "Made of" describes existing material, not solely manufacture.
    # An unambiguous documented composition can answer this wording when
    # the material route has no evidence. Never replace a negative,
    # conflicting or withheld material record, nor a "made from" question.
    if (aspect == types.MATERIAL and not lines and not snapshot
            and trace["verdict"] == "gap" and isinstance(raw_text, str)
            and re.fullmatch(r"what (?:is|are) .+? made of[?!. ]*" if en else
                             r"z coho (?:je|su) (?!vyroben).+?[?!. ]*", normalize(raw_text))):
        composition_question = {**question, "aspect": types.INGREDIENTS[1]}
        composed = answer_question(graph, composition_question, language,
                                   context_entity=context_entity, raw_text=raw_text,
                                   strict_topic=True)
        from urllib.parse import urlsplit
        def sourced(item):
            provenance = item.get("provenance", {})
            try:
                url = urlsplit(provenance.get("source_url", ""))
            except (TypeError, ValueError):
                return False
            return (url.scheme == "https" and url.hostname and not url.username and not url.password
                    and provenance.get("origin") and normalize(provenance["origin"]) not in
                    {"user", "pouzivatel", "unknown", "neznamy"}
                    and provenance.get("verification_status") not in
                    {"user_asserted", "unverified_input", "unverified", "unknown"})
        if (composed.get("audit_trace", {}).get("verdict") == "audited"
                and composed.get("entity") == entity and composed.get("evidence")
                and all(sourced(item) for item in composed["evidence"])):
            return composed
    if not lines:
        if (not question.get("joined_prefix") and aspect not in types.COUNT_LABELS
                and trace["verdict"] == "gap" and not any(item.negative for item in snapshot)):
            base["targeted_envoy_eligible"] = True
        names = {
            ('what', 'classification'): ('kategóriu', 'a category'),
            ('what', 'examples'): ('príklad', 'an example'),
            ('what', 'simple'): ('jednoduché vysvetlenie', 'a simple explanation'),
            ('what', 'products'): ('produkty alebo uvoľňované látky', 'products or released materials'),
            ('why', 'existence'): ('príčiny existencie', 'causes of existence'),
            ('what', 'definition'): ('definíciu', 'a definition'),
            ('what', 'overview'): ('všeobecný prehľad', 'a general overview'),
            ('why', 'formation'): ('príčiny vzniku', 'formation causes'),
            ('how', 'formation'): ('priebeh vzniku', 'formation process'),
            ('why', 'operation'): ('príčinu fungovania', 'why it works'),
            ('how', 'operation'): ('mechanizmus fungovania', 'how it works'),
        }
        names.update({
            types.INGREDIENTS: ('zloženie', 'composition'),
            types.MATERIAL: ('materiál', 'material'),
            types.PRODUCTS_FROM: ('výrobky z tohto materiálu', 'products made from this material'),
            types.MILK_TYPE: ('druh použitého mlieka', 'type of milk'),
            types.USE: ('použitie', 'use'),
            types.CONTENTS: ('obsah', 'contents'),
            types.INPUTS_USED: ('čo pojem používa', 'what the topic uses'),
            types.CONTAINERS_OF: ('čo obsahuje tento pojem', 'what contains this topic'),
            types.MEMBERSHIP: ('zaradenie do skupiny', 'group membership'),
            types.HABITAT: ('výskyt', 'habitat'),
            types.DIET: ('potravu', 'diet'),
            types.REQUIREMENTS: ('potrebné podmienky', 'requirements'),
            types.PLANET_ORDER: ('poradie planéty od Slnka', 'planet order from the Sun'),
        })
        requested = types.COUNT_LABELS.get(aspect, names.get(aspect, ('príčiny', 'causes')))[int(en)]
        if aspect == types.USERS_OF:
            if consumer is not None:
                message = (f"I have no stored evidence of a use link between '{consumer}' and '{entity}'." if en else
                           f"V grafe nemám uložený vzťah použitia medzi pojmami „{consumer}“ a „{entity}“.")
            else:
                message = (f"I have no stored evidence of who or what uses '{entity}'." if en else
                           f"V grafe nemám údaj o tom, kto alebo čo používa „{entity}“.")
        elif aspect == CONDITIONAL_CAUSE:
            display_condition = original_term(raw_text, condition)
            # Do not repeat an unsupported premise as a fact.
            message = (f"I found ‘{entity}’, but I have no evidence to confirm or explain the part ‘{display_condition}’."
                       if en else f"Pojem „{entity}“ poznám, ale časť „{display_condition}“ nemám podkladom potvrdenú ani vysvetlenú.")
        else:
            message = (f"For '{entity}' I have no separately stored evidence for: {requested}." if en else
                       f"Pre pojem „{entity}“ nemám samostatný uložený podklad pre: {requested}.")
    else:
        message = "\n".join(lines)
        if aspect == CONDITIONAL_CAUSE:
            display_condition = original_term(raw_text, condition)
            header = (f"Explanation for ‘{entity}’: {display_condition}" if en else
                      f"Vysvetlenie k pojmu „{entity}“: {display_condition}")
            message = header + "\n" + message
        if aspect == OVERVIEW:
            message = (f"Overview: {entity}" if en else f"Prehľad: {entity}") + "\n" + message
            if (not trace["retries"] and all(c["predicate"] in {
                    "zhrnutie", "overview", "definition", "definition_brief", "text", "overview_intro"}
                    and c["rule_id"] == "stored_attribute" for c in trace["claims"])):
                message += ("\nI have no other supported details for this overview." if en else
                            "\nK tomuto prehľadu nemám ďalšie podložené podrobnosti.")
        if trace["retries"]:
            message += ("\nSome claims were withheld by the audit." if en else
                        "\nNiektoré tvrdenia som po kontrole vynechal.")
    if guessed:
        note = f"Interpreting this as «{entity}»." if en else f"Rozpoznaný pojem: „{entity}“."
        message = note + "\n" + message
        base["topic_typo_recovered"] = True
    partial_source_list = False
    if lines and aspect in {types.MATERIAL, types.INGREDIENTS, types.CONTENTS}:
        groups = {}
        for record in trace["evidence"]:
            provenance=record.get("provenance",{})
            count=provenance.get("source_list_size")
            rel=record.get("relation",{})
            if (provenance.get("verification_status")!="supported_by_stored_source"
                    or not isinstance(count,str) or not count.isdigit()
                    or not rel.get("target")):
                continue
            group=(provenance.get("source_url"),provenance.get("evidence"),rel.get("relation"))
            expected,values=groups.setdefault(group,(int(count),set()))
            values.add(rel["target"])
        partial_source_list=any(len(values)<expected for expected,values in groups.values())
        if partial_source_list:
            message += ("\nThe recorded source lists additional materials not yet linked in this answer." if en else
                        "\nUložený zdroj uvádza aj ďalšie suroviny, ktoré v tejto odpovedi ešte nie sú prepojené.")
    from .user_definition import USER_DESCRIPTION
    partial_user_description = bool(lines and trace["claims"] and all(
        c["rule_id"] == USER_DESCRIPTION for c in trace["claims"]))
    if partial_user_description:
        message += ("\nThis is a user-provided description, not a complete definition." if en else
                    "\nJe to používateľský opis, nie úplná definícia.")
    from .definition_context import partial,LEGACY_CONTEXT
    partial_legacy_overview=bool(aspect==OVERVIEW and lines and any(
        c["rule_id"]==LEGACY_CONTEXT for c in trace["claims"]))
    partial_definition_context=bool(aspect==("what","definition") and lines and trace["claims"] and all(
        partial(c["rule_id"]) for c in trace["claims"]))
    if partial_definition_context:
        message += ("\nA complete sourced definition is not available; this is only stored context." if en else
                    "\nÚplnú doloženú definíciu nemám; toto je iba uložený kontext.")
    if partial_legacy_overview:
        message += ("\nThis overview includes context without a fully documented source." if en else
                    "\nPrehľad obsahuje kontext bez úplne doloženého zdroja.")
    return {**base, "status": "PARTIAL" if partial_user_description or partial_definition_context or partial_legacy_overview else "OK",
            "entity": entity, "evidence": trace["evidence"], "audit_trace": trace,
            "knowledge_gap": not bool(lines) or partial_source_list or partial_user_description or partial_definition_context or partial_legacy_overview, "message": "SIRIUS: " + message,
            "response": "SIRIUS: " + message}

def _collect_evidence(request, entities, edges):
    """Build the evidence from the selected language graph before analysis."""
    from runtime5.TECHNIC import _attributes, _provenance
    from .explanation_contract import CLASSIFICATION, CONDITIONAL_CAUSE, Evidence, Request, condition_matches, key, taxonomy_relation

    def voted_negative(record):
        return (record.get("negated") is True or record.get("polarity") == "negative"
                or normalize(str(record.get("relation") or "")).replace("_", " ")
                in types.NEGATIVE_RELATIONS.get(request.aspect, ()))

    def final_record(record):
        if record.get("alias_binding"):
            from .professor_aliases import binding_current
            if not binding_current(record, entities, edges, request.language):
                return False
        return record.get("status") not in ("pending", "proposed", "quarantined", "draft", "rejected")

    rows = []
    def add(subject, kind, predicate, value, sources, negative):
        rows.append(Evidence(f"E{len(rows)+1}", request.language, subject, kind, predicate,
                             value, tuple(sources.items()), negative))

    entity, aspect = request.entity, request.aspect
    if aspect in types.REFERENCE_PROPERTIES:
        from runtime5.chemistry_reference import element_facts
        for fact in element_facts(entity, request.language == "EN", reference_name=entity):
            if key(fact["relation"]) in RELATIONS[aspect]:
                add(entity, "relation", fact["relation"], fact["target"], fact["provenance"], False)
        return tuple(rows)
    attrs = _attributes(entities[entity])
    if aspect in types.COUNT_LABELS:
        for label, raw in attrs.items():
            if normalize(label) not in types.ATTRIBUTE_KEYS[aspect]:
                continue
            for item in raw if isinstance(raw, list) else (raw,):
                record = item if isinstance(item, dict) else {"value": item}
                if not final_record(record) or record.get("scope") or record.get("unit"):
                    continue
                value = types.count_value(record.get("value", record.get("text")))
                if value is not None:
                    add(entity, "attribute", label, value, _provenance(record, {}), voted_negative(record))
        return tuple(rows)
    if aspect == CONDITIONAL_CAUSE:
        table = attrs.get("causes_by_condition")
        if not isinstance(table, dict):
            return ()
        for condition, values in table.items():
            if not isinstance(condition, str) or not condition_matches(request, normalize(condition)):
                continue
            stored_condition = normalize(condition)
            for record in values if isinstance(values, list) else (values,):
                if not isinstance(record, dict) or not final_record(record):
                    continue
                text = record.get("text")
                if isinstance(text, str) and text.strip():
                    add(entity, "attribute", stored_condition, text.strip(),
                        _provenance(record, {}), voted_negative(record))
        return tuple(rows)
    priorities = {
        ("what", "definition"): ("definition_brief", "definition", "envoy_aspect_definition", "zhrnutie", "summary", "text", "overview", "overview_intro"),
        OVERVIEW: ("definition_brief", "definition", "zhrnutie", "summary", "overview", "text", "overview_intro"),
        ("how", "formation"): ("formation_process", "proces_vzniku", "formation", "vznik", "envoy_aspect_formation_process"),
    }
    preferred = next((name for name in priorities.get(aspect, ()) if attrs.get(name)), None)
    fields = attrs.items()
    if aspect == OVERVIEW:
        # Keep the existing graph's summary first, then collect extra evidence.
        fields = sorted(fields, key=lambda pair: (OVERVIEW_DETAILS.index(normalize(pair[0]))
                       if normalize(pair[0]) in OVERVIEW_DETAILS else -1))
    detail_count = 0
    if aspect == ("what", "definition"):
        fields = [(name, attrs[name]) for name in priorities[aspect] if name in attrs]
        preferred = None
    for label, value in fields:
        if aspect == ("what", "definition") and rows:
            from .definition_context import SHARED_FIELDS, classify, SUMMARY_DEFINITION
            if any(e.predicate not in SHARED_FIELDS or (classify(e,entity,request.language) or (None,))[0]==SUMMARY_DEFINITION for e in rows):
                break
        name = normalize(label)
        extra = aspect == OVERVIEW and name in OVERVIEW_DETAILS
        # A legacy preferred text may coexist with a better sourced summary.
        # Read both through the same inventory; keep the additional source
        # only if the independent definition relevance classifier accepts it.
        shared_secondary=aspect==OVERVIEW and name in {"zhrnutie","overview","summary","overview_intro","text"} and label!=preferred
        if (preferred is not None and label != preferred and not extra and not shared_secondary) or name not in ATTRIBUTES.get(aspect, ()):
            continue
        for item in value if isinstance(value, list) else [value]:
            record = item if isinstance(item, dict) else {"text": item}
            text = record.get("text")
            if not isinstance(text, str) or not text.strip() or not final_record(record):
                continue
            if aspect in {types.HABITAT,types.DIET,types.REQUIREMENTS,types.PLANET_ORDER} and normalize(text) in {"neznamy","unknown","nespecifikovany","unspecified"}:
                continue
            provenance = _provenance(record, {})
            if label.startswith("envoy_aspect_"):
                if not exact_source(record, entity, request.language):
                    continue
                provenance["article_title"] = record["article_title"]
            if label == "zhrnutie" and attrs.get("stav") == "obohatené_cez_envoy":
                from runtime5.envoy_normalizer_5 import complete_article_excerpt
                from runtime5.envoy_normalizer_5 import article_lead
                lead = article_lead(text)
                text = complete_article_excerpt(lead, len(lead))
                if not text:
                    # Old data remains untouched; do not release navigation lists or fragments.
                    continue
                stored = attrs.get("zhrnutie_provenance")
                if isinstance(stored, dict):
                    recorded = {k: stored[k] for k in ("origin", "article_title", "source_url")
                                if isinstance(stored.get(k), str) and stored[k].strip()}
                    if recorded:
                        provenance = recorded
            if provenance == {"origin": "neznámy"}:
                provenance = _provenance({"source": entity}, entities)
                # Old saved Envoy definitions retained this acquisition marker,
                # but not necessarily a URL. Never invent the missing citation.
                if (provenance == {"origin": "neznámy"} and label == "zhrnutie"
                        and attrs.get("stav") == "obohatené_cez_envoy"):
                    provenance = {"origin": ("Stored via Envoy (article not recorded)"
                                             if request.language == "EN" else
                                             "Uložené cez Envoy (článok nezaznamenaný)")}
            if label in {"zhrnutie","summary","overview","overview_intro","text"}:
                provenance={**provenance,**{k:v for k,v in record.items() if isinstance(v,str) and k in {"origin","title","article_title","source_url","verification_status"}}}
                stored = attrs.get(label+"_provenance")
                if isinstance(stored,dict):
                    if not final_record(stored):
                        continue
                    provenance={**provenance,**{k:v for k,v in stored.items() if isinstance(v,str) and k in {"origin","title","article_title","source_url","verification_status"}}}
                if label=="zhrnutie" and attrs.get("stav")=="obohatené_cez_envoy":
                    provenance["legacy_acquisition"]="stored_envoy"
                if aspect == ("what","definition") or shared_secondary:
                    from .definition_context import classify,LEGACY_CONTEXT
                    candidate=Evidence("candidate",request.language,entity,"attribute",label,text.strip(),tuple(provenance.items()),voted_negative(record))
                    classified=classify(candidate,entity,request.language)
                    if classified is None or (shared_secondary and classified[0]==LEGACY_CONTEXT):
                        continue
            negative = voted_negative(record) or (isinstance(attrs.get(label+"_provenance"),dict) and voted_negative(attrs[label+"_provenance"]))
            if extra and not negative:
                if detail_count >= OVERVIEW_MAX_DETAILS:
                    continue
                detail_count += 1
            add(entity, "attribute", label, text.strip(), provenance, negative)

    if aspect==OVERVIEW:
        from .definition_context import SHARED_FIELDS,classify,LEGACY_CONTEXT
        def priority(item):
            if item.predicate in {"definition_brief","definition"}:return 0
            found=classify(item,entity,request.language) if item.predicate in SHARED_FIELDS else None
            if found and found[0]!=LEGACY_CONTEXT:return 1
            if item.predicate in SHARED_FIELDS:return 2
            return 3
        from dataclasses import replace
        rows=[replace(item,id=f"E{i}") for i,item in enumerate(sorted(rows,key=priority),1)]

    # An empty/rejected historical preferred field must not hide a later
    # audited, explicitly typed Envoy record for the same topic.
    if not rows and preferred and not preferred.startswith("envoy_aspect_") and aspect in ENVOY_ASPECTS:
        label = "envoy_aspect_" + ENVOY_ASPECTS[aspect][0]
        record = attrs.get(label)
        if exact_source(record, entity, request.language) and final_record(record):
            text = record.get("text")
            if isinstance(text, str) and text.strip():
                provenance = {**_provenance(record, {}), "article_title": record["article_title"]}
                add(entity, "attribute", label, text.strip(), provenance, voted_negative(record))

    if aspect == CLASSIFICATION:
        known = {key(name) for name in entities}
        typed = [e for e in edges if final_record(e) and taxonomy_relation(e["relation"])
                 and key(e["source"]) in known and key(e["target"]) in known]
        roots = [e for e in typed if key(e["source"]) == key(entity)]
        intermediate = {key(e["target"]) for e in roots if not voted_negative(e)}
        selected = [e for e in typed if key(e["source"]) in intermediate | {key(entity)}]
    elif aspect == ("what", "overview"):
        from .explanation_contract import definition_relation, overview_relation
        # The overview includes only relationships grounded in this graph;
        # sharing a word in the label is not evidence that topics are related.
        selected = [e for e in edges if final_record(e) and (
            (e["source"] == entity
             and (definition_relation(e["relation"], e["target"], request.language)
                  or (e["target"] in entities and overview_relation(e["relation"], request.language))))
            or (e["target"] == entity and e["source"] in entities
                and e["source"] != entity and taxonomy_relation(e["relation"])))]
    elif aspect == ("what", "definition") and (not rows or all(e.predicate in {"overview_intro","overview","zhrnutie","summary","text"} for e in rows)):
        from .explanation_contract import definition_relation
        from .user_definition import copula_language, record_sources, user_marker
        selected = [e for e in edges if final_record(e) and e["source"] == entity
                    and definition_relation(e["relation"], e["target"], request.language)
                    and not (copula_language(e["relation"]) and user_marker(e))]
        if not selected:
            # One original relation is the evidence. Professor's cached
            # explanations never supply a missing or altered premise.
            for edge in edges:
                if edge["source"] != entity or not final_record(edge):
                    continue
                sources = record_sources(edge, request.language)
                if sources is not None:
                    add(entity, "relation", edge["relation"], edge["target"], sources,
                        voted_negative(edge) or edge.get("negative") is True)
    elif aspect in types.REVERSE_ASPECTS:
        selected = [e for e in edges if final_record(e) and normalize(e["target"]) == normalize(entity)
                    and normalize(e["relation"]).replace("_", " ") in set(RELATIONS[aspect]) | types.NEGATIVE_RELATIONS.get(aspect, set())
                    and (aspect not in {types.USERS_OF, types.CONTAINERS_OF} or (e["target"] == entity and e["source"] in entities))]
    else:
        selected = [e for e in edges if final_record(e) and normalize(e["source"]) == normalize(entity)
                    and normalize(e["relation"]).replace("_", " ") in set(RELATIONS.get(aspect, ())) | types.NEGATIVE_RELATIONS.get(aspect, set())
                    and (aspect not in {types.CONTENTS, types.INPUTS_USED, types.MEMBERSHIP}
                         or (e["source"] == entity and e["target"] in entities))]
    if aspect == types.CONTENTS and selected:
        # Prefer exact directed rows. A composition paragraph is a fallback,
        # not a way to bypass a negative or contradicted typed relationship.
        rows.clear()
    if aspect == types.MILK_TYPE:
        selected = [e for e in selected if types.milk_value(e["relation"], e["target"], normalize)]
    if aspect == types.USE and not rows and not selected:
        # A sourced definition can also contain one complete, explicit
        # sentence on purpose. Never use an unsourced summary or a pronoun.
        from runtime5.envoy_aspects import aspect_excerpt
        stored = attrs.get("zhrnutie_provenance")
        if exact_source(stored, entity, request.language) and final_record(stored):
            sentence = aspect_excerpt(stored["article_title"], attrs.get("zhrnutie"), "use", request.language)
            if sentence:
                add(entity, "attribute", "stored_use_excerpt", sentence,
                    dict(stored), voted_negative(stored))
    for edge in selected:
        add(edge["source"], "relation", edge["relation"], edge["target"], _provenance(edge, entities),
            voted_negative(edge))
    if aspect == ("what", "overview") and not rows:
        from .user_definition import record_sources
        for edge in edges:
            if edge["source"]!=entity or not final_record(edge):continue
            sources=record_sources(edge,request.language)
            if sources is not None:
                add(entity,"relation",edge["relation"],edge["target"],sources,
                    voted_negative(edge) or edge.get("negative") is True)
    if aspect == ("what", "overview"):
        children = sorted({e["source"] for e in selected if e["target"] == entity
                           and taxonomy_relation(e["relation"]) and not voted_negative(e)})[:3]
        for child in children:
            definition = _collect_evidence(Request(request.language, child, ("what", "definition")),
                                           entities, edges)
            for item in definition:
                if item.kind == "attribute":
                    add(item.subject, item.kind, item.predicate, item.value, dict(item.sources), item.negative)
    return tuple(rows)
