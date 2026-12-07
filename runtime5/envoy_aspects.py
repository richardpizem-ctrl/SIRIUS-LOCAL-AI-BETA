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
