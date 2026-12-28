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


def competing_titles(original,titles):
    """Exact stem, distinct explicitly named senses; no result ranking."""
    base=_key(original)
    if not base or "(" in base or not isinstance(titles,list):return []
    options=[]; seen=set()
    for title in titles:
        if not suitable_topic(title):continue
        label=_key(title)
        if label in seen:continue
        if label==base or re.fullmatch(re.escape(base)+r" \([^()]+\)",label):
            seen.add(label);options.append({"title":title,"kind":""})
    return options[:6] if len(options)>=2 else []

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
            options.append({"title": title, "kind": kind})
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
    rows = []
    for idx, row in enumerate(options, 1):
        labels = LABELS.get(row["kind"])
        label = f"{labels[int(en)].capitalize()} · " if labels else ""
        rows.append(f"{idx}. {label}{row['title']}")
    return "\n".join([heading, *rows])


def prompt_lookup(topic, row, language):
    labels = LABELS.get(row["kind"])
    en = language == "EN"
    meaning = f"{labels[int(en)]} – {topic}" if labels else topic
    return (f"Search Wikipedia via Envoy for '{meaning}' in ‘{row['title']}’? [YES/NO]"
            if en else f"Dohľadať cez Envoy „{meaning}“ v článku „{row['title']}“? [ÁNO/NIE]")
