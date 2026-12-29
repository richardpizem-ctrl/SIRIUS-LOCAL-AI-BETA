"""Local, bilingual self-description. This is not a knowledge or tool lookup."""
import re
import unicodedata

PROFILE = {
    "code": (
        "V tejto BETE si nedokážem samostatne meniť vlastný zdrojový kód ani sa sám preprogramovať. "
        "Podporované nástroje a konkrétne príkazy podliehajú príslušným oprávneniam; otázka nie je súhlas s akciou.",
        "In this BETA I cannot autonomously modify my own source code or reprogram myself. "
        "Supported tools and explicit commands remain subject to their permissions; a question is not approval for an action.",
    ),
    "mail": (
        "V tejto BETE nemám pripojený e-mailový modul na čítanie, vyhľadávanie alebo odosielanie správ. "
        "Práca so schránkou je samostatný plánovaný projekt; nepokúšam sa do nej pripojiť.",
        "This BETA has no connected email module for reading, searching or sending messages. "
        "Mailbox integration is a separate planned project; I do not attempt to connect to it.",
    ),
    "identity": (
        "Som SIRIUS LOCAL AI BETA, lokálny znalostný a nástrojový asistent. "
        "Pracujem so znalostným grafom, pravidlami a podporovanými funkciami.",
        "I am SIRIUS LOCAL AI BETA, a local knowledge and tool assistant. "
        "I work with a knowledge graph, rules, and supported functions.",
    ),
    "abilities": (
        "Viem odpovedať z uložených poznatkov, porovnávať pojmy a nadviazať na tému. "
        "Podporujem slovenčinu, angličtinu a vybrané nástroje. "
        "Samostatné programovanie ani všeobecné porozumenie ako veľký jazykový model nemám.",
        "I can answer from stored knowledge, compare terms, and follow up on a topic. "
        "I support Slovak, English, and selected tools. "
        "I do not have general language-model understanding or autonomous programming.",
    ),
    "language": (
        "Spracúvam podporované otázky v slovenčine aj angličtine. Rozpoznávam niektoré "
        "skloňované tvary a pri nadväzujúcej otázke viem použiť tému z rozhovoru. "
        "Keď formuláciu neviem spoľahlivo priradiť, potrebujem spresnenie.",
        "I handle supported questions in Slovak and English. I recognize some inflected "
        "forms and can use the current topic for follow-ups. "
        "If I cannot interpret the wording reliably, I need clarification.",
    ),
    "operation": (
        "Otázku spracujem lokálne. Inšpektor rozpoznáva jej zámer, Analytik vyberá podklady "
        "a Audítor pri odpovediach s podkladmi kontroluje, či z nich tvrdenie vyplýva. "
        "Podklad nie je nezávislé overenie pravdivosti.",
        "I process the question locally. The Inspector identifies the intent, the Analyst "
        "selects evidence, and the Auditor checks whether grounded claims follow from it. "
        "Supporting evidence is not independent verification.",
    ),
    "memory": (
        "Pri nadväzujúcej otázke si v tejto relácii držím tému. Trvalé poznatky čítam "
        "z lokálneho slovenského alebo anglického grafu. Z toho nevyplýva, že si pamätám celý rozhovor.",
        "I keep the current topic for follow-ups in this session. I read lasting knowledge "
        "from the local Slovak or English graph. That does not mean I remember the whole conversation.",
    ),
    "learning": (
        "Professor môže navrhovať podložené vzťahy. Pri podporovanom učení od používateľa "
        "alebo vyhľadávaní cez Envoy si pýtam potvrdenie, keď je potrebné. Nie každá veta končí v grafe.",
        "Professor can propose supported relationships. For supported learning from the user "
        "or Envoy lookup, I request confirmation when required. Not every sentence is stored.",
    ),
    "network": (
        "Bežné odpovede z lokálnych poznatkov fungujú bez internetu. "
        "Voliteľné vyhľadávanie cez Envoy sa spustí len po schválení príslušnej požiadavky.",
        "Answers backed by local knowledge work offline. Optional Envoy lookup runs "
        "only after approval of the specific request.",
    ),
    "evidence_limits": (
        "Bez použiteľných podkladov neviem spoľahlivo potvrdiť fakt. "
        "Najprv hľadám v lokálnych poznatkoch; chýbajúci alebo rozporný podklad priznám. "
        "Ak je vhodné dohľadanie cez Envoy, vyžiadam si schválenie konkrétnej požiadavky.",
        "Without usable evidence I cannot reliably confirm a fact. "
        "I look in local knowledge first and report missing or conflicting evidence. "
        "When an Envoy lookup is appropriate, I request approval of the specific request.",
    ),
    "comparison_method": (
        "Viem porovnávať pojmy podľa spoločných, doložených vlastností. "
        "Bez podkladov o konkrétnych pojmoch ich neviem spoľahlivo porovnať; "
        "môžem uviesť iba doloženú časť alebo priznať, čo chýba. "
        "Napíš dva konkrétne názvy alebo poskytni údaje na porovnanie. "
        "Internetové dohľadanie cez Envoy je možné iba po samostatnom schválení.",
        "I can compare concepts using shared, documented properties. "
        "Without evidence about the specific topics I cannot reliably compare them; "
        "I can report only supported parts or identify what is missing. "
        "Name two specific topics or provide data for comparison. "
        "Online lookup through Envoy requires separate approval.",
    ),
    "comparison": (
        "Môžeš ma prirovnať k lokálnemu znalostnému a nástrojovému asistentovi. "
        "Používam graf a pravidlá, nie veľký jazykový model na voľnú konverzáciu.",
        "You can compare me to a local knowledge and tool assistant. "
        "I use a graph and rules, not a large language model for open conversation.",
    ),
}
CLARIFY = (
    "Pýtaš sa na mňa, ale tejto formulácii ešte nerozumiem. "
    "Myslíš moje schopnosti, jazyky, spôsob fungovania, pamäť alebo porovnanie s iným asistentom?",
    "You are asking about me, but I do not understand this wording yet. "
    "Do you mean my abilities, languages, operation, memory, or comparison with another assistant?",
)
OPTIONS = {
    "SK": {
        "abilities": r"(?:tvoje |moje )?(?:schopnosti|moznosti|co dokazes)",
        "language": r"(?:tvoje |moje )?(?:jazykove schopnosti|lingvisticke schopnosti|jazyky|slovencina a anglictina)",
        "operation": r"(?:tvoj |moj )?(?:sposob fungovania|fungovanie|ako fungujes)",
        "memory": r"(?:tvoja |moja )?(?:pamat|co si pamatas)",
        "comparison": r"(?:tvoje |moje )?(?:porovnanie(?: s inym asistentom)?|prirovnanie)",
    },
    "EN": {
        "abilities": r"(?:your |my )?(?:abilities|skills|capabilities|what you can do)",
        "language": r"(?:your |my )?(?:languages|language skills|linguistic abilities|linguistic capabilities)",
        "operation": r"(?:your |my )?(?:operation|how you work)",
        "memory": r"(?:your |my )?(?:memory|what you remember)",
        "comparison": r"(?:your |my )?(?:comparison(?: with another assistant)?)",
    },
}

