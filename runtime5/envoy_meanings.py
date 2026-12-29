"""Bounded Wikipedia meaning options; options provide identity hints, not facts."""
import re
import unicodedata
from urllib.parse import unquote, urlsplit

from .envoy_aspects import suitable_topic

TTL = 120
LABELS = {
    "animal": ("živočích", "animal"),
    "fish": ("ryba", "fish"),
    "film": ("film", "film"),
    "song": ("pieseň", "song"),
    "surname": ("priezvisko", "surname"),
    "music": ("hudba", "music"),
}
_SYNONYMS = {
    "SK": {"animal": {"zivocich", "zivocicha", "zviera"}, "fish": {"ryba", "rybu"},
           "film": {"film"}, "song": {"piesen", "skladba"}, "surname": {"priezvisko"}, "music": {"hudba"}},
    "EN": {"animal": {"animal"}, "fish": {"fish"}, "film": {"film", "movie"},
           "song": {"song"}, "surname": {"surname"}, "music": {"music"}},
}


def _key(text):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                            if not unicodedata.combining(c)).split()).rstrip(".! ")


def _classify(title, description, language):
    title, description = _key(title), _key(description)
    combined = title + " " + description
    if re.search(r"\b(?:film|movie)\b", combined):
        return "film"
    if re.search(r"\b(?:piesen|song)\b", combined):
        return "song"
    if re.search(r"\b(?:priezvisko|surname)\b", combined):
        return "surname"
    if re.search(r"\b(?:hudba|music|musical)\b", combined):
        return "music"
    if re.search(r"\b(?:ryba|druh ryby|fish)\b", combined):
        return "fish"
    if re.search(r"\b(?:zivocich|zviera|animal)\b|^prislusnik radu\b", description):
        return "animal"
    return ""


def _identity(text):
    return " ".join(unicodedata.normalize("NFC", text).replace("_", " ").split())


def _words(text):
    return set(re.findall(r"[^\W\d_]+", _key(text))) - {"a","an","the","of","for","in","as","to","v","vo","na","pre","ako","z","zo","s","so","je","sa"}


def _qualifier(original):
    # Only explicit words from the approved query, never guessed domains.
    match = re.fullmatch(r"(.+?)\s+(?:in|as|for|v|vo|na|ako|pre)\s+(.+)", original, re.I)
    return (match[1], match[2]) if match else (original, "")


def _candidate(title, description="", language="EN", page_id=None):
    if not suitable_topic(title):
        return None
    # Descriptions are unverified provider text, never an identity proof.
    description = description if isinstance(description, str) else ""
    description = " ".join(description.split())[:180]
    if not description.isprintable() or re.search(r"[<>\[\]]", description):
        description = ""
    if page_id is not None and (type(page_id) is not int or page_id <= 0):
        return None
    from urllib.parse import quote
    candidate = {"title": title, "kind": _classify(title, description, language),
                 "description": description,
                 "url": f"https://{language.lower()}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
                 "candidate_only": True}
    if page_id is not None:
        candidate["page_id"] = page_id
    return candidate


def title_covers_query(original, title, language):
    """Title-only lexical coverage for unqualified phrases.
    Morphology and explicit bracket domains are retrieval hints, not identity.
    """
    from inspektor_general.grammar_forms import entity_form_matches
    asked=_words(original)
    title_words=_words(title)
    qualifier=re.search(r"\(([^()]+)\)\s*$",title)
    scoped_words=_words(qualifier[1]) if qualifier else set()
    def domain_stems(word, suffixes):
        return {word[:-len(s)] for s in suffixes if word.endswith(s) and len(word)-len(s)>=5}
    def matches(word, other):
        if word==other or entity_form_matches(word,other,language,"overview") or entity_form_matches(other,word,language,"overview"):
            return True
        if language=="SK" and other in scoped_words:
            # Limited derivational match only on an explicit title qualifier:
            # adjective <-> named discipline (e.g. -ny / -nictvo).
            adj=("ny","na","ne","sky","ska","ske","icky","icka","icke")
            domain=("nictvo","ctvo","stvo","ika")
            return bool(domain_stems(word,adj)&domain_stems(other,domain))
        return False
    # Distinct coverage: one title token cannot stand for two modifiers.
    from functools import lru_cache
    @lru_cache(maxsize=4096)
    def cover(remaining, available):
        if not remaining:return True
        word,*rest=remaining
        return any(matches(word,other) and cover(tuple(rest),available-{other}) for other in sorted(available))
    return bool(asked) and len(asked)<=len(title_words)<=12 and cover(tuple(sorted(asked)),frozenset(title_words))


