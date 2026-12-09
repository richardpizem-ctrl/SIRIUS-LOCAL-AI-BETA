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
_BLEEDING_FORMS = {
    "SK": {"krvacanie", "krvacani", "krvacani z rany", "krvacanie z rany",
           "silne krvacanie", "silnom krvacani", "silnom krvacani z rany",
           "masivnom krvacani", "masivne krvacanie", "krvacajucej rane"},
    "EN": {"bleeding", "severe bleeding", "heavy bleeding", "bleeding from a wound",
           "severe bleeding from a wound", "a bleeding wound", "external bleeding"},
}
_BLEEDING_STOP = {
    "SK": re.compile(r"ako (?:mam |mame )?zastavit (.+)"),
    "EN": re.compile(r"how (?:to |do (?:i|we|you) )stop (.+)"),
}
# American Red Cross, with the emergency number localized by the reader.
_RED_CROSS = {
    "origin": "American Red Cross",
    "article_title": "Life-Threatening External Bleeding",
    "source_url": "https://www.redcross.org/take-a-class/resources/learn-first-aid/bleeding-life-threatening-external",
}
_BLEEDING = {
    "SK": ("Pri silnom krvácaní z rany alebo ak sa krvácanie nedá zastaviť, "
           "hneď volaj miestnu tiesňovú linku a riaď sa pokynmi operátora. "
           "Na krvácajúcu ranu pevne a nepretržite tlač čistou látkou alebo gázou. "
           "Ak je v rane zapichnutý predmet, nevyťahuj ho a tlač po jeho stranách, nie naň."),
    "EN": ("For heavy wound bleeding or bleeding that won't stop, call your local emergency number now "
           "and follow the dispatcher's instructions. Use a clean cloth or gauze to press firmly and steadily "
           "on the bleeding wound. If an object is stuck in the wound, leave it in place and press around it."),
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
    match = _HEAD[language].fullmatch(normalized)
    stop = _BLEEDING_STOP[language].fullmatch(normalized)
    if ((match and match[1] in _BLEEDING_FORMS[language])
            or (stop and stop[1] in _BLEEDING_FORMS[language])):
        return {
            "message": _BLEEDING[language],
            "entity": "krvácanie z rany" if language == "SK" else "wound bleeding",
            "response_source": "local_first_aid_reference",
            "article_provenance": dict(_RED_CROSS),
        }
    other_bleeding = bool(stop and re.search(
        r"\b(?:krvacanie|bleeding|nosebleed)\b", stop[1]))
    if not match and not other_bleeding:
        return None
    if not match or match[1] not in _FROSTBITE_FORMS[language]:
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