QUESTION = {
    "SK": r"^(?:co|kto|ako|ake|aka|aky|ktore|ktory|ktora|preco|kde|kedy|kolko|k comu|ku comu|comu|s cim|cim|z coho|odkial|si|mas|vies|mozes|mohol|vedel|fungujes|rozumies|pouzivas|dokazes|pamatas|ucis|porovnaj|povedz|ovladas|hovoris|rozpravas|podporujes|vedel)\b",
    "EN": r"^(?:what|which|who|how|why|where|when|are|is|do|does|did|can|could|will|would|tell|compare)\b",
}
ADDRESS = {
    "SK": r"\b(?:ta|teba|ty|ti|tvoj(?:a|e|u|ej|om|ou|ich|imi)?|tebe|o sebe|mas|podporujes|dokazes|fungujes|rozumies|pouzivas|pamatas|ucis|vies|odpovedas|spracujes|ovladas|hovoris|rozpravas)\b|^(?:co|kto) (?:vlastne )?si\b|^(?:si|mas)\s+\S",
    "EN": r"\b(?:you|your|yours|yourself)\b",
}
TOPICS = {
    "SK": (
        ("language", r"\b(?:lingvist\w*|jazyk\w*|slovensk\w*|slovencin\w*|anglick\w*|anglictin\w*|gramatik\w*|rozumies mi|diakritik\w*|preklep\w*|hovoris|rozpravas)\b"),
        ("comparison", r"\b(?:porov\w*|prirovn\w*|podobas|llm|jazykovy model|chatgpt|codex)\b"),
        ("network", r"\b(?:internet\w*|offline|online|siet\w*|envoy)\b"),
        ("learning", r"\b(?:ucis|uci|ucenie|naucis|professor)\b"),
        ("memory", r"\b(?:pamat\w*|zapam\w*|kontext\w*|uklad\w*)\b"),
        ("operation", r"\b(?:fungujes|fungovanie|odpovedas|spracujes|odvodz\w*|uvazujes|rozmyslas|mechanizm\w*|audit\w*|architektur\w*)\b"),
        ("abilities", r"\b(?:schopnost\w*|moznost\w*|dokazes|robit|zvlad\w*|nevies|obmedzen\w*|podporu\w*|ovladas|uloha|ulohou|poslanie|ucel)\b"),
    ),
    "EN": (
        ("language", r"\b(?:linguistic\w*|language\w*|slovak|english|grammar|typos?|inflections?|speak)\b"),
        ("comparison", r"\b(?:compar\w*|similar|llm|large language model|chatgpt|codex)\b"),
        ("network", r"\b(?:internet|offline|online|network|envoy)\b"),
        ("learning", r"\b(?:learn\w*|professor)\b"),
        ("memory", r"\b(?:memory|remember\w*|context|store\w*)\b"),
        ("operation", r"\b(?:work|operate|operation|reason\w*|audit\w*|architecture)\b"),
        ("abilities", r"\b(?:abilities|skills|capabilit\w*|limits?|limitations?|what can you do|what do you do|what can sirius do|role|purpose|job)\b"),
    ),
}