def competing_titles(original, titles, language="EN", descriptions=()):
    """Expose competing exact/qualified/whole-word or distinct inflected titles.
    Morphological similarity here is only a candidate, not an alias or proof.
    """
    from inspektor_general.grammar_forms import entity_form_matches
    base = _key(original)
    if not base or "(" in base or not isinstance(titles, list):
        return []
    options, seen, anchors = [], set(), 0
    for i, title in enumerate(titles[:12]):
        if not suitable_topic(title):
            continue
        label = _key(title)
        exact_title = label == base
        qualified = bool(re.fullmatch(re.escape(base)+r" \([^()]+\)", label))
        form = entity_form_matches(original, title.casefold(), language, "definition")
        whole_word = bool(re.search(r"(?<!\w)"+re.escape(base)+r"(?!\w)", label))
        scoped_full = "(" in label and title_covers_query(original,title,language)
        if not (exact_title or qualified or form or whole_word or scoped_full):
            continue
        if len(_words(original))>1 and not title_covers_query(original,title,language):
            continue
        if _qualifier(original)[1] and len(_words(original))!=len(_words(title)):
            continue
        identity = _identity(title)
        if identity in seen:
            continue
        seen.add(identity)
        desc=descriptions[i] if isinstance(descriptions,list) and i<len(descriptions) else ""
        row = _candidate(title, desc, language)
        if row:
            options.append(row)
            anchors += int(exact_title or qualified or form or scoped_full)
    # A sole parenthesized meaning still requires selection. For ordinary
    # broad compound titles retain existing source-bound alias verification.
    if len(options)>=2 and anchors:
        return options[:6]
    if len(options)==1 and "(" in options[0]["title"] and title_covers_query(original,options[0]["title"],language):
        return options
    return []


def _bound_context_hint(title, description, context, language, alternate=""):
    """A complete context in a subject-bound defining clause is only a hint.
    Different titles additionally require a literally delimited alternate name.
    Never treat a search excerpt as verified identity or permission to write.
    """
    if not description or not context:
        return False
    first = re.split(r"[.!?;…]", _key(description), maxsplit=1)[0].strip()
    name = _key(title)
    if not first or not name:
        return False
    prefix = r"(?:a |an |the )?" if language == "EN" else ""
    subject = re.escape(name)
    if alternate:
        indicator = (r"(?:also called|also known as)" if language == "EN" else
                     r"(?:znamy aj ako|znama aj ako|zname aj ako|nazyvany aj|nazyvana aj|nazyvane aj|tiez nazyvany|tiez nazyvana|tiez nazyvane)")
        alias = re.escape(_key(alternate))
        subject += r"(?:,\s*"+indicator+r"\s+"+alias+r",|\s*\("+indicator+r"\s+"+alias+r"\))"
    frame = (r"(?:is|are|denotes|refers to|is used for|are used for)" if language == "EN" else
             r"(?:je|su|oznacuje|oznacuju|sluzi na|sluzia na)")
    match = re.match(prefix + subject + r"\s+" + frame + r"\b(.*)", first)
    if not match:
        return False
    # Reject negative/uncertain leads and definitions of an instance/brand,
    # unless that category itself is explicitly what the user asked for.
    if re.search(r"\b(?:not|never|may|might|nie|nikdy|mozno|moze)\b",match[1]):
        return False
    example = (r"(?:brand|company|manufacturer|model|product|example|person|surname)" if language=="EN" else
               r"(?:znacka|spolocnost|firma|vyrobca|model|produkt|priklad|osoba|priezvisko)")
    if re.match(r"\s*(?:a |an |the )?(?:[a-z]+ ){0,3}"+example+r"\b",match[1]) and not re.search(r"\b"+example+r"\b",_key(context)):
        return False
    phrase = _key(context)
    return bool(phrase and re.search(r"(?<!\w)"+re.escape(phrase)+r"(?!\w)", first))


