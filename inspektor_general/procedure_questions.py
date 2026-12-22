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
_NOSEBLEED_FORMS = {
    "SK": {"krvacanie z nosa", "krvacani z nosa", "silnom krvacani z nosa",
           "silne krvacanie z nosa", "krv z nosa"},
    "EN": {"nosebleed", "a nosebleed", "nosebleeds", "a heavy nosebleed",
           "nasal bleeding", "bleeding from the nose", "bleeding from my nose"},
}
_NOSEBLEED_WHEN = {
    "SK": re.compile(r"co (?:(?:mam|mame|treba) )?robit,? (?:ked|ak) (?:mi |mu |jej )?(?:tecie krv z nosa|krvaca z nosa|krvaca nos|krvacam z nosa)"),
    "EN": re.compile(r"(?:what (?:should (?:i|we|you) |to )?do (?:if|when) (?:my|your|someone's) nose (?:is bleeding|bleeds)|(?:my nose is bleeding|i have a nosebleed)(?:,? what (?:should i|to) do)?)"),
}
_NHS_NOSEBLEED = {
    "origin": "NHS",
    "article_title": "Nosebleed",
    "source_url": "https://www.nhs.uk/conditions/nosebleed/",
}
_NOSEBLEED = {
    "SK": ("Posaď sa a predkloň hlavu. Nezakláňaj ju. Prstami stlač mäkkú časť nosa "
           "tesne nad nosnými dierkami a drž bez púšťania 10 až 15 minút. Dýchaj ústami. "
           "Ak krvácanie po 10 až 15 minútach neprestane, je silné, začalo po údere do hlavy "
           "alebo cítiš slabosť, závrat či máš ťažkosti s dýchaním, vyhľadaj urgentnú zdravotnú pomoc. "
           "Pri silnom krvácaní alebo ťažkostiach s dýchaním volaj miestnu tiesňovú linku."),
    "EN": ("Sit upright and bend forward rather than tipping your head back. Squeeze the soft part of your nose "
           "just above the nostrils, holding it for 10 to 15 minutes without letting go. Breathe through your mouth. "
           "Get urgent medical help if it is still bleeding after 10 to 15 minutes, if bleeding is heavy or followed "
           "a blow to the head, or if you feel weak or dizzy or have trouble breathing. For heavy bleeding or "
           "difficulty breathing, call your local emergency number."),
}
# ERC Guidelines 2025, Adult Basic Life Support, Figure 2 and guidance.
_ERC_BLS = {
    "origin": "European Resuscitation Council",
    "article_title": "ERC Guidelines 2025: Adult Basic Life Support",
    "source_url": "https://www.erc.edu/media/wrhj5sye/gl2025-04-bls-e.pdf#page=4",
}
_CPR_REQUEST = {
    "SK": re.compile(
        r"ako (?:(?:mam|mame|treba) )?(?:(?:resuscitovat|ozivit|ozivovat)"
        r"(?: (?:cloveka|osobu|dospeleho(?: cloveka| muza)?|dospelu osobu|dieta|dojca|babatko|novorodenca))?"
        r"|(?:robit|vykonat|zacat) (?:kpr|resuscitaciu)(?: (?:dospeleho|dietata|dojcata|u dospeleho|u dietata))?"
        r"|pouzit (?:aed|defibrilator)(?: (?:pri kpr|u dospeleho|u dietata))?)"
    ),
    "EN": re.compile(
        r"how (?:to |(?:do|should|can) (?:i|we|you) )"
        r"(?:(?:do|give|perform|start) (?:adult |child |infant )?cpr"
        r"(?: (?:on|for) (?:an? )?(?:adult|person|child|baby|infant|newborn))?"
        r"|resuscitate (?:an? )?(?:adult|person|child|baby|infant|newborn|someone)"
        r"|use (?:an? |the )?(?:aed|defibrillator)"
        r"(?: on (?:an? )?(?:adult|child|baby|infant))?)"
    ),
}
_CPR_FORMS = {
    "SK": {"zastave srdca", "srdcovej zastave", "zastave obehu", "resuscitacii dospeleho"},
    "EN": {"cardiac arrest", "suspected cardiac arrest", "adult cardiac arrest", "adult cpr"},
}
_CPR_SUBJECT = {
    "SK": r"(?:(?:dospely(?: clovek| muz)?|dospela osoba|clovek|osoba|muz|zena|otec|mama|matka|niekto|dieta|dojca|babatko|novorodenec) )?",
    "EN": r"(?:(?:the |an? |my )?(?:adult|person|man|woman|father|mother|dad|mom|child|baby|infant|newborn)|someone|he|she|they) ",
}
_CPR_REPORT = {
    "SK": re.compile(
        _CPR_SUBJECT["SK"]
        + r"(?:nereaguje|je v bezvedomi)(?:,? (?:a|ale)|,)? (?:nedycha(?: normalne)?|len lapa po dychu|dycha normalne)"
        r"(?:(?:,|[.;])? co (?:(?:mam|mame) )?robit)?"
    ),
    "EN": re.compile(
        _CPR_SUBJECT["EN"]
        + r"(?:is |are )?(?:unresponsive|unconscious|not responding)(?:,? (?:and|but)|,)? "
        r"(?:(?:is |are )?(?:not breathing(?: normally)?|only gasping|breathing normally)|(?:isn['’]t|aren['’]t) breathing(?: normally)?)"
        r"(?:(?:,|[.;])? what (?:should i|do i|to) do)?"
    ),
}
_CPR_CHILD = {
    "SK": re.compile(r"\b(?:dieta|dietata|dietati|dojca|dojcata|babatko|babatka|novorodenca|novorodenec)\b"),
    "EN": re.compile(r"\b(?:child|baby|infant|newborn)\b"),
}
_CPR_NORMAL = {
    "SK": re.compile(r"\bdycha normalne\b"),
    "EN": re.compile(r"(?<!not )(?<!n't )(?<!n’t )\bbreathing normally\b"),
}
_CPR_TEXT = {
    "SK": (
        "Ak človek nereaguje, hneď volaj miestnu tiesňovú linku (na Slovensku 155 alebo 112). "
        "Ak je bezpečné pristúpiť, zapni hlasitý odposluch, skontroluj dýchanie a riaď sa pokynmi operátora.\n"
        "Ak dospelý nedýcha normálne alebo len občas lapá po dychu, začni KPR. "
        "Oboma rukami stláčaj stred hrudníka do hĺbky 5 až 6 cm, 100 až 120-krát za minútu. "
        "Po každom stlačení nechaj hrudník úplne uvoľniť. "
        "Ak vieš robiť záchranné vdychy, striedaj 30 stlačení a 2 vdychy; inak stláčaj bez prestávok.\n"
        "Ak je tam niekto ďalší, pošli ho po AED. Hneď ako je AED k dispozícii, zapni ho, "
        "prilož elektródy na holý hrudník podľa obrázka a riaď sa pokynmi prístroja. "
        "Počas analýzy a prípadného výboja sa človeka nikto nesmie dotýkať. "
        "Keď to AED dovolí, hneď pokračuj v KPR podľa pokynov až do prevzatia záchranármi."
    ),
    "EN": (
        "If the person is unresponsive, call your local emergency number now. "
        "If it is safe to approach, put the phone on speaker, check breathing and follow the dispatcher’s instructions.\n"
        "If an adult is not breathing normally or is only gasping, start CPR. "
        "With both hands, push in the centre of the chest, 5 to 6 cm deep, 100 to 120 times a minute. "
        "Let the chest rise fully after each push. If trained in rescue breaths, give 2 breaths after every 30 pushes; "
        "otherwise keep pressing without pausing.\n"
        "Send another person for an AED if possible. Switch it on as soon as it arrives, put the pads on bare skin "
        "as shown and follow the device prompts. Nobody should touch the person while the AED checks the rhythm "
        "or delivers a shock. Resume CPR promptly when the AED allows and follow instructions until responders take over."
    ),
}
_CPR_CALL = {
    "SK": "Ak ide o skutočnú udalosť, volaj hneď miestnu tiesňovú linku (na Slovensku 155 alebo 112). ",
    "EN": "If this is happening now, call your local emergency number immediately. ",
}
_CPR_CHILD_ONLY = {
    "SK": "Povedz operátorovi, že ide o dieťa, a uveď jeho vek. Riaď sa jeho pokynmi na resuscitáciu dieťaťa.",
    "EN": "Tell the dispatcher that this is a child and give their age. Follow the dispatcher’s instructions for paediatric resuscitation.",
}
_CPR_NORMAL_ONLY = {
    "SK": "Ak nereaguje, ale dýcha normálne, nezačínaj stláčanie hrudníka. Sleduj dýchanie a riaď sa pokynmi operátora.",
    "EN": "If they are unresponsive but breathing normally, do not start chest compressions. Monitor breathing and follow the dispatcher’s instructions.",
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



# Explicit emergency intent grammar. A reported emergency or request for
# first aid is different from a definition, a historical event or a metaphor.
_URGENT_PREFIX = {
    "SK": r"(?:prosim,? |pomoc[!,.:]? )?",
    "EN": r"(?:please,? |help[!,.:]? )?",
}
_URGENT_ACTION = {
    "SK": r"(?:co (?:(?:mam|mame|treba) )?robit|ako (?:mam |mame )?(?:postupovat|pomoct|poskytnut prvu pomoc)|(?:aka je )?prva pomoc)",
    "EN": r"(?:what (?:(?:should|can|must) (?:i|we|you) |do (?:i|we|you) |to )?do|how (?:to |(?:should|can|do) (?:i|we|you) )(?:help|respond|act)|first aid)",
}
_URGENT_CONDITIONS = {
    "SK": {
        "heart": r"(?:podozreni na |podozrenie na )?(?:infarkt(?:e|u)?(?: myokardu)?|srdcovy infarkt|srdcovom infarkte)",
        "stroke": r"(?:podozreni na |podozrenie na )?(?:mozgova prihoda|mozgovej prihode|mozgovej prihody|mozgovu prihodu|porazka|porazke|porazku|porazky|cievna mozgova prihoda|cievnej mozgovej prihode|cievnej mozgovej prihody|cievnu mozgovu prihodu|mrtvica|mrtvici|mrtvicu|mrtvice)",
    },
    "EN": {
        "heart": r"(?:an? |the |suspected |a suspected )?(?:heart attack|myocardial infarction)",
        "stroke": r"(?:a |the |suspected |a suspected )?(?:stroke|cerebrovascular accident)",
    },
}
_URGENT_REPORT_SUBJECT = {
    "SK": r"(?:ja |on |ona |otec |mama |matka |dedko |babka |manzel |manzelka |clovek |niekto |pacient |osoba )?",
    "EN": r"(?:i|we|he|she|they|someone|somebody|(?:my |the |a )(?:father|mother|dad|mom|husband|wife|person|patient|friend)) ",
}
_CHILD_SUBJECT = {
    "SK": r"(?:(?:moje|moj|moja|nase|nas|nasa|to|male|toto|jeho|jej) )?(?:dieta|dojca|babatko|novorodenec|syn|dcera|chlapec|dievca|vnuk|vnucka)",
    "EN": r"(?:(?:my|our|the|a|an|this|his|her) )?(?:child|baby|infant|newborn|son|daughter|boy|girl|toddler|grandchild)",
}
_NOT_BREATHING = {
    "SK": r"(?:nedycha(?: normalne)?|prestalo dychat|prestal dychat|prestala dychat|prestava dychat|nemoze dychat|nedokaze dychat|len lapa po dychu)",
    "EN": r"(?:(?:is |are )?(?:not breathing(?: normally)?|only gasping)|(?:isn't|aren't) breathing(?: normally)?|(?:has |have )?stopped breathing|stops breathing|(?:can't|cannot) breathe)",
}
_URGENT_SOURCES = {
    "heart": {"origin": "NHS", "article_title": "Heart attack",
              "source_url": "https://www.nhs.uk/conditions/heart-attack/"},
    "stroke": {"origin": "NHS", "article_title": "Symptoms of a stroke",
               "source_url": "https://www.nhs.uk/conditions/stroke/symptoms/"},
    "child": {"origin": "Resuscitation Council UK",
              "article_title": "Paediatric Life Support (basic and advanced), 2025",
              "source_url": "https://www.resus.org.uk/professional-library/2025-resuscitation-guidelines/paediatric-basic-life-support-guidelines"},
}
_URGENT_CALL = {
    "SK": "Volaj hneď miestnu tiesňovú linku (na Slovensku 155 alebo 112). ",
    "EN": "Call your local emergency number now. ",
}
_URGENT_TEXT = {
    "heart": {
        "SK": ("Pri podozrení na infarkt nech postihnutý odpočíva v pohodlnej polohe. "
               "Nech sám nešoféruje. Sleduj, či reaguje a dýcha, a riaď sa pokynmi operátora. "
               "Ak prestane reagovať a nedýcha normálne, povedz to okamžite operátorovi."),
        "EN": ("For a suspected heart attack, have the person rest comfortably; do not let them drive themselves. "
               "Keep checking responsiveness and breathing and follow the dispatcher's guidance. "
               "If they become unresponsive and stop breathing normally, tell the dispatcher immediately."),
    },
    "stroke": {
        "SK": ("Pri podozrení na mozgovú príhodu nečakaj, ani ak príznaky ustúpia. "
               "Varovné príznaky sú náhla slabosť tváre alebo ruky a ťažkosti s rečou. "
               "Postihnutý nemá sám šoférovať. Riaď sa pokynmi operátora."),
        "EN": ("If a stroke is suspected, do not wait even if the symptoms go away. "
               "Sudden facial weakness, arm weakness or speech problems are warning signs. "
               "Do not drive yourself. Follow the dispatcher's guidance."),
    },
    "child": {
        "SK": ("Ak je bezpečné pristúpiť, skontroluj reakciu dieťaťa. Zapni hlasitý odposluch, "
               "povedz operátorovi vek dieťaťa a že nedýcha normálne. "
               "Ak nereaguje a nedýcha normálne, začni KPR podľa pokynov operátora; "
               "postup pre bábätko a väčšie dieťa sa líši. Nečakaj na internetovú odpoveď."),
        "EN": ("If safe to approach, check the child's responsiveness. Use speakerphone and tell the dispatcher "
               "the child's age and that they are not breathing normally. "
               "If unresponsive and not breathing normally, start CPR as directed by the dispatcher; "
               "technique differs for babies and older children. Do not wait for an internet answer."),
    },
    "unknown": {
        "SK": ("Ak je bezpečné pristúpiť, skontroluj reakciu osoby a zapni hlasitý odposluch. "
               "Povedz operátorovi približný vek a že osoba nedýcha normálne. "
               "Ak nereaguje a nedýcha normálne, začni KPR podľa jeho pokynov."),
        "EN": ("If safe to approach, check responsiveness and put the phone on speaker. "
               "Tell the dispatcher the person's approximate age and that they are not breathing normally. "
               "If unresponsive and not breathing normally, start CPR as directed."),
    },
}
_URGENT_LABEL = {
    "heart": ("podozrenie na infarkt", "suspected heart attack"),
    "stroke": ("podozrenie na mozgovú príhodu", "suspected stroke"),
    "child": ("pomoc dieťaťu", "child emergency"),
    "unknown": ("porucha dýchania", "breathing emergency"),
}


def urgent_reply(normalized, language):
    """Match bounded, normalized emergency reports/procedure requests offline.

    Do not diagnose from a phrase or infer age. Educational and historical
    questions are not treated as an active emergency.
    """
    text = normalized.replace("’", "'")
    text = re.sub(r"^(?:" + _URGENT_PREFIX[language] + ")", "", text)
    action = _URGENT_ACTION[language]
    if language == "SK":
        action_prefix = rf"{action},? (?:pri|v pripade|ked|ak) "
        action_suffix = r"(?:[,.;!]? co (?:(?:mam|mame|treba) )?robit)?"
        report_verb = r"(?:mam|ma|mame|mam asi|ma asi|dostal|dostala|dostavam|asi mam|asi ma|myslim,? ze mam|myslim,? ze ma|mam podozrenie na|ma podozrenie na) "
        report_prefix = _URGENT_REPORT_SUBJECT[language] + report_verb
        child_report = _CHILD_SUBJECT[language] + r" (?:nereaguje(?: a|,)? )?" + _NOT_BREATHING[language]
        child_report += r"(?:,? (?:a|ale) nereaguje)?"
        child_unresponsive = _CHILD_SUBJECT[language] + r" (?:nereaguje|je v bezvedomi|neda sa zobudit|sa neda zobudit)"
        other_report = r"(?:(?:clovek|osoba|niekto|dospely|otec|mama|matka|muz|zena|pacient|on|ona) )?" + _NOT_BREATHING[language]
        normal_child = _CHILD_SUBJECT[language] + r" (?:nereaguje|je v bezvedomi)(?:,? (?:a|ale)|,)? dycha normalne"
    else:
        action_prefix = rf"{action},? (?:about|for|with|to|in case of|in|if|when) "
        action_suffix = r"(?:[,.;!]? what (?:(?:should|can) i|do i|to) do)?"
        report_prefix = _URGENT_REPORT_SUBJECT[language] + r"(?:(?:think (?:i am|i'm|he is|she is|they are) having)|(?:am|is|are) having|(?:have|has)|may be having) "
        child_report = _CHILD_SUBJECT[language] + r" (?:(?:is )?(?:unresponsive|unconscious|not responding)(?:,? and|,)? )?" + _NOT_BREATHING[language]
        child_report += r"(?:,? and (?:is )?(?:unresponsive|unconscious|not responding))?"
        child_unresponsive = _CHILD_SUBJECT[language] + r" (?:(?:is )?(?:unresponsive|unconscious|not responding)|won't wake up|cannot be woken)"
        other_report = _URGENT_REPORT_SUBJECT[language] + _NOT_BREATHING[language]
        normal_child = _CHILD_SUBJECT[language] + r" (?:is )?(?:unresponsive|unconscious|not responding)(?:,? (?:and|but)|,)? (?:is )?breathing normally"

    def matches(pattern):
        return re.fullmatch(rf"(?:{action_prefix})?(?:{pattern}){action_suffix}", text) is not None

    kind = None
    for condition, forms in _URGENT_CONDITIONS[language].items():
        # Bare condition names are knowledge topics, not a medical emergency.
        if (re.fullmatch(rf"{action_prefix}{forms}", text)
                or matches(report_prefix + forms)
                or re.fullmatch(rf"{forms}{action_suffix}", text) and re.search(rf" {action}$", text)):
            kind = condition
            break
    if kind is None and matches(normal_child):
        return {
            "message": _URGENT_CALL[language] + _CPR_NORMAL_ONLY[language] + " " + (
                "Povedz operátorovi vek dieťaťa." if language == "SK" else "Tell the dispatcher the child's age."),
            "entity": _URGENT_LABEL["child"][language == "EN"],
            "response_source": "local_first_aid_reference",
            "article_provenance": dict(_URGENT_SOURCES["child"]),
        }
    if kind is None and matches(child_report):
        kind = "child"
    if kind is None and matches(child_unresponsive):
        return {
            "message": _URGENT_CALL[language] + (
                "Ak je bezpečné pristúpiť, zapni hlasitý odposluch a povedz operátorovi vek dieťaťa a že nereaguje. "
                "Skontroluj dýchanie podľa jeho pokynov. Ak nedýcha normálne, začni KPR podľa pokynov operátora. "
                "Ak dýcha normálne, nezačínaj stláčanie hrudníka."
                if language == "SK" else
                "If safe to approach, use speakerphone and explain the child's age and that they are unresponsive. "
                "Check breathing as the dispatcher directs. If not breathing normally, start CPR as directed. "
                "If breathing normally, do not start chest compressions."),
            "entity": _URGENT_LABEL["child"][language == "EN"],
            "response_source": "local_first_aid_reference",
            "article_provenance": dict(_URGENT_SOURCES["child"]),
        }
    if kind is None and matches(other_report):
        kind = "unknown"
    if kind is None:
        return None
    return {
        "message": _URGENT_CALL[language] + _URGENT_TEXT[kind][language],
        "entity": _URGENT_LABEL[kind][language == "EN"],
        "response_source": "local_first_aid_reference",
        "article_provenance": dict(_ERC_BLS if kind == "unknown" else _URGENT_SOURCES[kind]),
    }


def first_aid_reply(normalized, language):
    """Match an explicit procedure form; only reviewed facts can answer it."""
    if emergency := urgent_reply(normalized, language):
        return emergency
    match = _HEAD[language].fullmatch(normalized)
    cpr_report = _CPR_REPORT[language].fullmatch(normalized)
    if (cpr_report or _CPR_REQUEST[language].fullmatch(normalized)
            or (match and match[1] in _CPR_FORMS[language])):
        if _CPR_CHILD[language].search(normalized):
            return {
                "message": _CPR_CALL[language] + _CPR_CHILD_ONLY[language],
                "entity": "pomoc dieťaťu" if language == "SK" else "child emergency",
                "response_source": "local_first_aid_reference",
                "article_provenance": {
                    "origin": "Resuscitation Council UK",
                    "article_title": "Paediatric Life Support (basic and advanced)",
                    "source_url": "https://www.resus.org.uk/professional-library/2025-resuscitation-guidelines/paediatric-basic-life-support-guidelines",
                },
            }
        response = _CPR_TEXT[language]
        if cpr_report and _CPR_NORMAL[language].search(normalized):
            response = _CPR_CALL[language] + _CPR_NORMAL_ONLY[language]
        return {
            "message": response,
            "entity": "resuscitácia dospelého" if language == "SK" else "adult CPR",
            "response_source": "local_first_aid_reference",
            "article_provenance": dict(_ERC_BLS),
        }
    stop = _BLEEDING_STOP[language].fullmatch(normalized)
    if ((match and match[1] in _NOSEBLEED_FORMS[language])
            or (stop and stop[1] in _NOSEBLEED_FORMS[language])
            or _NOSEBLEED_WHEN[language].fullmatch(normalized)):
        return {
            "message": _NOSEBLEED[language],
            "entity": "krvácanie z nosa" if language == "SK" else "nosebleed",
            "response_source": "local_first_aid_reference",
            "article_provenance": dict(_NHS_NOSEBLEED),
        }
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


_RECIPE_DIRECT = {
    "SK": re.compile(r"(?:recept na|ako (?:mam |mame )?(?:pripravit|uvarit|upiect)) (.{1,80})"),
    "EN": re.compile(r"(?:(?:a |the )?recipe for|how (?:to |(?:do|should|can) (?:i|we|you) )(?:prepare|cook|bake)) (.{1,80})"),
}
_RECIPE_PRONOUNS = {
    "SK": re.compile(r"(?:ako (?:mam |mame )?(?:(?:ho|ju|ich|to) (?:pripravit|uvarit|upiect)|(?:pripravit|uvarit|upiect) (?:ho|ju|ich|to))|recept na to)"),
    "EN": re.compile(r"(?:how (?:to |(?:do|should|can) (?:i|we|you) )(?:prepare|cook|bake) (?:it|that|them)|(?:a |the )?recipe for (?:it|that|them))"),
}


def recipe_subject(text, language):
    """Return a named subject, an empty contextual subject, or no recipe intent."""
    from .controller import normalize
    from .topic_resolution import original_term
    normalized = normalize(text)
    if _RECIPE_PRONOUNS[language].fullmatch(normalized):
        return ""
    if (match := _RECIPE_DIRECT[language].fullmatch(normalized)) and re.fullmatch(
            r"[\w -]+", match[1]):
        return original_term(text, match[1])
    return None


def culinary_subject(graph, subject, language):
    """Distinguish generic preparation from an established food topic."""
    from runtime5.TECHNIC import _attributes
    from .question_answering import normalize
    from .topic_resolution import surface

    requested = normalize(surface(subject, language))
    attrs = [_attributes(row) for name, row in graph.entities.items()
             if normalize(surface(name, language)) == requested]
    if len(attrs) != 1 or attrs[0].get("type") == "alias":
        return False
    if attrs[0].get("recipe_steps"):
        return True
    lead = (r"(?:is|are) (?:a |an )?(?:(?:type|kind) of )?(?:dish|salad|soup)\b" if language == "EN"
            else r"(?:je|su) (?:(?:druh|typ) (?:jedla|pokrmu|salatu|polievky)|jedlo|pokrm|salat|polievka)\b")
    for field in ("zhrnutie", "definition", "definition_brief"):
        value = attrs[0].get(field)
        value = value.get("text") if isinstance(value, dict) else value
        if isinstance(value, str) and re.match(rf"^{re.escape(requested)} {lead}", normalize(value)):
            return True
    return False


def recipe_reply(graph, language, subject, *, culinary=True):
    """Audit explicitly sourced recipe steps, never a definition or an alias."""
    from urllib.parse import urlsplit
    from runtime5.TECHNIC import _attributes
    from .explanation_contract import Evidence, Request, TopicResolution
    from .general import run
    from .topic_resolution import exact, spelling_equivalent, surface

    en = language == "EN"
    if not subject:
        if culinary:
            message = ("Which recipe do you mean? Please name the dish." if en else
                       "Ktorý recept myslíš? Napíš názov jedla.")
        else:
            message = "What would you like to prepare?" if en else "Čo chceš pripraviť?"
        return {"message": message, "status": "NEEDS_CLARIFICATION"}
    requested = surface(subject, language)
    candidates = [name for name, row in graph.entities.items()
                  if _attributes(row).get("type") != "alias"
                  and spelling_equivalent(requested, surface(name, language))]
    direct = [name for name in candidates if exact(name) == requested]
    candidates = direct or candidates
    if len(candidates) > 1:
        return {"message": ("Please specify: " if en else "Spresni n\u00e1zov: ")
                + ", ".join(sorted(candidates)[:8]), "status": "AMBIGUOUS"}
    entity = candidates[0] if candidates else requested
    resolved = TopicResolution(subject, entity, "direct" if exact(entity) == requested else "normalized",
                               "recipe")
    request = Request(language, entity, ("how", "recipe" if culinary else "preparation"), resolved)
    evidence = ()
    attrs = _attributes(graph.entities.get(entity, {}))
    steps = attrs.get("recipe_steps")
    provenance = attrs.get("recipe_steps_provenance")
    if (culinary and isinstance(steps, (tuple, list)) and 1 <= len(steps) <= 24
            and all(isinstance(step, str) and 1 <= len(step.strip()) <= 500
                    and not any(ord(ch) < 32 for ch in step) for step in steps)
            and isinstance(provenance, dict)
            and all(isinstance(provenance.get(k), str) and provenance[k].strip()
                    for k in ("origin", "article_title", "source_url"))):
        try:
            url = urlsplit(provenance["source_url"])
            if url.scheme == "https" and url.hostname and not (url.username or url.password):
                text = "\n".join(f"{i}. {step.strip()}" for i, step in enumerate(steps, 1))
                evidence = (Evidence("E1", language, entity, "attribute", "recipe_steps", text,
                                     tuple((k, provenance[k]) for k in ("origin", "article_title", "source_url"))),)
        except ValueError:
            pass
    lines, trace = run(request, evidence, attribute_keys=("recipe_steps",))
    if trace["verdict"] == "audited":
        message = (f"Recipe for {entity}:\n" if en else f"Recept na {entity}:\n") + "\n".join(lines)
        return {"message": message, "entity": entity, "audit_trace": trace}
    message = (f"I don't have verified preparation steps for '{entity}' in local knowledge."
               if en else f"Pre \u201e{entity}\u201c nem\u00e1m v miestnych znalostiach dolo\u017een\u00fd postup pr\u00edpravy.")
    return {"message": message, "entity": entity, "status": "NOT_FOUND", "audit_trace": trace}