# A greeting/vocative is not a knowledge entity. Keep the remaining clause
# in its original spelling, and never turn a greeting into an approval.
_GREETING = {
    "SK": r"ahoj|čau|cau|dobrý deň|dobry den|dobré ráno|dobre rano|dobrý večer|dobry vecer|zdravím|zdravim",
    "EN": r"hello|hi|hey|good morning|good afternoon|good evening",
}
_WELLBEING = {
    "SK": r"(?:ako sa (?:dnes )?(?:máš|mas)|ako sa ti (?:dnes )?(?:darí|dari))(?: dnes)?",
    "EN": r"(?:how are you|how are you doing|how's it going|how is it going)(?: today)?",
}

# Recognize only a bounded vocabulary of courtesy phrases, not arbitrary
# strings containing "thanks". Normalize for matching, retain the original
# spelling of any separated factual question.
_COURTESY = {
    "SK": {
        "dakujem": r"(?:(?:velmi )?pekne dakujem|(?:dakujem|vdaka|dik|diky)(?: (?:ti|vam))?(?: (?:velmi pekne|pekne|velmi|moc|srdecne))?)(?: za (?:(?:tvoju|vasu|tu|to) )?(?:pomoc|odpoved|vysvetlenie|radu|informacie|cas|podporu|spolupracu))?(?:,? (?:to je vsetko|staci))?",
        "dovidenia": r"(?:dovidenia|do videnia|dobru noc|maj sa(?: pekne)?|pekny den|prijemny vecer)",
    },
    "EN": {
        "dakujem": r"(?:many thanks|(?:thanks|thank you|thx)(?: (?:very much|so much|a lot|kindly|indeed))?)(?: for (?:(?:your|the) )?(?:help|answer|explanation|advice|information|time|support|explaining))?(?:,? (?:that's all|that is all))?",
        "dovidenia": r"(?:bye|goodbye|good night|see you(?: later| tomorrow)?|take care|have a nice day)",
    },
}