def contextual_candidates(original, rows, language):
    """Bounded, deterministic suggestions, not semantic equivalence.
    Explicit scope must be covered by the title or a subject-bound lead.
    """
    stem, context = _qualifier(original)
    if not isinstance(rows,list):
        return []
    from bs4 import BeautifulSoup
    result, seen = [], set()
    for i,row in enumerate(rows[:8]):
        if not isinstance(row,dict) or row.get("ns",0)!=0:
            continue
        title=row.get("title")
        if not suitable_topic(title) or _identity(title) in seen:
            continue
        snippet=row.get("snippet","")
        if not isinstance(snippet,str) or len(snippet)>2000:
            snippet=""
        desc=BeautifulSoup(snippet,"html.parser").get_text(" ",strip=True)
        candidate=_candidate(title,desc,language,row.get("pageid"))
        if candidate is None:
            continue
        seen.add(_identity(title))
        stem_match=title_covers_query(stem,title,language)
        title_match=title_covers_query(original,title,language)
        if not context:
            if not title_match:
                continue
            score=2
        elif title_match and len(_words(original))==len(_words(title)):
            score=3
        elif stem_match:
            # A modified title with a different qualifier must not be rescued
            # by a snippet mentioning the requested words in passing.
            if _key(title)!=_key(stem) or not _bound_context_hint(title,desc,context,language):
                continue
            score=2
        else:
            # Preserve the no-dropping-modifiers rule for a partial subject.
            if _words(stem)&_words(title) or not _bound_context_hint(title,desc,context,language,alternate=stem):
                continue
            score=1
        result.append(((score,-i),candidate))
    return [row for _,row in sorted(result,key=lambda pair:pair[0],reverse=True)[:6]]


def extract_options(html, original, language):
    if not isinstance(html, str) or not html or len(html) > 400000:
        return []
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    root = soup.select_one(".mw-parser-output") or soup
    options = []
    used = {_key(original)}
    heading = ""
    for item in root.find_all(["li", "h2", "h3", "h4"], limit=180):
        if item.name != "li":
            heading = _key(item.get_text(" ", strip=True))
            if heading in {"see also", "references", "external links", "further reading",
                           "pozri aj", "referencie", "literatura", "externe odkazy"}:
                break
            continue
        if item.find_parent("li"):
            continue
        for anchor in item.find_all("a", href=True, limit=8):
            if anchor.find_parent("li") is not item:
                continue
            try:
                url = urlsplit(anchor["href"])
                if url.scheme or url.netloc or url.query or url.fragment:
                    continue
                prefix = "/wiki/" if url.path.startswith("/wiki/") else "./" if url.path.startswith("./") else None
                if prefix is None:
                    continue
                title = unquote(url.path[len(prefix):]).replace("_", " ").strip()
            except (TypeError, ValueError):
                continue
            if not suitable_topic(title) or _key(title) in used:
                continue
            used.add(_key(title))
            description = item.get_text(" ", strip=True)[:200] + " " + heading[:40]
            kind = _classify(title, description, language)
            row = _candidate(title, description, language)
            if row:
                row["kind"] = kind
                options.append(row)
            break
        if len(options) == 24:
            break
    # Prefer different recognized meanings before filling with other options.
    distinct, remaining, types = [], [], set()
    for item in options:
        kind = item["kind"]
        if kind and kind not in types:
            distinct.append(item)
            types.add(kind)
        else:
            remaining.append(item)
    return (distinct + remaining)[:6]


