"""Conservative extraction for a known topic and a specific requested aspect."""
import re
from urllib.parse import urlsplit

from .envoy_normalizer_5 import article_lead, complete_article_excerpt

ASPECTS = {
    ("what", "use"): ("use", "použitie", "use"),
    ("what", "ingredients"): ("composition", "zloženie", "composition"),
    ("what", "definition"): ("definition", "definíciu", "a definition"),
    ("how", "operation"): ("operation", "mechanizmus fungovania", "how it works"),
    ("how", "formation"): ("formation_process", "priebeh vzniku", "how it forms"),
}
PATTERNS = {
    "use": (r"(?:sa používa(?:jú)?|sa využíva(?:jú)?|slúži(?:a)?|je (?:zariadenie|prístroj|nástroj))(?: naj\u010dastej\u0161ie| zvy\u010dajne| be\u017ene)? na",
            r"(?:is|are) (?:(?:a|an) (?:device|instrument|tool) )?(?:(?:typically|commonly|usually) )?(?:used|employed) (?:for|to|in)"),
    "composition": (r"(?:sa skladá z|sa skladajú z|pozostáva z|pozostávajú z|obsahuje|obsahujú)",
                    r"(?:consists? of|contains?|(?:is|are) composed of)"),
    "operation": (r"(?:funguje|fungujú|pracuje|pracujú) (?:pomocou|na princípe|tak, že)", r"(?:works?|operates?) by"),
    "formation_process": (r"(?:vzniká|vznikajú) (?:procesom|keď|pri|v dôsledku)",
                          r"(?:forms?|(?:is|are) formed) (?:by|through|when)"),
}


COUNT_FIELDS = {
    "leg_count": (r"(?:kráčavých )?nôh|nohy", r"(?:walking )?legs?"),
    "wheel_count": (r"kolies|kolesá", r"wheels?"),
    "seat_count": (r"sedadiel|sedadlá", r"seats?"),
}
_NUMBERS = {
    "SK": {"nula": 0, "jednu": 1, "dve": 2, "tri": 3, "štyri": 4, "päť": 5, "šesť": 6,
           "sedem": 7, "osem": 8, "deväť": 9, "desať": 10, "jedenásť": 11, "dvanásť": 12},
    "EN": dict(zip("zero one two three four five six seven eight nine ten eleven twelve".split(), range(13))),
}


def count_evidence(title, article, aspect, language):
    """Match complete, unqualified count sentences about exactly the article subject."""
    if aspect not in COUNT_FIELDS or not isinstance(article, str) or not suitable_topic(title):
        return None
    en = language == "EN"
    numbers = _NUMBERS[language]
    subject = re.sub(r"\s+\([^()]+\)$", "", title)
    subject = re.escape(subject)
    if en:
        plural = "" if subject.casefold().endswith("s") else "s?"
        subject = r"(?:(?:a|an|the) )?" + subject + plural
    noun = COUNT_FIELDS[aspect][int(en)]
    quantity = r"(?P<count>0|[1-9][0-9]{0,5}|" + "|".join(numbers) + ")"
    pair = r"(?P<pair> pairs? of)" if en else r"(?P<pair> pár(?:y|ov)?)"
    verb = r"(?:has|have)" if en else r"(?:má|majú)"
    pattern = re.compile(rf"{subject} {verb} {quantity}{pair}? (?:{noun})\.", re.I)
    found = {}
    for paragraph in article[:50000].splitlines():
        line = " ".join(paragraph.split())
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            match = pattern.fullmatch(sentence)
            if match:
                value = match["count"].casefold()
                count = int(value) if value.isascii() and value.isdigit() else numbers[value]
                total = count * (2 if match["pair"] else 1)
                found.setdefault(total, (sentence, count if match["pair"] else None))
    if len(found) != 1:
        return None
    value, (sentence, pairs) = next(iter(found.items()))
    return {"value": value, "sentence": sentence, "pairs": pairs}


def suitable_topic(entity):
    return isinstance(entity, str) and bool(re.fullmatch(r"[\w][\w ()’'\-]{0,119}", entity))


def aspect_excerpt(title, article, aspect, language):
    if not isinstance(article, str):
        return ""
    if aspect == "definition":
        return complete_article_excerpt(article_lead(article[:50000]))
    en = language == "EN"
    if aspect not in PATTERNS:
        return ""
    subject = re.escape(title)
    if en:
        subject = r"(?:(?:a|an|the) )?" + subject + "s?"
    predicate = PATTERNS[aspect][int(en)]
    # Only use a complete, explicitly topic-bound sentence. Similar titles,
    # section labels alone and references like "it" do not establish evidence.
    for paragraph in article[:50000].splitlines():
        line = " ".join(paragraph.split())
        start = 0
        for match in re.finditer(r"[.!?]+(?=\s|$)", line):
            end = match.end()
            sentence = line[start:end].strip()
            if len(sentence) > 450:
                start = end
                continue
            if complete_article_excerpt(sentence) != sentence:
                # Not a real boundary, e.g. "resp." inside a sentence.
                continue
            start = end
            if len(sentence) < 20 or not sentence.endswith("."):
                continue
            explicit_use = en and aspect == "use" and re.match(
                rf"^applications? of {subject}\s+(?:include|includes)\s+\S", sentence, re.I)
            if not explicit_use and not re.match(rf"^{subject}\s+{predicate}\s+\S", sentence, re.I):
                continue
            if not re.search(r"\b(?:not|never|may|might|nikdy|nepoužíva|nefunguje|môže)\b", sentence, re.I):
                return sentence
    return ""


def exact_source(source, entity, language):
    if not isinstance(source, dict) or not isinstance(source.get("article_title"), str):
        return False
    if source["article_title"].casefold() != entity.casefold():
        return False
    try:
        parts = urlsplit(source.get("source_url", ""))
        return (parts.scheme == "https" and parts.netloc == f"{language.lower()}.wikipedia.org"
                and (parts.path.startswith("/wiki/") or parts.path == "/w/index.php"))
    except (TypeError, ValueError):
        return False