def _courtesy_surface(text):
    folded = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    return " ".join("".join(c for c in folded if not unicodedata.combining(c)).split()).rstrip("?! .")

def _courtesy_label(text, language):
    norm = _courtesy_surface(text)
    norm = re.sub(r"^sirius(?: local ai(?: beta)?)?[:,]\s*", "", norm)
    norm = re.sub(r",?\s+sirius(?: local ai(?: beta)?)?$", "", norm)
    for label, pattern in _COURTESY[language].items():
        if re.fullmatch(pattern, norm):
            return label
    return None

def split_courtesy(text, language):
    """Recognize a whole courtesy turn or an explicitly separated clause.

    A prefix alone is never permission. The caller must independently
    recognize a read-only question in the remaining original text.
    """
    raw = text.strip()
    if label := _courtesy_label(raw, language):
        return label, ""
    for sep in re.finditer(r"[,!.?]+[ \t]*", raw):
        if label := _courtesy_label(raw[:sep.start()], language):
            body = raw[sep.end():].strip()
            body = re.sub(r"^(?:and)\s+" if language == "EN" else r"^a\s+", "", body, count=1, flags=re.I)
            return label, body
    return None

def split_greeting(text, language):
    """Return (greeting, remaining clause), or None. No fuzzy aliases."""
    standalone = re.sub(r"^sirius(?: local ai(?: beta)?)?\s*[:,]\s*", "", text.strip(), count=1, flags=re.I)
    if re.fullmatch(_WELLBEING[language], standalone.rstrip("?!. "), re.I):
        return "wellbeing", ""
    match = re.match(rf"^({_GREETING[language]})(?=$|[\s,!.?])", text.strip(), re.I)
    if not match:
        return None
    rest = text.strip()[match.end():].lstrip(" ,!.?")
    rest = re.sub(r"^sirius(?: local ai(?: beta)?)?(?=$|[\s,!.?])", "", rest, count=1, flags=re.I)
    rest = rest.lstrip(" ,!.?")
    greeting = match[1].casefold()
    if not rest:
        return greeting, ""
    if re.fullmatch(_WELLBEING[language], rest.rstrip("?!. "), re.I):
        return "wellbeing", ""
    return greeting, rest

# Only direct questions about the product's own abilities enter this
# capability boundary. Domain questions mentioning code or email do not.
_CAPABILITY_HEAD = {
    "SK": r"^(?:(?:ty )?(?:mozes|vies|dokazes|vedel by si|mohol by si)|(?:je mozne|da sa) aby si|(?:mas|podporujes)|co (?:vies|dokazes|mozes)|ake (?:mas|su tvoje) moznosti)\b",
    "EN": r"^(?:(?:can|could|do|would|will|are) you|what (?:can|do|could) you|(?:can|does|could) sirius(?: local ai(?: beta)?)?)\b",
}