def select_option(text, options, language):
    key = _key(text)
    key = re.sub(r"^(?:myslim |i mean |the |a |an )", "", key)
    if re.fullmatch(r"[1-6]", key):
        index = int(key) - 1
        return options[index] if index < len(options) else None
    exact = [row for row in options if _identity(text.rstrip(".!")).casefold() == _identity(row["title"]).casefold()]
    if not exact:
        exact = [row for row in options if key == _key(row["title"])]
    if len(exact) == 1:
        return exact[0]
    matches = [row for row in options if key in _SYNONYMS[language].get(row["kind"], ())]
    if not matches and key in _SYNONYMS[language]["animal"]:
        matches = [row for row in options if row["kind"] in {"animal", "fish"}]
    return matches[0] if len(matches) == 1 else None


def prompt_options(topic, options, language):
    en = language == "EN"
    heading = (f"‘{topic}’ has more than one meaning. Say which one you mean, or enter its number:"
               if en else f"„{topic}“ má viac významov. Napíš, ktorý myslíš, alebo zadaj číslo:")
    if any(row.get("candidate_only") for row in options):
        if len(options)==1:
            heading = (f"Possible article for '{topic}': choose the title or number:" if en else
                       f"Možný článok pre „{topic}“: vyber názov alebo číslo:")
        heading += ("\nUnverified article suggestions. Select a title to review; nothing has been saved." if en else "\nNeoverené návrhy článkov. Vyber názov na kontrolu; nič som neuložil.")
    rows = []
    for idx, row in enumerate(options, 1):
        labels = LABELS.get(row["kind"])
        label = f"{labels[int(en)].capitalize()} · " if labels else ""
        rows.append(f"{idx}. {label}{row['title']}" + (f" — {row['description']}" if row.get("description") else "") + (f" [{row['url']}]" if row.get("url") else ""))
    return "\n".join([heading, *rows])


def prompt_lookup(topic, row, language):
    labels = LABELS.get(row["kind"])
    en = language == "EN"
    meaning = f"{labels[int(en)]} – {topic}" if labels else topic
    return (f"Search Wikipedia via Envoy for '{meaning}' in ‘{row['title']}’? [YES/NO]"
            if en else f"Dohľadať cez Envoy „{meaning}“ v článku „{row['title']}“? [ÁNO/NIE]")


def material_form_uncertain(result, language):
    """A generated plural of a sourced mass-kind definition is not proof
    that the user meant that material rather than a distinct countable term.
    Direct/explicit reviewed forms are not penalized.
    """
    from inspektor_general.grammar_forms import entity_form_matches
    trace=result.get("audit_trace") or {}
    asked, resolved=trace.get("requested_term"),trace.get("resolved_entity")
    if (trace.get("verdict")!="audited" or trace.get("resolution_type")!="normalized"
            or not suitable_topic(asked) or not suitable_topic(resolved)
            or _key(asked)==_key(resolved)
            or not entity_form_matches(asked,resolved,language,"definition")):
        return None
    subject=re.escape(_key(resolved))
    # Generic lexical category of the defining clause, not a list of entities.
    predicate=(r"is (?:a |an )?(?:[a-z]+ ){0,4}(?:solid|liquid|gas|material|substance|mixture)\b"
               if language=="EN" else
               r"je (?:[a-z]+ ){0,4}(?:latka|material|zmes|kvapalina|plyn|pevna latka)\b")
    for row in trace.get("claims",()):
        if row.get("subject")!=resolved or row.get("predicate") not in {"definition_brief","definition","zhrnutie","overview","summary"}:
            continue
        value=row.get("value")
        if isinstance(value,str) and re.match(subject+r" "+predicate,_key(value)):
            return asked,resolved
    return None
