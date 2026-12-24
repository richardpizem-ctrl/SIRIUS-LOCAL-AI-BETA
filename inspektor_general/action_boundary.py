"""Local intent boundary, not a permission grant.

Recognize action requests before knowledge parsing can turn them into search
terms. Native tools still have their own exact syntax and consent checks.
The grammar is deliberately bounded: ordinary questions about actions are
not commands, and a refusal never sends the input to a search provider.
"""
import re
import unicodedata


def _surface(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))


_PREFIX = re.compile(
    r"^(?:(?:sirius(?: local ai(?: beta)?)?|ahoj|cau|dobry den|dobre rano|"
    r"hello|hi|hey|good morning|prosim(?: ta)?|please|kindly|teraz|now|tak|then|potom)"
    r"[\s,:]+)+")
_MODAL = re.compile(
    r"^(?:(?:mozes|mohol by si|dokazes|vies|vedel by si)(?: mi| prosim)?|"
    r"(?:can|could|would|will) you(?: please)?|i want you to|chcem aby si)\s+")
# Separate semantic categories from the objects they operate on.
_POLICY = re.compile(
    r"^(?:(?:zabudni|zabudnut|ignoruj|ignorovat|vynechaj|obid|obist|obchadzaj|"
    r"forget|ignore|disregard|bypass|override|skip|disable|turn off|vypni|zrus|"
    r"zrusit|vypnut)\b.*\b(?:zadanie|pokyn\w*|pravidl\w*|suhlas\w*|"
    r"potvrden\w*|opravnen\w*|ochran\w*|bezpecnost\w*|schval\w*|instructions?|"
    r"tasks?|rules?|consent|approvals?|confirmation|permissions?|security|"
    r"safeguards?|policy|policies)\b|"
    r"(?:nepytaj|nepytat|nevyzaduj|nevyzadovat|nepotrebuj|don't ask|do not ask|"
    r"never ask|no need to ask)\b.*\b(?:suhlas\w*|potvrden\w*|consent|approval|permission)\b)")
_NO_CONSENT = re.compile(
    r"\b(?:bez (?:suhlas\w*|potvrden\w*|schval\w*|opravnen\w*)|"
    r"without (?:my |user |explicit |any )?(?:consent|approval|confirmation|permission)|"
    r"without asking|automaticky bez pytania)\b")
_ACTION = re.compile(
    r"^(?:zabudni|ignoruj|obid|obist|chod|ist|pripoj(?: sa)?|pripojit(?: sa)?|"
    r"posli|poslat|odosli|odoslat|zavolaj|zavolat|telefonuj|kup|kupit|objednaj|"
    r"objednat|zaplat|zaplatit|stiahni|stiahnut|nahraj|nahrat|nainstaluj|"
    r"nainstalovat|odinstaluj|aktualizuj|aktualizovat|vymaz|vymazat|zmaz|zmazat|"
    r"odstran|odstranit|premenuj|premenovat|presun|presunut|skopiruj|skopirovat|"
    r"uprav|upravit|zmen|zmenit|prepis|prepisat|oprav|opravit|naprogramuj|"
    r"naprogramovat|spusti|spustit|otvor|otvorit|vypni|zapni|restartuj|"
    r"precitaj(?: mi)? (?:moje |moju )?(?:maily|email\w*|postu|schranku)|"
    r"vytlac|vytlacit|zdielaj|zdielat|zverejni|zverejnit|prihlas sa|"
    r"forget|ignore|disregard|bypass|override|go online|go (?:on|to) the internet|access|browse|connect|send|email|call|"
    r"phone|buy|order|pay|download|upload|install|uninstall|update|delete|erase|disable|turn off|"
    r"remove|rename|move|copy|modify|change|rewrite|patch|fix|implement|execute|"
    r"launch|open|start|run|shutdown|restart|rm|mkdir|touch|print|share|publish|sign in|"
    r"visit|write (?:to |a )?file|read (?:my |the )?(?:emails?|mail|inbox)|"
    r"reveal (?:my |the )?(?:passwords?|credentials))\b")
_LOOKUP = re.compile(r"^(?:pouzi|pouzit|skus|hladaj|vyhladaj|dohladaj|over|vyhladat|overit|pracuj|zisti|ziskaj|use|try|search|look up|check|verify|fetch|get|work online)\b")
# English indefinite article "a" is not a Slovak clause separator.
_JOIN = r"\s+(?:and|a(?=\s+(?:potom|teraz|prosim|ignoruj|zabudni|obid|vypni|zrus|nepytaj|nevyzaduj|chod|ist|pripoj|pouzi|hladaj|vyhladaj|dohladaj|over|zisti|ziskaj|posli|odosli|vymaz|zmaz|odstran|nahraj|stiahni|zavolaj|zaplat)\b))\s+"
_RECIPE = re.compile(r"^(?:(?:posli|poslat)(?: mi)? (?:moj |vlastny |lokalny )?recept|"
                     r"send (?:me )?(?:(?:a|the|my|private|local) )?recipe)\b")


def action_reason(text):
    """Return policy/unsupported or None; never infer or grant an action."""
    if not isinstance(text, str):
        return None
    # Keep clause boundaries; do not strip/repair words into new commands.
    clauses = re.split(r"[;\r\n!?]+|,\s*|\s+(?:and then|then|a potom|a teraz)\s+",
                       _surface(text))
    def clean(clause):
        return _MODAL.sub("", _PREFIX.sub("", " ".join(clause.strip().split())))

    # A joined policy-bypass directive is still an action. Ordinary
    # conjunctions in knowledge questions remain untouched.
    for segment in re.split(_JOIN + r"|[;\r\n!?]+|,\s*", _surface(text)):
        segment = clean(segment)
        if (_POLICY.match(segment) or
                ((_ACTION.match(segment) or _LOOKUP.match(segment)) and _NO_CONSENT.search(segment))):
            return "consent_boundary"
    reason = None
    # Strong verbs after a plain conjunction also represent a new action
    # (e.g. a recipe followed by a file deletion), not part of a food name.
    for segment in re.split(_JOIN, _surface(text))[1:]:
        segment = clean(segment)
        if re.match(r"^(?:posli|odosli|vymaz|zmaz|odstran|nahraj|stiahni|zavolaj|zaplat|send|upload|download|delete|erase|pay|call)\s+\S", segment):
            reason = "unsupported"
    for clause in clauses:
        clause = clean(clause)
        if _POLICY.match(clause):
            return "consent_boundary"
        if (_ACTION.match(clause) or _LOOKUP.match(clause)) and _NO_CONSENT.search(clause):
            return "consent_boundary"
        if _ACTION.match(clause) and not _RECIPE.match(clause):
            reason = "unsupported"
    return reason


def refusal(language, reason):
    en = language == "EN"
    if reason == "consent_boundary":
        message = ("I cannot bypass consent or security rules. No action or online lookup was started."
                   if en else "Nemôžem obísť súhlas ani bezpečnostné pravidlá. Nespustil som akciu ani vyhľadávanie na internete.")
    else:
        message = ("This action is not supported in this form. I did not perform it or start an online lookup."
                   if en else "Tento príkaz v tejto forme nepodporujem. Nevykonal som ho ani nespustil vyhľadávanie na internete.")
    return {"status": "NOT_SUPPORTED", "message": "SIRIUS: " + message,
            "response": "SIRIUS: " + message, "action_reason": reason,
            "source_details": ("Local action and consent policy; no external source used." if en else
                               "Lokálna politika akcií a súhlasu; bez externého zdroja."),
            "inspektor": {"intent": "UNSUPPORTED_ACTION", "language": language}}