# A true capability question is not a request to compare SIRIUS itself with
# other products. Match the second-person predicate or explicitly named SIRIUS.
_COMPARISON_METHOD = {
    "SK": r"^(?:(?:co )?(?:(?:ty )?(?:vies|mozes|dokazes|vedel by si|mohol by si)|(?:vie|moze|dokaze) sirius(?: local ai(?: beta)?)?)(?: (?:mi|prosim(?: ta)?))* (?:porovnat|porovnavat|zistit rozdiel)\b|ako (?:(?:ty )?porovnavas|porovnava sirius(?: local ai(?: beta)?)?)\b)",
    "EN": r"^(?:(?:what )?(?:(?:can|could|would) (?:you|sirius(?: local ai(?: beta)?)?)|are you able to|is sirius(?: local ai(?: beta)?)? able to)(?: please)* (?:compare|find the difference)\b|how (?:do you|does sirius(?: local ai(?: beta)?)?) compare\b)",
}
_SELF_COMPARE = {
    "SK": r"\b(?:porovnat sa|porovnavat sa|sa porovnat|sa porovnavat|seba|sameho seba|sam seba|teba|tebou)\b",
    "EN": r"\b(?:yourself|your own capabilities)\b",
}

def comparison_capability(norm, language):
    from .comparison_questions import modal_comparison
    if not re.match(_COMPARISON_METHOD[language], norm):
        return None
    if modal_comparison(norm, language):
        return None  # The complete comparison goes to the existing audited route.
    return "comparison" if re.search(_SELF_COMPARE[language], norm) else "comparison_method"


def explicit_capability(norm, language):
    norm = re.sub(r"^(?:sirius(?: local ai(?: beta)?)?)[,:]\s*|^(?:prosim(?: ta)?|please)[, ]+", "", norm)
    if topic := comparison_capability(norm, language):
        return topic
    # Evidence limits and generic search capabilities: never reinterpret
    # a request about a named subject as product self-description.
    if language == "SK":
        if re.fullmatch(r"(?:vies|mozes|dokazes) (?:mi )?(?:odpovedat|odpovedat na otazky|potvrdit fakty) (?:aj )?bez (?:podkladov|zdrojov|dokazov|informacii)", norm):
            return "evidence_limits"
        if re.fullmatch(r"(?:vies|mozes|dokazes) (?:mi )?(?:vyhladat|dohladat|najst|hladat) (?:informacie|poznatky|zdroje)", norm):
            return "network"
    else:
        if re.fullmatch(r"(?:can|could) you (?:answer(?: questions)?|confirm facts) (?:even )?without (?:evidence|sources|information|data)", norm):
            return "evidence_limits"
        if re.fullmatch(r"(?:can|could) you (?:find|look up|search for) (?:information|knowledge|sources)", norm):
            return "network"
    if not re.match(_CAPABILITY_HEAD[language], norm):
        return None
    # A polite request for factual information is not a capability question.
    overview = (r"^co vies(?: povedat)? o\b|\bpovedat mi o\b|\bmi povedat o\b" if language == "SK"
                else r"^what (?:do you know|can you tell me) about\b|\btell me about\b")
    if re.search(overview, norm):
        return None
    if re.search(r"\b(?:povedat|vysvetlit)\s+(?:mi\s+)?(?:co|ako|preco|kto|aky|ake)|\b(?:tell me|explain)\s+(?:what|how|why|who|which)", norm):
        return None
    mail = (r"\b(?:e-?mail\w*|mail\w*|posta|postou|postu|schrank\w*)\b" if language == "SK"
            else r"\b(?:e-?mails?|mailbox(?:es)?|inbox(?:es)?|mail)\b")
    code = (r"\b(?:vlastn\w*|svoj\w*)\s+(?:zdrojov\w*\s+)?kod\w*\b|\b(?:preprogramovat|aktualizovat|opravit)\s+(?:sa|seba)\b|\bsa (?:sam )?(?:preprogramovat|aktualizovat|opravit)\b" if language == "SK"
            else r"\b(?:your (?:own )?(?:source )?code|(?:modify|update|rewrite|repair|reprogram|patch|fix) yourself|self-modif\w*)\b")
    if re.search(mail, norm):
        return "mail"
    if re.search(code, norm):
        return "code"
    return None


