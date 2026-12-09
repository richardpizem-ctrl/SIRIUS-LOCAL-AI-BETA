"""Read-only procedures; never turn a question into a legacy action or web search."""
import re

_HEAD = {
    "SK": re.compile(r"(?:co (?:(?:mam|mame|treba) )?robit pri|ako postupovat pri|(?:aka je )?prva pomoc pri) ([^!?]+)"),
    "EN": re.compile(r"(?:what (?:should (?:i|we|you) |to )?do (?:about|for|with|in case of)|first aid for|what (?:should i|to) do if (?:i|someone) (?:have|has)) ([^!?]+)"),
}
_FROSTBITE_FORMS = {
    "SK": {"omrzline", "omrzlinach", "omrzlina", "omrzliny"},
    "EN": {"frostbite", "suspected frostbite"},
}
# Paraphrase of NHS "Frostbite", including steps while awaiting help.
_NHS = {
    "origin": "NHS",
    "article_title": "Frostbite",
    "source_url": "https://www.nhs.uk/conditions/frostbite/",
}
_FROSTBITE = {
    "SK": ("Pri podozrení na omrzliny vyhľadaj zdravotnú pomoc. "
           "Presuň sa do závetria alebo dovnútra a prikry sa suchou dekou. "
           "Postihnuté miesto netri a nezohrievaj ho pri radiátore ani inom priamom zdroji tepla. "
           "Pri tvrdej zamrznutej koži, pľuzgieroch, opuchu so stratou citu alebo príznakoch "
           "podchladenia (napr. zmätenosť alebo spomalené dýchanie) volaj miestnu tiesňovú linku."),
    "EN": ("Get medical help if you suspect frostbite. Move indoors or into shelter and wrap up in a dry blanket. "
           "Avoid rubbing the skin or warming it against a radiator or another direct heat source. "
           "Call your local emergency number for hard frozen skin, blisters, swelling with loss of feeling, "
           "or signs of hypothermia such as confusion or slow breathing."),
}


def first_aid_reply(normalized, language):
    """Match an explicit procedure form; only reviewed facts can answer it."""
    if not (match := _HEAD[language].fullmatch(normalized)):
        return None
    if match[1] not in _FROSTBITE_FORMS[language]:
        return {
            "message": ("I don't have verified guidance for that procedure." if language == "EN" else
                        "Na tento postup nemám overený podklad."),
            "status": "NOT_FOUND",
        }
    return {
        "message": _FROSTBITE[language],
        "entity": "frostbite" if language == "EN" else "omrzlina",
        "response_source": "local_first_aid_reference",
        "article_provenance": dict(_NHS),
    }
