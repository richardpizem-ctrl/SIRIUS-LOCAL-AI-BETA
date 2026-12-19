"""Read explicitly structured recipe evidence; never infer steps from prose."""
import re
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup
from .envoy_aspects import exact_source

_HEADINGS = {
    "EN": ({"recipe"}, {"ingredients"}, {"directions", "instructions", "method", "preparation"}),
    "SK": ({"recept"}, {"suroviny", "ingrediencie"}, {"postup", "príprava", "postup prípravy"}),
}
_ACTION = {
    "EN": r"(?:add|bake|beat|boil|chill|chop|combine|cook|cool|cut|drain|fold|fry|heat|"
          r"leave|let|mash|mix|peel|place|pour|refrigerate|roast|season|serve|slice|stir|wash|whisk)",
    "SK": r"(?:daj(?:te)?|doch[uú][ťt](?:te)?|nakr[aá]jaj(?:te)?|nechaj(?:te)?|o[cč]isti(?:te)?|"
          r"o[sš][úu]p(?:te)?|ope[cč](?:te)?|osol(?:te)?|pridaj(?:te)?|premie[sš]aj(?:te)?|"
          r"pod[aá]vaj(?:te)?|sce[dď](?:te)?|uvar(?:te)?|upe[cč](?:te)?|umy(?:te)?|vychla[dď](?:te)?|"
          r"zalej(?:te)?|zmie[sš]aj(?:te)?)",
}
_HEAD = tuple(f"h{n}" for n in range(2, 7))


def recipe_source(source, entity, language):
    if not exact_source(source, entity, language):
        return False
    parts = urlsplit(source["source_url"])
    if parts.path == "/w/index.php":
        return not parts.fragment and re.fullmatch(r"curid=[1-9][0-9]*", parts.query) is not None
    title = unquote(parts.path[len("/wiki/"):]).replace("_", " ")
    return not parts.query and not parts.fragment and title.casefold() == entity.casefold()


def recipe_from_extract(html, language):
    """Require one labelled Recipe section with ingredients and ordered steps."""
    if language not in _HEADINGS or not isinstance(html, str) or not 1 <= len(html) <= 150_000:
        return None
    # Do not let the HTML parser silently repair a truncated ingredient or
    # directions list and turn an incomplete extract into a recipe.
    for tag in ("ul", "ol"):
        if len(re.findall(rf"<{tag}\b[^>]*>", html, re.I)) != len(re.findall(rf"</{tag}\s*>", html, re.I)):
            return None
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.select("sup, .mw-editsection"):
        tag.decompose()
    heads = soup.find_all(_HEAD)
    names = [_name(h) for h in heads]
    recipe_titles, ingredients_titles, step_titles = _HEADINGS[language]
    candidates = [i for i, name in enumerate(names) if name in recipe_titles]
    if len(candidates) != 1:
        return None
    start = candidates[0]
    level = int(heads[start].name[1])
    end = next((i for i in range(start + 1, len(heads)) if int(heads[i].name[1]) <= level), len(heads))
    ingredient_slots = [i for i in range(start + 1, end) if names[i] in ingredients_titles]
    step_slots = [i for i in range(start + 1, end) if names[i] in step_titles]
    if len(ingredient_slots) != 1 or len(step_slots) != 1 or ingredient_slots[0] >= step_slots[0]:
        return None
    ingredients = _list_after(heads[ingredient_slots[0]], "ul")
    steps = _list_after(heads[step_slots[0]], "ol")
    if ingredients is None or steps is None or not 2 <= len(steps) <= 12:
        return None
    if not all(re.match(_ACTION[language] + r"\b", step, re.I) and step.endswith(".") for step in steps):
        return None
    return {"ingredients": ingredients, "steps": steps}


def _name(tag):
    return " ".join(tag.get_text(" ", strip=True).casefold().split()).rstrip(":")


def _list_after(heading, name):
    anchor = heading.parent if "mw-heading" in heading.parent.get("class", []) else heading
    node = anchor.find_next_sibling()
    if node is None or node.name != name:
        return None
    entries = node.find_all("li", recursive=False)
    if not 1 <= len(entries) <= 16 or len(node.find_all("li")) != len(entries):
        return None
    text = [" ".join(item.get_text(" ", strip=True).split()) for item in entries]
    if any(not entry or len(entry) > 280 or re.search(r"\.{2,}|…|\[(?:citation needed|doplniť)\]", entry, re.I)
           for entry in text):
        return None
    return text