def classify(norm, language, pending=False, raw=""):
    """Return a known local topic, a safe clarification, cancellation, or no match."""
    norm = norm.replace("’", "'")
    norm = re.sub(r"^(?:sirius(?: local ai(?: beta)?)?)[,:]\s*", "", norm)
    norm = re.sub(r"^(?:prosim(?: ta)?[, ]+|please[, ]+)", "", norm)
    choice = re.sub(r"^(?:ano|yes|jasne|sure)[, ]+", "", norm)
    possessive = r"^tvoj(?:a|e)?\b" if language == "SK" else r"^your\b"
    if pending or re.match(possessive, choice):
        for topic, pattern in OPTIONS[language].items():
            if re.fullmatch(pattern, choice):
                return topic
    if pending and norm in ({"ano", "jasne", "ok"} if language == "SK" else {"yes", "sure", "ok"}):
        return "clarify"
    if pending and norm == ("nie" if language == "SK" else "no"):
        return "cancel"
    if norm in {"inspektor", "inspektor general"}:
        return "abilities"

    if norm in {"si", "mas"}:
        return None
    # Ignore the conversational wrapper; classify the question inside it.
    norm = re.sub(r"^(?:vies mi (?:povedat|vysvetlit)|can you (?:tell me|explain))[, ]+"
                  r"(?=(?:co|kto|ako|preco|ake|ktore|what|which|who|how|why)\b)", "", norm)
    # Exact name questions are self-directed even without an explicit pronoun.
    # Do not let a general "how" pattern turn them into procedures.
    product = r"sirius(?: local ai(?: beta)?)?"
    name_question = (
        r"(?:ako|jak) sa volas(?: ty)?|ake (?:je tvoje meno|mas meno)"
        if language == "SK" else
        rf"what(?: is|'s) (?:your|{product}'s) name|what is the name of {product}|"
        r"what are you called|what do i call you|how should i address you"
    )
    if re.fullmatch(name_question, norm.replace("\u2019", "'")):
        return "identity"
    if capability := explicit_capability(norm, language):
        return capability
    if not re.search(QUESTION[language], norm):
        return None
    vocative = bool(re.match(r"^\s*sirius(?: local ai(?: beta)?)?[,:]", raw, re.I))
    named = bool(re.search(r"\bsirius(?:u|om|e)?(?: local ai(?: beta)?)?\b", norm))
    astronomy = re.search(r"\b(?:hviezd\w*|suhvezd\w*|astronom\w*|star|constellation|sirius [ab])\b", norm)
    explicit_program = "sirius local ai" in norm
    if named and not explicit_program and not vocative and (astronomy or "sírius" in raw.casefold()):
        named = False
    if not (named or vocative or re.search(ADDRESS[language], norm)
            or re.match(_CAPABILITY_HEAD[language], norm)
            or norm in {"co vies robit", "s cim sa das porovnat", "s cim sa das prirovnat", "comu sa podobas"}):
        return None
    if re.fullmatch(r"(?:co|kto) (?:vlastne )?si(?: ty)?|what are you|who are you|"
                    r"(?:povedz mi o sebe|tell me about yourself)|(?:co|kto) je sirius(?: local ai(?: beta)?)?|(?:what|who) is sirius(?: local ai(?: beta)?)?", norm):
        return "identity"
    product_name = r"sirius(?:e|u)?(?: local ai(?: beta)?)?"
    if re.fullmatch(rf"(?:co vies(?: povedat)? o|co mi povies o|povedz mi o) (?:sebe|tebe|{product_name})|"
                    rf"(?:what do you know about|what can you tell me about|tell me about) (?:you|yourself|{product_name})", norm):
        return "identity"
    # LLM comparisons are more specific than the generic word "language".
    if re.search(r"\b(?:llm|large language model|jazykovy model|chatgpt|codex)\b", norm):
        return "comparison"
    for topic, pattern in TOPICS[language]:
        if re.search(pattern, norm):
            return topic
    return "clarify"
