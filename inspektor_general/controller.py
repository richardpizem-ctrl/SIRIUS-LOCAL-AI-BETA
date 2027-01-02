"""Deterministic dispatch. Never generate Python or shell code from a question."""
from copy import deepcopy
from dataclasses import dataclass, field
import re
from threading import RLock
import unicodedata


def normalize(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split()).rstrip("?!. ")


@dataclass
class ConversationSession:
    state: dict = field(default_factory=dict)
    answer: dict = field(default_factory=dict)
    last_source_details: str | None = None
    last_source_trace: dict | None = None
    pending_tool: str | None = None
    pending_directory: str | None = None
    pending_self: bool = False
    pending_envoy_aspect: object = None
    pending_envoy_write: object = None
    unverified_claim: object = None
    pending_claim_sources: object = None
    pending_topic_clarification: dict | None = None
    pending_envoy_meanings: tuple | None = None
    pending_envoy_meaning_lookup: tuple | None = None
    selected_envoy_meaning: tuple | None = None
    pending_envoy_meaning_count: tuple | None = None
    context_frame: object = None
    molecular_context_valid: bool = False
    pending_envoy_recipe: object = None
    comparison_terms: tuple | None = None
    recent_comparison_subjects: tuple = ()
    pending_logic: tuple | None = None
    pending_logic_offer: tuple | None = None


class InspectorGeneral:
    # The old runtime stores confirmation state on itself. Save/restore it per
    # session under one lock; never let a different channel consume approval.
    STATE = ("_pending_knowledge_facts", "_pending_habitat_choice", "_pending_comparison",
             "_pending_usage_fact", "_awaiting_envoy_confirmation", "last_queried_entity",
             "last_queried_raw_input", "last_queried_attribute", "_envoy_confirmation_expires")
    SOCIAL = {
        "ahoj": ("Ahoj! S čím ti môžem pomôcť?", "Hello! How can I help?"),
        "dobry den": ("Dobrý deň! S čím môžem pomôcť?", "Hello! How can I help?"),
        "dobre rano": ("Dobré ráno! Čomu sa dnes budeme venovať?", "Good morning! What shall we work on?"),
        "ako sa mas": ("Som pripravený pomôcť. Ako sa máš ty?", "I am ready to help. How are you?"),
        "dakujem": ("Rado sa stalo.", "You are welcome."),
        "dovidenia": ("Dovidenia!", "Goodbye!"),
    }
    ALIASES = {"hi": "ahoj", "hello": "ahoj", "good morning": "dobre rano",
               "how are you": "ako sa mas", "thanks": "dakujem", "thank you": "dakujem",
               "vdaka": "dakujem", "bye": "dovidenia", "goodbye": "dovidenia"}
    SOURCE_QUESTIONS = {
        "SK": {"preco takto", "odkial to mas", "odkial to vies", "aky je zdroj",
               "aky je zdroj tejto odpovede", "z coho si vychadzal", "z coho si cerpal",
               "odkial si cerpal informacie", "ukaz zdroj", "zobraz zdroj",
               "ukazat zdroj", "zobrazit zdroj", "ukaz mi zdroj", "zobraz mi zdroj"},
        "EN": {"why this answer", "where did you get that",
               "where did you get that from", "where did this come from", "what is the source",
               "what's the source", "what source did you use", "what did you base that on",
               "show source", "show the source", "show me the source"},
    }
    # Match complete source follow-ups, not arbitrary questions containing
    # a word such as "source". Explicit topics, extra clauses and actions
    # must continue through the ordinary router.
    SOURCE_PATTERNS = {
        "SK": (
            r"odkial (?:to |tieto informacie |tu informaciu )?(?:mas|vies|cerpas|ziskas)(?: (?:to|tieto informacie|tu informaciu|podklady))?",
            r"odkial (?:si )?(?:cerpal|ziskal|vzal)(?: (?:to|tieto informacie|tu informaciu|podklady))?",
            r"z coho si (?:vychadzal|cerpal)",
            r"(?:aky je|ake su) (?:tvoj(?:e)? )?(?:zdroj|zdroje|podklad|podklady)(?: (?:tejto odpovede|tohto tvrdenia|tejto informacie))?",
            r"(?:ukaz|zobraz|uved|ukazat|zobrazit)(?: mi)? (?:zdroj|zdroje|podklad|podklady)(?: (?:tejto odpovede|tohto tvrdenia))?",
        ),
        "EN": (
            r"where (?:did|do) you (?:get|find|obtain) (?:that|this|it|(?:that|this|the) information)(?: from)?",
            r"where (?:is|does) (?:that|this|it|(?:that|this|the) information|(?:that|this|the) answer) (?:from|come from)",
            r"(?:what is|what are|what's) (?:your|the) (?:source|sources|evidence|basis)(?: (?:for (?:that|this|it|(?:that|this|the) answer)))?",
            r"(?:which|what) (?:source|sources) did you use",
            r"(?:show|cite|give)(?: me)? (?:the |your )?(?:source|sources|evidence)(?: for (?:that|this|it))?",
            r"what did you base (?:that|this|it) on",
        ),
    }

    @classmethod
    def source_question(cls, text, language):
        """Recognize source-only questions in the active conversation."""
        if len(text) > 160 or re.search(r"[;:\\/\r\n]", text) or "?" in text.rstrip("?"):
            return False
        norm = normalize(text).replace("’", "'")
        prefix = (r"^(?:and|okay|ok|well|please)[, ]+" if language == "EN"
                  else r"^(?:a|dobre|ok|tak|prosim(?: ta)?)[, ]+")
        # At most two short discourse markers; the remaining input must
        # match the full bounded grammar.
        for _ in range(2):
            norm = re.sub(prefix, "", norm, count=1)
        return norm in cls.SOURCE_QUESTIONS[language] or any(
            re.fullmatch(pattern, norm) for pattern in cls.SOURCE_PATTERNS[language])
    FOLLOW = {"vysvetli to jednoduchsie": "simplify", "explain it more simply": "simplify",
              "explain that more simply": "simplify", "simplify": "simplify",
              "daj priklad": "example", "give an example": "example",
              "povedz viac": "more", "tell me more": "more"}
    # Only these native commands avoid a second approval. Other native terminal
    # commands remain available, but the exact command must be confirmed first.
    READ_ONLY = {"help", "pwd", "ls", "dir", "cat", "read", "view", "head", "tail",
                 "check", "lint", "verify", "info", "inspect", "ps", "top", "sys", "mem",
                 "grep", "search", "findstr", "template"}

    def __init__(self, runtime):
        self.runtime = runtime
        self.sessions = {}
        self.active_language = {}
        self.lock = RLock()
        self.terminal = None

    @staticmethod
    def reply(message, language, intent, status="OK", **extra):
        message = "SIRIUS: " + message
        return {"status": status, "message": message, "response": message,
                "inspektor": {"intent": intent, "language": language}, **extra}

    def _load(self, session):
        for name in self.STATE:
            setattr(self.runtime, name, deepcopy(session.state.get(name,
                    False if name == "_awaiting_envoy_confirmation" else None)))

    def _save(self, session):
        session.state = {name: deepcopy(getattr(self.runtime, name, None)) for name in self.STATE}

    def _clear_pending(self):
        for name in self.STATE:
            setattr(self.runtime, name, False if name == "_awaiting_envoy_confirmation" else None)

    def reset_session(self, session_id):
        with self.lock:
            for key in list(self.sessions):
                if key[0] == session_id:
                    del self.sessions[key]
            for key in list(self.active_language):
                if key[0] == session_id:
                    del self.active_language[key]

    def _self_answer(self, text, norm, language, session):
        from .self_description import CLARIFY, PROFILE, classify

        topic = classify(norm, language, session.pending_self, raw=text)
        session.pending_self = topic == "clarify"
        if topic is None:
            return None
        self._clear_pending()
        session.pending_tool = session.pending_directory = None
        session.answer = {}
        en = language == "EN"
        if topic == "clarify":
            return self.reply(CLARIFY[int(en)], language, "SELF_CLARIFY", status="NEEDS_CLARIFICATION")
        if topic == "cancel":
            return self.reply("Cancelled." if en else "Zrušené.", language, "SELF_CANCELLED")
        return self.reply(PROFILE[topic][int(en)], language, "SELF_DESCRIPTION",
                          self_topic=topic, response_source="sirius_local_profile")

    def _tool(self, command, language):
        if self.terminal is None:
            from UI_PANEL.panels.terminal_panel import TerminalPanel
            self.terminal = TerminalPanel()
        result = self.terminal.handle(command, language)
        message = str(result.get("message", result.get("output", "")))
        failed = (not result.get("success") or bool(re.search(
            r"^(?:ERROR|CHYBA|SYNTAX ERROR|CHECK ERROR|UNKNOWN COMMAND|NEZNÁMY PRÍKAZ|EXECUTION ERROR|FILE WRITE ERROR|\[STDERR\])",
            message, re.M)))
        return self.reply(message, language, "TOOL_ACTION",
                          status="ERROR" if failed else "OK", tool_result=result)

    def _directory(self):
        if self.terminal is None:
            from UI_PANEL.panels.terminal_panel import TerminalPanel
            self.terminal = TerminalPanel()
        return self.terminal.current_dir

    @staticmethod
    def tool_command(text):
        # Keep original spelling and quoting of paths. Match whole requests.
        for pattern, command in (
            (r"(?:zobraz|vypis) (?:subory|súbory)(?: v aktualnom priecinku)?", "ls"),
            (r"list files(?: in the current directory)?", "ls"),
            (r"(?:kde som|aktualny priecinok|current directory)", "pwd"),
            (r"(?:zobraz procesy|show processes)", "ps"),
            (r"(?:zobraz pamat|show memory)", "mem"),
        ):
            if re.fullmatch(pattern, normalize(text)):
                return command
        for pattern, command in (
            (r"(?:prečítaj|precitaj|zobraz obsah súboru|zobraz obsah suboru|read file)\s+(.+)", "cat"),
            (r"(?:skontroluj syntax(?: súboru| suboru)?|check syntax(?: of)?)\s+(.+)", "check"),
        ):
            match = re.fullmatch(pattern, text.strip(), re.I)
            if match:
                return command + " " + match[1]
        explicit = re.fullmatch(r"(?:terminal|terminál)\s*:\s*(.+)", text.strip(), re.I | re.S)
        return explicit[1] if explicit else None

    def process(self, data):
        if not isinstance(data, dict) or not isinstance(data.get("input", ""), str):
            raise ValueError("Expected a request with a text input")
        language = "EN" if str(data.get("language", "SK")).upper().startswith("EN") else "SK"
        en = language == "EN"
        channel = str(data.get("channel", "chat"))
        session_id = str(data.get("session_id", "local"))
        key = (session_id, channel, language)
        text = data.get("input", "").strip()
        original_text = text
        from .question_answering import conversational_surface, parse_question, discourse_body
        from .self_description import split_greeting, split_courtesy, classify
        from .comparison_questions import natural_pair, contextual_pair
        from .direct_fact import is_polar
        from .procedure_questions import first_aid_reply
        courtesy = split_courtesy(text, language)
        greeting = courtesy or split_greeting(text, language)
        social_turn = None
        if greeting:
            label, body = greeting
            candidate = conversational_surface(body, language)
            from .action_boundary import action_reason
            safe_courtesy_body = (not courtesy or (
                self.tool_command(body) is None and not action_reason(body)))
            # Strip only a bounded question. Never unwrap a command,
            # consent token, compound instruction or learning statement.
            if (safe_courtesy_body and body and len(body) <= 220 and not re.search(r"[;:\\\\\r\n]", body)
                    and "?" not in body.rstrip("?") and (
                        self.source_question(candidate, language)
                        or parse_question(candidate, language) is not None
                        or natural_pair(candidate, language)
                        or contextual_pair(candidate, language)
                        or is_polar(candidate, language)
                        or first_aid_reply(normalize(candidate), language)
                        or classify(normalize(candidate), language, raw=candidate))):
                text = candidate
            else:
                social_turn = (label, bool(body))
        else:
            text = conversational_surface(text, language)
            if text == original_text and discourse_body(text, language) is not None and not self.source_question(text, language):
                # No unsupported body becomes a new lookup or approval.
                social_turn = ("dakujem", True)
        norm = normalize(text)
        # Only the read-only question grammar consumes the repaired surface.
        # The original request remains the authority for confirmations/commands.
        with self.lock:
            if key not in self.sessions and len(self.sessions) >= 64:
                return self.reply("Session capacity reached." if en else "Kapacita relácií je naplnená.",
                                  language, "CAPACITY", status="ERROR")
            session = self.sessions.setdefault(key, ConversationSession())
            last_language = self.active_language.get(key[:2])
            self.active_language[key[:2]] = language
            if last_language and last_language != language:
                # Do not revive a molecular subject after a language switch.
                # Established per-language nonmolecular frames and provenance
                # remain available to their own legacy, isolated routes.
                # Meaning selections and their approval cannot survive a
                # language switch, including switching back to the old one.
                for k,old_session in self.sessions.items():
                    if k[:2]==key[:2]:
                        old_session.pending_envoy_meanings = None
                        old_session.pending_envoy_meaning_lookup = None
                        old_session.selected_envoy_meaning = None
                        old_session.pending_envoy_meaning_count = None
                session.molecular_context_valid = False
                session.recent_comparison_subjects = ()
                session.comparison_terms = None
                if getattr(session.context_frame, "mode", None) in {"molecular", "scoped_component_percent"}:
                    session.context_frame = None
            self._load(session)
            try:
                # A write decision is session/channel/language-scoped and consumed
                # on every turn, even an invalid/expired confirmation.
                pending_write, session.pending_envoy_write = session.pending_envoy_write, None
                for other_key, other in self.sessions.items():
                    if other_key[:2] == key[:2] and other_key != key:
                        other.pending_envoy_write = None
                # A non-confirmation turn (including greetings and provenance
                # requests handled above the legacy router) ends the old offer.
                consent_words = {"yes", "no"} if en else {"áno", "ano", "nie"}
                if getattr(self.runtime, "_awaiting_envoy_confirmation", False) and original_text.casefold() not in consent_words:
                    self.runtime._awaiting_envoy_confirmation = False
                    self.runtime._envoy_confirmation_expires = None
                    self.runtime.last_queried_entity = None
                    self.runtime.last_queried_raw_input = None
                    self.runtime.last_queried_attribute = None
                # Inspect the original request before any question repair or
                # legacy fallback. A policy-bypass request wins over every
                # conversational interpretation, including a stale YES.
                from .action_boundary import action_reason, refusal
                from .self_description import explicit_capability
                reason = action_reason(original_text)
                explicit_tool = self.tool_command(original_text) is not None
                if channel == "terminal" and original_text.split():
                    explicit_tool = explicit_tool or original_text.split(maxsplit=1)[0].lower() in (
                        self.READ_ONLY | {"write", "save_template", "template", "python", "py",
                                          "git", "pip", "run", "exec", "cd", "mkdir", "touch",
                                          "rm", "shutdown", "echo", "clear"})
                # Dedicated logical UI choices have their own validation and
                # cannot be reinterpreted as text commands. Genuine capability
                # questions retain the existing safe self-description route.
                capability_question = (original_text.endswith("?") and
                    re.match(r"^(?:mozes|mohol by si|vies|dokazes|vedel by si|can you|could you|would you|will you)\b", norm)
                    and classify(norm, language, False, raw=text))
                if "logical_confirmation" not in data and (
                    reason == "consent_boundary" or (
                    reason and not explicit_tool and social_turn is None
                    and not explicit_capability(norm, language) and not capability_question)):
                    self._clear_pending()
                    # Discard every pending typed offer and context in this
                    # session. A later YES cannot revive any prior request.
                    session = self.sessions[key] = ConversationSession()
                    result = refusal(language, reason)
                    from .presentation import answer_state
                    result["answer_state"] = answer_state(result)
                    session.last_source_details = result["source_details"]
                    return result
                if "logical_confirmation" not in data and norm in (
                    {"navrhy profesora", "ukaz navrhy profesora", "zobraz navrhy profesora", "navrhy professora", "ukaz navrhy professora", "zobraz navrhy professora", "co navrhol professor", "co navrhol profesor", "ake navrhy ma professor", "ake navrhy ma profesor"}
                    if not en else {"professor proposals", "show professor proposals", "show professor's proposals", "what has professor proposed", "what did professor propose"}):
                    from professor.technic_explanation import relationship_queue_summary
                    self._clear_pending()
                    session = self.sessions[key] = ConversationSession()
                    result = self.reply(relationship_queue_summary(language), language, "PROFESSOR_PROPOSALS")
                    result["source_details"] = ("Local proposal queue; these are not confirmed graph facts."
                        if en else "Lokálna fronta návrhov; nejde o potvrdené fakty grafu.")
                    result["answer_state"] = "informational"
                    session.last_source_details = result["source_details"]
                    return result
                if "logical_confirmation" not in data and not explicit_tool and self.source_question(text, language):
                    self._clear_pending()
                    session.pending_tool = session.pending_directory = None
                    session.pending_self = False
                    session.pending_topic_clarification = None
                    session.pending_logic = None
                    session.pending_logic_offer = None
                    session.pending_envoy_recipe = None
                    session.pending_envoy_aspect = None
                    session.pending_claim_sources = session.unverified_claim = None
                    session.pending_envoy_meanings = None
                    session.pending_envoy_meaning_lookup = None
                    session.pending_envoy_meaning_count = None
                    message = session.last_source_details or (
                        "No previous answer in this session." if en else
                        "V tejto relácii ešte nemám predchádzajúcu odpoveď.")
                    extra = {"audit_trace": deepcopy(session.last_source_trace)} if session.last_source_trace else {}
                    return self.reply(message, language, "PROVENANCE", source_details=message, answer_state="source_only", **extra)
                if pending_write is not None and "logical_confirmation" not in data and original_text.casefold() in consent_words:
                    self._clear_pending()
                    if original_text.casefold() == ("no" if en else "nie"):
                        result = self.reply("Nothing was saved." if en else "Nič som neuložil.",language,"ENVOY_WRITE_CANCELLED")
                    else:
                        from .envoy_write_guard import commit
                        result = commit(self.runtime,pending_write,language)
                        result["inspektor"] = {"intent":"ENVOY_WRITE_RESULT","language":language}
                else:
                    result = self._process({**data, "input": text}, text, norm, language, session, social_turn=social_turn, original_input=original_text)
                if isinstance(result,dict):
                    write = result.pop("envoy_write_candidate",None)
                    if write is not None:
                        session.pending_envoy_write=write
                        result["inspektor"]={"intent":"ENVOY_WRITE_CONFIRMATION","language":language}
                if text != original_text and isinstance(result, dict):
                    result["question_surface"] = {"original": original_text, "interpreted": text}
                if isinstance(result, dict):
                    from .general import describe_response
                    from .presentation import answer_state
                    details = describe_response(result, language)
                    result = {**result, "source_details": details, "answer_state": answer_state(result)}
                    # A clean acknowledgement is not itself a factual answer.
                    # Retain only the prior audited evidence in this exact session.
                    keep_audit = (social_turn == ("dakujem", False)
                                  and result.get("status") == "OK"
                                  and (session.last_source_trace or {}).get("verdict") == "audited")
                    # Persist only canonical subject identities from immediately
                    # preceding audited single-topic turns. All comparison proofs
                    # are reconstructed from the current graph on reuse.
                    from .conversation_context import recent_comparison_topics
                    if social_turn != ("dakujem", False) or result.get("status") != "OK":
                        session.recent_comparison_subjects = recent_comparison_topics(
                            session.recent_comparison_subjects,result,language)
                    if not keep_audit:
                        session.last_source_details = details
                        session.last_source_trace = deepcopy(result.get("audit_trace"))
                        from .conversation_context import capture
                        session.context_frame = capture(result, session.answer, norm, language,
                                                        selected=session.context_frame)
                        session.molecular_context_valid = bool(session.context_frame and
                            (session.last_source_trace or {}).get("verdict") == "audited" and
                            (session.molecular_context_valid or (not result.get("context_binding") and
                             (result.get("inspektor") or {}).get("intent") != "CONTEXT_FOLLOWUP")))
                return result
            finally:
                self._save(session)

    def _process(self, data, text, norm, language, session, *, social_turn=None, original_input=None):
        from .question_answering import route_question, knowledge_view, find_question_topics

        en = language == "EN"
        previous = session.context_frame
        previous_comparison = session.comparison_terms
        session.comparison_terms = None
        session.context_frame = None
        pending_logic = session.pending_logic
        local_offer = session.pending_logic_offer
        session.pending_logic = None
        session.pending_logic_offer = None
        # A visible local choice is a typed one-use reply. Never reinterpret an
        # invalid/stale local UI button as a generic textual YES/NO.
        from time import monotonic
        if "logical_confirmation" in data:
            choice = data["logical_confirmation"]
            if (not pending_logic or not local_offer or monotonic() > local_offer[1]
                    or not isinstance(choice,dict) or set(choice) != {"id","choice"}
                    or choice.get("id") != local_offer[0] or choice.get("choice") not in ("yes","no")
                    or (choice["choice"] == "yes" and len(pending_logic[1]) != 1)):
                return self.reply("This local choice is no longer available. Ask the question again." if en else
                                  "Toto lokálne potvrdenie už nie je platné. Zadaj otázku znova.",
                                  language,"LOGICAL_DESCRIPTION_STALE",status="NEEDS_CLARIFICATION")
            from .logical_queries import clarification as logic_clarification
            graph = self.runtime.kg_en if en else self.runtime.kg_sk
            self._clear_pending()
            session.pending_envoy_recipe = session.pending_envoy_aspect = None
            session.pending_claim_sources = session.unverified_claim = None
            session.pending_envoy_meanings = session.pending_envoy_meaning_lookup = None
            session.selected_envoy_meaning = session.pending_envoy_meaning_count = None
            session.pending_tool = session.pending_directory = None
            session.pending_topic_clarification = None
            session.pending_self = False
            answer = logic_clarification(graph,language,pending_logic,choice["choice"] if en else ("áno" if choice["choice"]=="yes" else "nie"))
            if answer is not None:
                return answer
            return self.reply("The local choice could not be verified." if en else "Lokálne potvrdenie sa nepodarilo overiť.",language,"LOGICAL_DESCRIPTION_STALE",status="NEEDS_CLARIFICATION")
        pending_recipe = session.pending_envoy_recipe
        session.pending_envoy_recipe = None
        previous_recipe_entity = previous.entity if previous else None
        if not text:
            return self.reply("Please enter a question." if en else "Napíš otázku alebo požiadavku.", language, "EMPTY")
        # Read-only first aid takes priority over lookup, learning and actions.
        from .procedure_questions import first_aid_reply
        if procedure := first_aid_reply(norm, language):
            self._clear_pending()
            session.answer = {}
            session.pending_tool = session.pending_directory = None
            session.pending_self = False
            session.pending_envoy_aspect = session.pending_topic_clarification = None
            session.unverified_claim = session.pending_claim_sources = None
            session.pending_envoy_meanings = session.pending_envoy_meaning_lookup = None
            session.selected_envoy_meaning = session.pending_envoy_meaning_count = None
            return self.reply(language=language, intent="PROCEDURE_QUESTION", **procedure)
        if social_turn is not None:
            label, unparsed = social_turn
            self._clear_pending()
            keep_audit = (label == "dakujem" and not unparsed
                          and (session.last_source_trace or {}).get("verdict") == "audited")
            if keep_audit:
                session.context_frame = previous
                session.comparison_terms = previous_comparison
            else:
                session.answer = {}
            session.pending_tool = session.pending_directory = None
            session.pending_self = False
            session.pending_envoy_aspect = session.pending_topic_clarification = None
            session.unverified_claim = session.pending_claim_sources = None
            session.pending_envoy_meanings = session.pending_envoy_meaning_lookup = None
            session.selected_envoy_meaning = session.pending_envoy_meaning_count = None
            if unparsed:
                return self.reply("Please ask your question separately." if en else
                                  "Napíš, prosím, svoju otázku samostatne.",
                                  language, "SOCIAL_CHITCHAT", status="NEEDS_CLARIFICATION")
            key = "ako sa mas" if label == "wellbeing" else self.ALIASES.get(normalize(label), normalize(label))
            return self.reply(self.SOCIAL.get(key, self.SOCIAL["ahoj"])[int(en)],
                              language, "SOCIAL_CHITCHAT")
        if pending_logic is not None:
            if local_offer and monotonic() > local_offer[1]:
                if text.casefold() in ({"yes","no"} if en else {"áno","ano","nie"}):
                    return self.reply("The local choice expired. Ask the question again." if en else "Lokálne potvrdenie vypršalo. Zadaj otázku znova.",language,"LOGICAL_DESCRIPTION_STALE",status="NEEDS_CLARIFICATION")
                pending_logic = None
        if pending_logic is not None:
            from .logical_queries import clarification as logic_clarification
            graph = self.runtime.kg_en if en else self.runtime.kg_sk
            if (resolved := logic_clarification(graph,language,pending_logic,text)) is not None:
                self._clear_pending()
                return resolved
        if pending_recipe is not None:
            exact_reply = text.casefold()
            if exact_reply == ("no" if en else "nie"):
                self._clear_pending()
                return self.reply("Cancelled." if en else "Zrušené.", language, "ENVOY_CANCELLED")
            if exact_reply in ({"yes"} if en else {"áno", "ano"}):
                from .recipe_envoy import approved_recipe
                self._clear_pending()
                result = approved_recipe(self.runtime, pending_recipe, language)
                return self.reply(language=language, intent="ENVOY_RECIPE_RESULT", **result)
        meaning_result = self._envoy_meaning_turn(text, language, session)
        if meaning_result is not None:
            return meaning_result
        count_result = self._selected_meaning_count(text, language, session)
        if count_result is not None:
            return count_result

        clarification = session.pending_topic_clarification
        session.pending_topic_clarification = None
        if clarification:
            # Treat a direct reply as read-only, not as a fact or a Wikipedia
            # title. A comma introduces a description, never an identity proof.
            prefix = r"I\s+mean\s+" if en else r"(?:Myslím|Myslim)\s+"
            match = re.fullmatch(prefix + r"([^,?.!]+)(?:,.*)?[?.!]?", text, re.I)
            if match:
                self._clear_pending()
                session.pending_tool = session.pending_directory = None
                session.pending_envoy_aspect = None
                topic = match[1].strip()
                question = {**clarification, "topic": topic}
                return self._grounded(question, topic, language, session, clarifying=True)

        from . import targeted_envoy
        from time import monotonic

        last_claim, claim_search = session.unverified_claim, session.pending_claim_sources
        session.unverified_claim = session.pending_claim_sources = None
        pending = session.pending_envoy_aspect
        session.pending_envoy_aspect = None
        if targeted_envoy.followup_command(text):
            self._clear_pending()
            session.pending_tool = session.pending_directory = None
            session.pending_self = False
            last_claim = claim_search or last_claim
            if last_claim and last_claim.language == language and last_claim.expires >= monotonic():
                session.pending_claim_sources = last_claim
                return self.reply(targeted_envoy.claim_offer_text(last_claim.claim, language),
                                  language, "ENVOY_CLAIM_PROPOSAL", status="ENVOY_PROPOSAL")
            if pending and pending.expires >= monotonic():
                session.pending_envoy_aspect = pending
                _, sk_label, en_label = targeted_envoy.ASPECTS[
                    (pending.question["kind"], pending.question["aspect"])]
                prompt = (f"Search Wikipedia via Envoy for {en_label} for ‘{pending.entity}’? [YES/NO]" if en else
                          f"Dohľadať cez Envoy na Wikipédii {sk_label} pre „{pending.entity}“? [ÁNO/NIE]")
                return self.reply(prompt, language, "TARGETED_ENVOY_PROPOSAL", status="ENVOY_PROPOSAL")
            return self.reply(
                "Which claim should Envoy look up? Ask the full question first." if en else
                "Ktoré tvrdenie má Envoy dohľadať? Najprv zadaj celú otázku.",
                language, "ENVOY_CONTEXT_REQUIRED", status="NEEDS_CLARIFICATION")
        if claim_search is not None:
            exact_reply = text.casefold()
            if exact_reply == ("no" if en else "nie"):
                self._clear_pending()
                return self.reply("Cancelled." if en else "Zrušené.", language, "ENVOY_CANCELLED")
            if exact_reply in ({"yes"} if en else {"áno", "ano"}):
                self._clear_pending()
                message, status = targeted_envoy.lookup_claim_candidates(self.runtime, claim_search, language)
                return self.reply(message, language, "ENVOY_CLAIM_CANDIDATES", status=status)

        if pending is not None:
            exact = text.casefold()
            if exact == ("no" if en else "nie"):
                return self.reply("Cancelled." if en else "Zrušené.", language, "ENVOY_CANCELLED")
            if exact in ({"yes"} if en else {"áno", "ano"}):
                from .targeted_envoy import approved_lookup
                self._clear_pending()
                result = approved_lookup(self.runtime, pending, language)
                result["inspektor"] = {"intent": "TARGETED_ENVOY", "language": language}
                session.answer = ({"entity": result["entity"], "question": result["question"],
                                   "message": result["message"]}
                                  if result.get("entity") and result.get("question") else {})
                return result
        from .self_description import explicit_capability
        if explicit_capability(norm, language):
            own = self._self_answer(text, norm, language, session)
            if own is not None:
                return own
        social = self.ALIASES.get(norm, norm)
        if social in self.SOCIAL:
            self._clear_pending()
            session.answer = {}
            session.pending_tool = session.pending_directory = None
            session.pending_self = False
            session.selected_envoy_meaning = session.pending_envoy_meaning_count = None
            return self.reply(self.SOCIAL[social][int(en)], language, "SOCIAL_CHITCHAT")
        # Exact chemical notation from an explicit definition/reference
        # question must survive the general pronoun/self-intent parser
        # (Slovak Ho, Ti, Ta are also possible pronoun spellings).
        from .documented_names import lookup as chemical_lookup, notation_warning as chemical_warning
        from .topic_resolution import original_term as chemical_term
        from . import question_types as chemical_types
        typed_chemical, _, _ = route_question(text, language)
        if typed_chemical and typed_chemical.get("topic"):
            aspect = typed_chemical["kind"], typed_chemical["aspect"]
            if aspect in {("what", "definition"), *chemical_types.REFERENCE_PROPERTIES}:
                raw_term = chemical_term(text, typed_chemical["topic"]).strip('?"„“” ')
                chemical = chemical_lookup(raw_term, language, aspect, include_elements=True)
                if ((chemical and chemical.match in {"formula", "element_symbol"})
                        or chemical_warning(raw_term, language, aspect)):
                    self._clear_pending()
                    session.pending_tool = session.pending_directory = None
                    session.pending_self = False
                    session.answer = {}
                    session.pending_topic_clarification = None
                    return self._grounded(typed_chemical, text, language, session)
        from . import fact_check
        from .conversation_context import bind_polar_pronoun, bounded_ellipsis

        # A fact-check wrapper is a complete new question, not a pronoun reference.
        bound = None if fact_check.extract(text) is not None else bind_polar_pronoun(text,language,previous)
        if bound == "":
            self._clear_pending()
            session.pending_tool = session.pending_directory = None
            session.pending_self = False
            return self.reply("Please name the topic first." if en else "Najprv pomenuj, prosím, pojem.",
                              language,"CONTEXT_REQUIRED", status="NEEDS_CLARIFICATION")
        if bound is not None:
            text=bound
            norm=normalize(text)

        claim = fact_check.extract(text)
        from .classification_pack import reply as classification_reply
        graph = self.runtime.kg_en if en else self.runtime.kg_sk
        from .material_presence import reply as presence_reply
        body = claim if claim is not None else text
        from .chemical_identity import reply as chemical_identity_reply
        from .structured_data import reply as structured_reply
        from .molecular_composition import parse as molecular_parse, reply_question as molecular_reply
        molecular_question = molecular_parse(body, language) if claim is None else None
        molecular_subject = getattr(previous, "entity", None) if session.molecular_context_valid else None
        # A partitive pronoun ("of them", "z nich") must denote the last
        # audited atom set, not just any previously mentioned noun or
        # a formula string. Never carry a guessed subset from a prior count.
        if (molecular_question and molecular_question.atom_context_only
                and not (previous and previous.mode=="molecular" and previous.condition in {None,"total"}
                         and not (session.last_source_trace or {}).get("gaps"))):
            molecular_subject=None
        # An explicit existential-negative clause is a quantified statement,
        # not a single entity ending in a specialized classification label.
        from .logical_queries import existential_negative_operands
        if existential_negative_operands(body, language, wrapped=claim is not None):
            from .logical_queries import reply as logical_reply
            local_check = logical_reply(graph, language, body, wrapped=claim is not None)
        else:
            local_check = molecular_reply(graph, language, molecular_question, molecular_subject,
                force=bool(molecular_question and molecular_question.topic is None and not molecular_subject))
        if local_check is None:
            local_check = structured_reply(graph, language, body, wrapped=claim is not None)
        if local_check is None and claim is None:
            from .scoped_composition import reply as scoped_composition_reply
            local_check = scoped_composition_reply(graph, language, body, previous)
        if local_check is None:
            local_check = chemical_identity_reply(graph, language, body, wrapped=claim is not None)
        if local_check is None:
            local_check = presence_reply(graph, language, body, wrapped=claim is not None)
        if local_check is None:
            from .geometry_reference import reply as geometry_reply
            local_check = geometry_reply(graph, language, body, wrapped=claim is not None)
        if local_check is None:
            from .material_classification import reply as material_reply
            local_check = material_reply(graph, language, body, wrapped=claim is not None)
        if local_check is None:
            from .element_classification import reply as element_reply
            local_check = element_reply(graph, language, body, wrapped=claim is not None)
        if local_check is None:
            from .logical_queries import reply as logical_reply
            local_check = logical_reply(graph, language, body, wrapped=claim is not None)
        if local_check is None:
            local_check = classification_reply(graph, language, body, wrapped=claim is not None)
        if local_check is None:
            from .earth_reference import reply as earth_reply
            local_check = earth_reply(graph, language, body, wrapped=claim is not None)
        if local_check is None:
            from .cuisine_membership import reply as cuisine_reply
            local_check = cuisine_reply(graph, language, body, wrapped=claim is not None)
        # Only supplement an absent result or an explicit evidence gap.
        # A specialized audited verdict, ambiguity or conflict has priority.
        from .direct_fact import is_polar as unified_is_polar
        if (local_check is None and claim is None and not unified_is_polar(text,language)) or (
                local_check is not None and local_check.get("knowledge_gap") is True
                and local_check.get("audit_trace", {}).get("verdict") == "gap"
                and local_check.get("audit_trace", {}).get("quantity_basis") not in {"one_molecule","formula_unit","written_formula"}
                and set(local_check.get("audit_trace", {}).get("gaps", ())) <= {
                    "missing_evidence", "missing_mixture_component",
                    "missing_mixture_location", "missing_material_presence_evidence"}):
            from .unified_questions import reply as unified_reply
            unified = unified_reply(graph, language, body, wrapped=claim is not None)
            if unified is not None:
                local_check = unified
        if local_check is not None:
            self._clear_pending()
            session.pending_tool = session.pending_directory = None
            session.pending_topic_clarification = None
            session.pending_self = False
            session.selected_envoy_meaning = session.pending_envoy_meaning_count = None
            session.answer = {}
            if candidates := local_check.pop("logical_candidates",None):
                from uuid import uuid4
                session.pending_logic = (body,tuple(candidates))
                offer_id=uuid4().hex
                session.pending_logic_offer=(offer_id,monotonic()+120)
                local_check["logical_confirmation"]={"kind":"local_candidate","id":offer_id,"allow_yes":len(candidates)==1}
            if (local_check.get("audit_trace", {}).get("quantity_basis") not in {"one_molecule","formula_unit","written_formula"}
                    and (offer := targeted_envoy.gap_offer(local_check,original_input or text,language,wrapped=claim is not None))):
                session.unverified_claim = offer
                local_check = targeted_envoy.attach_gap_offer(local_check,offer,language)
            return local_check
        from .direct_fact import is_polar
        direct_claim = claim is None and not bounded_ellipsis(text,language) and is_polar(text, language)
        if direct_claim:
            # Explicit self-questions retain their separate capability router.
            from .self_description import classify
            if classify(norm, language, False, raw=text):
                own = self._self_answer(text, norm, language, session)
                if own is not None:
                    return own
        if claim is not None or direct_claim:
            self._clear_pending()
            session.pending_tool = session.pending_directory = None
            session.pending_self = False
            session.answer = {}
            graph = self.runtime.kg_en if en else self.runtime.kg_sk
            with graph.write_lock:
                result = fact_check.check(graph, language, text if direct_claim else claim, direct=direct_claim)
            if (result.get("claim_verdict") == "unknown"
                    and result.get("status") != "NEEDS_CLARIFICATION"
                    and result.get("audit_trace", {}).get("gaps") == ["missing_evidence"]):
                from .unified_questions import reply as unified_reply
                unified = unified_reply(graph, language, text if direct_claim else claim, wrapped=not direct_claim)
                if unified is not None:
                    result = unified
            if offer := targeted_envoy.gap_offer(result,original_input or text,language,wrapped=not direct_claim):
                session.unverified_claim = offer
                result = targeted_envoy.attach_gap_offer(result,offer,language)
            return result
        from .procedure_questions import recipe_subject, recipe_reply, culinary_subject
        recipe = recipe_subject(text, language)
        candidate = recipe or previous_recipe_entity
        # Bind a short preparation question to the immediately preceding
        # audited topic first. Wording in a definition can label the answer,
        # but must not prevent binding or send a pronoun to Envoy as a title.
        is_prepare = re.search(r"\b(?:pripravit|prepare)\b", norm)
        culinary = recipe is not None and (not is_prepare or bool(
            candidate and culinary_subject(graph, candidate, language)))
        if recipe is not None and (recipe == "" or culinary):
            self._clear_pending()
            session.pending_tool = session.pending_directory = None
            session.pending_self = False
            session.pending_topic_clarification = None
            session.answer = {}
            intent = "RECIPE_QUESTION" if culinary else "PREPARATION_QUESTION"
            result = recipe_reply(graph, language, candidate, culinary=culinary)
            if culinary:
                from .recipe_envoy import recipe_offer
                if offer := recipe_offer(self.runtime, graph, result, language):
                    session.pending_envoy_recipe, message = offer
                    return self.reply(language=language, intent="ENVOY_RECIPE_PROPOSAL",
                                      **{**result, "status": "ENVOY_PROPOSAL", "message": message})
            return self.reply(language=language, intent=intent, **result)

        from .comparison_questions import natural_pair, compare, common_followup, contextual_pair

        pair = natural_pair(text, language)
        common_only = common_followup(text, language)
        contextual = contextual_pair(text,language)
        if contextual and not pair:
            # Named operands always win. No arbitrary pronoun substitution:
            # the anchored deictic expression must request two known topics.
            recent = session.recent_comparison_subjects
            pair = previous_comparison or (recent if len(recent)==2 else ())
        if pair is not None:
            self._clear_pending()
            session.pending_tool = session.pending_directory = None
            session.pending_topic_clarification = None
            session.pending_self = False
            session.answer = {}
            graph = self.runtime.kg_en if en else self.runtime.kg_sk
            result = compare(graph, pair, language, common_only=common_only)
            if (len(pair) == 2 and result.get("comparison_terms") and
                    result.get("status") == "OK" and not result.get("knowledge_gap") and
                    result.get("comparison_audit") and all(
                        (part.get("audit_trace") or {}).get("verdict")=="audited"
                        for part in result["comparison_audit"])):
                session.comparison_terms = tuple(result["comparison_terms"])
            if contextual:
                result["context_binding"]={"mode":"comparison_pair","topics":list(pair)}
            return result
        question, repaired_question, thematic = route_question(text, language)
        from .conversation_context import missing_subject_question, replacement_topic, recheck, carried_aspects
        question = missing_subject_question(text,language,question)
        # Explicit named questions always win, irrespective of the last turn.
        if question is None and (topic := replacement_topic(
                text,language,molecular=bool(previous and previous.mode=="molecular"
                                             and session.molecular_context_valid))):
            self._clear_pending()
            session.pending_tool = session.pending_directory = None
            session.pending_self = False
            session.pending_topic_clarification = None
            session.selected_envoy_meaning = session.pending_envoy_meaning_count = None
            session.answer = {}
            if not previous or not previous.aspect or (previous.entity and normalize(previous.entity)==normalize(topic)):
                return self.reply("Please specify what you want to know about that topic." if en else
                                  "Spresni, prosím, čo chceš o tomto pojme vedieť.",
                                  language,"CONTEXT_REQUIRED", status="NEEDS_CLARIFICATION")
            if previous.mode!="grounded":
                result=recheck(previous,topic,graph,language)
                if result is None:
                    return self.reply("I cannot verify that property for the new topic. Please ask the full question." if en else
                                      "Túto vlastnosť nového pojmu neviem overiť. Zadaj celú otázku.",
                                      language,"CONTEXT_FOLLOWUP",status="NEEDS_CLARIFICATION",knowledge_gap=True)
                result["inspektor"]={"intent":"CONTEXT_FOLLOWUP","language":language}
                result["context_binding"]={"mode":"new_subject","aspect":list(previous.aspect)}
                return result
            if previous.aspect in carried_aspects():
                kind,aspect=previous.aspect
                result=self._grounded({"topic":topic,"kind":kind,"aspect":aspect},
                                      topic,language,session,contextual=True,strict_topic=True)
                result["context_binding"]={"mode":"new_subject","aspect":list(previous.aspect)}
                return result
            return self.reply("Please ask the full question." if en else "Napíš, prosím, celú otázku.",
                              language,"CONTEXT_REQUIRED",status="NEEDS_CLARIFICATION")
        from .documented_names import lookup as documented_name, notation_warning
        from .topic_resolution import original_term
        bare_term = text.strip('?"„“” ').strip()
        input_repair = None
        # A bare documented name uses the same audited definition path.
        if question is None and documented_name(bare_term, language, ("what", "definition")):
            question = {"topic": bare_term, "kind": "what", "aspect": "definition"}
        documented_definition = (question is not None and question["aspect"] == "definition"
                                 and question["topic"] is not None and documented_name(
                                     original_term(text, question["topic"]).strip('?"„“” '),
                                     language, ("what", "definition"), include_elements=True))
        if question is not None and question["aspect"] == "definition" and question["topic"]:
            raw_term = original_term(text, question["topic"]).strip('?"„“” ')
            documented_definition = (documented_definition or bool(notation_warning(raw_term, language, ("what", "definition"))))
        if thematic:
            # A thematic question is not a request about the addressee; it
            # replaces any earlier self-description clarification.
            session.pending_self = False
        else:
            own = self._self_answer(text, norm, language, session)
            if own is not None:
                return own
        graph = self.runtime.kg_en if en else self.runtime.kg_sk
        # Keep punctuation that belongs to a qualified name. Never pass a
        # malformed qualifier or an ambiguous bare stem to legacy Envoy.
        if question and question["topic"]:
            from .topic_resolution import (
                QUALIFIER, balanced_parentheses, qualified_candidates, surface, exact, has_alias_edge,
            )
            from .question_answering import _QUOTES
            from runtime5.TECHNIC import _edges

            topic = original_term(text, question["topic"]).strip(_QUOTES).strip()
            has_parentheses = "(" in topic or ")" in topic
            plain_definition = (question["aspect"] == "definition" and not repaired_question
                                and not thematic and not documented_definition)
            if has_parentheses or plain_definition:
                try:
                    entities, edges = knowledge_view(graph, language), _edges(graph)
                    if plain_definition:
                        from .question_answering import reference_topic_view
                        entities=reference_topic_view(entities,graph,language,topic)
                    if has_parentheses and not balanced_parentheses(topic):
                        closed = topic + ")"
                        exact_candidates = [entity for entity in entities
                                            if exact(entity) == surface(closed, language)]
                        if (not balanced_parentheses(closed)
                                or not QUALIFIER.fullmatch(surface(closed, language))
                                or len(exact_candidates) != 1
                                or has_alias_edge(closed, edges, language)):
                            self._clear_pending()
                            session.pending_tool = session.pending_directory = None
                            session.answer = {}
                            return self.reply(
                                "Please enter the full name with matching parentheses." if en else
                                "Nap\u00ed\u0161 cel\u00fd n\u00e1zov s oboma z\u00e1tvorkami.",
                                language, "GROUNDED_QUESTION", status="NEEDS_CLARIFICATION")
                        input_repair = {"input_topic": topic, "resolved_topic": exact_candidates[0]}
                        question = {**question, "topic": closed}
                        topic = closed
                    if plain_definition and not has_parentheses:
                        matches, guessed = find_question_topics(topic, entities, edges, language)
                        known_alias = has_alias_edge(topic, edges, language)
                        # Before the legacy Envoy fallback, recognize a unique
                        # forward grammatical form of a real local label.
                        if (not matches or guessed) and not known_alias:
                            from .grammar_forms import graph_form_matches
                            form_hits = graph_form_matches(topic,entities,edges,language,"definition")
                            if form_hits:
                                matches, guessed = list(form_hits), False
                        if (not matches or guessed) and not known_alias:
                            choices = qualified_candidates(topic, entities, language)
                            if choices:
                                self._clear_pending()
                                session.pending_tool = session.pending_directory = None
                                session.answer = {}
                                return self.reply(
                                    ("Please specify the full name: " if en else
                                     "Spresni cel\u00fd n\u00e1zov: ") + ", ".join(choices) + ".",
                                    language, "GROUNDED_QUESTION",
                                    status="AMBIGUOUS" if len(choices) > 1 else "NEEDS_CLARIFICATION",
                                    candidates=choices)
                        if not matches and not known_alias:
                            question = None
                except (OSError, ValueError, TypeError, AttributeError):
                    pass  # The audited handler fails closed if evidence is unreadable.
        contextual = question is not None and question["topic"] is None
        if norm in self.FOLLOW:
            return self._follow(self.FOLLOW[norm], language, session, text, previous)

        if contextual:
            session.pending_tool = session.pending_directory = None
            session.pending_topic_clarification = None
            self._clear_pending()
            if question["aspect"] == "general" and previous and previous.aspect:
                prior=previous.aspect[1]
                if ("why",prior) in carried_aspects():
                    question={**question,"aspect":prior}
            result=self._grounded(question,text,language,session,contextual=True,
                                  context_entity=previous.entity if previous else None)
            result["context_binding"]={"mode":"same_subject","aspect":[question["kind"],question["aspect"]]}
            return result

        yes = norm == ("yes" if en else "ano")
        no = norm == ("no" if en else "nie")
        if norm in {"ok", "y", "n", "confirm", "potvrdzujem", "ano", "yes", "no", "nie"} and not (yes or no):
            return self.reply("Confirm with YES or NO in this session." if en else
                              "V tejto relácii potvrď slovom ÁNO alebo NIE.", language, "CONFIRMATION_CLARIFY")
        if session.pending_tool is not None and (yes or no):
            command, session.pending_tool = session.pending_tool, None
            if no:
                return self.reply("Cancelled." if en else "Zrušené.", language, "TOOL_CANCELLED")
            if self._directory() != session.pending_directory:
                return self.reply("The working directory changed. Submit the command again." if en else
                                  "Pracovný priečinok sa zmenil. Zadaj príkaz znova.", language,
                                  "TOOL_CONTEXT_CHANGED", status="ERROR")
            return self._tool(command, language)
        command = self.tool_command(text)
        if command is None and data.get("channel") == "terminal":
            # Native terminal syntax remains supported; natural questions go to KG.
            first = text.split(maxsplit=1)[0].lower()
            if first in self.READ_ONLY | {"write", "save_template", "template", "python", "py", "git", "pip",
                                           "run", "exec", "cd", "mkdir", "touch", "rm", "shutdown", "echo", "clear"}:
                command = text
        if command is not None:
            session.pending_tool = None
            self._clear_pending()
            first = command.split(maxsplit=1)[0].lower() if command.strip() else ""
            if first in self.READ_ONLY:
                return self._tool(command, language)
            session.pending_tool = command
            session.pending_directory = self._directory()
            return self.reply(("Run this exact terminal command?\n" if en else "Spustiť tento presný príkaz terminálu?\n") +
                              command + ("\n[YES/NO]" if en else "\n[ÁNO/NIE]"), language,
                              "TOOL_CONFIRMATION", status="pending_confirmation", command=command)
        if (yes or no) and not any(getattr(self.runtime, name, None) for name in self.STATE[:6]):
            return self.reply("No pending request in this session." if en else "V tejto relácii nič nečaká na potvrdenie.",
                              language, "NO_PENDING_REQUEST")
        session.pending_tool = None
        if not (yes or no):
            # A new request replaces the old Envoy proposal; a subsequent YES
            # must never authorize a search for a topic the user has left.
            self.runtime._awaiting_envoy_confirmation = False
            self.runtime._envoy_confirmation_expires = None
            self.runtime.last_queried_entity = None
            self.runtime.last_queried_raw_input = None
            self.runtime.last_queried_attribute = None
        if question:
            # Clear stale learning confirmations, select the language graph,
            # and preserve the requested aspect across alias resolution.
            self._clear_pending()
            result = self._grounded(question, text, language, session)
            if input_repair is not None:
                result["input_repair"] = input_repair
            return result
        graph = self.runtime.kg_en if en else self.runtime.kg_sk
        definition = re.fullmatch(r"(?:co je|kto je|what is|who is) (.+)", norm)
        if definition:
            from runtime5.TECHNIC import _edges
            from .question_answering import resolve_topic

            matches = resolve_topic(definition[1], graph.entities, _edges(graph), language)
            if len(matches) > 1:
                session.answer = {}
                return self.reply(
                    ("Ambiguous name. Please specify: " if en else "Nejednoznačný názov. Spresni: ")
                    + ", ".join(matches) + ".", language, "GROUNDED_QUESTION", status="AMBIGUOUS")
        if re.fullmatch(r"[0-9]+",text.strip()):
            # A bare number without a live choice is not a request to learn
            # or search the web. Keep invalid/stale selections fail-closed.
            self._clear_pending()
            return self.reply("No active numbered choice. Please ask a question." if en else
                              "Žiadna aktívna číslovaná voľba. Zadaj otázku.",
                              language,"NO_PENDING_REQUEST",status="NEEDS_CLARIFICATION")
        result = self.runtime._process_legacy({**data, "language": language})
        if isinstance(result, dict):
            result = dict(result)
            result["inspektor"] = {"intent": "RUNTIME", "language": language}
            entity = result.get("entity") or result.get("dispatcher_result", {}).get("entity")
            options = result.pop("envoy_choices", ())
            if result.get("status") == "NEEDS_CLARIFICATION" and options and entity:
                from runtime5.envoy_meanings import TTL, prompt_options
                session.pending_envoy_meanings = (entity, tuple(options), monotonic() + TTL)
                return self.reply(prompt_options(entity, options, language), language,
                                  "ENVOY_MEANING_CHOICE", status="NEEDS_CLARIFICATION",
                                  unverified_meaning_sources=[{"title":row["title"],"url":row["url"]} for row in options
                                                              if row.get("candidate_only") and row.get("url")])
            if not (yes or no):
                session.answer = {}
            if (result.get("status") == "OK" and entity and not (yes or no)
                    and re.match(r"^(?:co|kto|ako|preco|kde|ake|aku|what|who|how|why|where|tell|povedz)\b", norm)
                    and not any(getattr(self.runtime, n, None) for n in self.STATE[:5])
                    and not self.runtime._awaiting_envoy_confirmation):
                if entity in graph.entities:
                    session.answer = {"input": text, "entity": entity,
                                      "message": result.get("message", result.get("response", ""))}
        return result

    def _envoy_meaning_turn(self, text, language, session):
        from time import monotonic
        from runtime5.envoy_aspects import exact_source
        from runtime5.envoy_meanings import TTL, prompt_lookup, prompt_options, select_option

        en = language == "EN"
        cancel = text.casefold() == ("no" if en else "nie")
        confirm = text.casefold() in ({"yes"} if en else {"ano", "áno"})
        meanings = session.pending_envoy_meanings
        selected = session.pending_envoy_meaning_lookup
        session.pending_envoy_meanings = session.pending_envoy_meaning_lookup = None
        now = monotonic()
        if selected and selected[2] >= now:
            topic, row, _ = selected
            if cancel:
                return self.reply("Canceled." if en else "Zrušené.", language, "ENVOY_MEANING_CANCELLED")
            if confirm:
                result = self.runtime.envoy_execution_layer.execute({
                    "entity": "envoy://local/" + row["title"], "language": language,
                    "user_approved": True, "targeted_aspect": "definition",
                })
                payload = result.get("normalized") or {}
                source, excerpt = payload.get("provenance"), payload.get("excerpt")
                if (result.get("status") == "envoy-success" and isinstance(excerpt, str)
                        and excerpt.strip() and exact_source(source, row["title"], language)):
                    from .envoy_write_guard import make_sense, _result, _source_valid
                    if _source_valid(source,row["title"],language):
                        candidate=make_sense(row["title"],{"title":row["title"],"summary":excerpt,
                            "provenance":source,"scope_kind":"selected"},language)
                        if candidate is not None:
                            session.selected_envoy_meaning = (topic, row["title"], now + 300)
                            if normalize(topic)!=normalize(row["title"]):
                                return _result(candidate,language)
                            # Bare exact title among competing senses remains
                            # a reviewed remote preview, never a graph write.
                            note = ("Unverified article preview; nothing was saved.\n" if en else
                                    "Neoverený náhľad článku; nič som neuložil.\n")
                            return self.reply(note+excerpt, language, "ENVOY_MEANING_ANSWER",
                                              entity=row["title"].casefold(), response_source="wikipedia_envoy",
                                              article_provenance=source)
                message = ("I could not verify a complete definition for the selected meaning."
                           if en else "Pre vybraný význam som nenašiel úplnú doloženú definíciu.")
                return self.reply(message, language, "ENVOY_MEANING_NO_EVIDENCE", status="NOT_FOUND")
        if meanings and meanings[2] >= now:
            topic, options, expiry = meanings
            if cancel:
                return self.reply("Canceled." if en else "Zrušené.", language, "ENVOY_MEANING_CANCELLED")
            if choice := select_option(text, options, language):
                self._clear_pending()
                session.pending_tool = session.pending_directory = None
                session.pending_envoy_aspect = session.pending_claim_sources = None
                session.pending_envoy_meaning_lookup = (topic, choice, now + TTL)
                return self.reply(prompt_lookup(topic, choice, language), language,
                                  "ENVOY_MEANING_APPROVAL", status="ENVOY_PROPOSAL")
            if confirm or re.fullmatch(r"[0-9]+",text.strip()) or (len(text.split()) <= 3 and not re.search(r"[?:]", text)
                           and all(word.isalpha() for word in text.rstrip(".!").split())):
                session.pending_envoy_meanings = (topic, options, expiry)
                return self.reply(prompt_options(topic, options, language), language,
                                  "ENVOY_MEANING_CHOICE", status="NEEDS_CLARIFICATION",
                                  unverified_meaning_sources=[{"title":row["title"],"url":row["url"]} for row in options
                                                              if row.get("candidate_only") and row.get("url")])
        return None

    def _selected_meaning_count(self, text, language, session):
        """Use a chosen subject only for matching counts within this conversation."""
        from time import monotonic
        from runtime5.envoy_aspects import count_evidence, exact_source
        from .question_answering import answer_question, parse_input_question
        from .question_types import COUNT_LABELS
        from .topic_resolution import exact, spelling_equivalent, surface

        now = monotonic()
        en = language == "EN"
        chosen, pending = session.selected_envoy_meaning, session.pending_envoy_meaning_count
        session.pending_envoy_meaning_count = None
        if not chosen or chosen[2] < now:
            session.selected_envoy_meaning = None
            return None
        original, title, _ = chosen
        if pending and pending[1] >= now:
            aspect, _ = pending
            if text.casefold() == ("no" if en else "nie"):
                return self.reply("Canceled." if en else "Zrušené.", language, "ENVOY_MEANING_COUNT_CANCELLED")
            if text.casefold() in ({"yes"} if en else {"ano", "áno"}):
                result = self.runtime.envoy_execution_layer.execute({
                    "entity": "envoy://local/" + title, "language": language,
                    "user_approved": True, "targeted_aspect": aspect,
                })
                payload = result.get("normalized") or {}
                source, evidence = payload.get("provenance"), payload.get("count")
                if (result.get("status") == "envoy-success" and payload.get("aspect") == aspect
                        and isinstance(evidence, dict) and exact_source(source, title, language)
                        and count_evidence(title, evidence.get("sentence"), aspect, language) == evidence):
                    label = COUNT_LABELS[("what", aspect)][int(en)].capitalize()
                    message = f"{label} ({title}): {evidence['value']}."
                    if evidence["pairs"] is not None:
                        message += f" ({evidence['pairs']} × 2)"
                    # Carry only the validated property, not the value,
                    # subject, source, or consent, to the next turn.
                    from .conversation_context import ContextFrame
                    session.context_frame = ContextFrame(None,("what",aspect))
                    return self.reply(message, language, "ENVOY_MEANING_COUNT_ANSWER",
                                      entity=title.casefold(), response_source="wikipedia_envoy_count",
                                      article_provenance=source, count_evidence=evidence["sentence"])
                return self.reply(
                    "The selected article did not establish the requested count." if en else
                    "Vybraný článok nedokladá požadovaný počet. Číslo nebudem hádať.",
                    language, "ENVOY_MEANING_COUNT_NO_EVIDENCE", status="NOT_FOUND")
        question, _ = parse_input_question(text, language)
        if not en and (short := re.fullmatch(r"(?:a )?kolko ma (noh|kolies|sedadiel)", normalize(text))):
            question = {"kind": "what", "topic": None,
                        "aspect": {"noh": "leg_count", "kolies": "wheel_count", "sedadiel": "seat_count"}[short[1]]}
        if not question or (aspect := (question["kind"], question["aspect"])) not in COUNT_LABELS:
            session.selected_envoy_meaning = None
            return None
        requested = question["topic"]
        if requested and not any(spelling_equivalent(surface(requested, language), surface(item, language))
                                 for item in (original, title)):
            session.selected_envoy_meaning = None
            return None
        self._clear_pending()
        session.pending_envoy_aspect = session.pending_claim_sources = None
        session.pending_tool = session.pending_directory = None
        graph = self.runtime.kg_en if en else self.runtime.kg_sk
        local = answer_question(graph, {**question, "topic": title}, language,
                                raw_text=title, strict_topic=True)
        trace = local.get("audit_trace") or {}
        if trace.get("verdict") == "rejected" or local.get("status") == "AMBIGUOUS":
            local["inspektor"] = {"intent": "SELECTED_MEANING_COUNT", "language": language}
            return local
        if trace.get("verdict") == "audited" and exact(local.get("entity", "")) == exact(title):
            local["inspektor"] = {"intent": "SELECTED_MEANING_COUNT", "language": language}
            return local
        label = COUNT_LABELS[aspect][int(en)]
        session.pending_envoy_meaning_count = (aspect[1], now + 120)
        message = (f"I have no local evidence for the {label} of ‘{original}’. "
                   f"Look for it in ‘{title}’ via Envoy? [YES/NO]" if en else
                   f"Pre „{original}“ nemám doložený {label}. "
                   f"Dohľadať ho cez Envoy v článku „{title}“? [ÁNO/NIE]")
        return self.reply(message, language, "ENVOY_MEANING_COUNT_APPROVAL", status="ENVOY_PROPOSAL")

    def _grounded(self, question, text, language, session, *, contextual=False, clarifying=False, context_entity=None, strict_topic=False):
        from .question_answering import answer_question

        graph = self.runtime.kg_en if language == "EN" else self.runtime.kg_sk
        result = answer_question(graph, question, language, context_entity=context_entity, raw_text=text, strict_topic=strict_topic)
        from runtime5.envoy_meanings import material_form_uncertain
        from .targeted_envoy import public_claim
        if (not contextual and not clarifying and not strict_topic
                and (question.get("kind"),question.get("aspect"))==("what","definition")
                and (uncertain:=material_form_uncertain(result,language))):
            asked,known=uncertain
            session.answer={}
            # A different surface form must not silently become the known
            # material. Explicit approval sends only the actual requested term.
            message=(f"I have local evidence for the material '{known}', but cannot identify '{asked}' with it safely."
                     if language=="EN" else f"Lokálne poznám materiál „{known}“, ale tvar „{asked}“ s ním neviem bezpečne stotožniť.")
            if public_claim(asked):
                self.runtime.last_queried_entity=asked
                self.runtime.last_queried_raw_input=asked
                self.runtime.last_queried_attribute=None
                self.runtime._arm_legacy_envoy()
                message += (f" Search the exact term '{asked}' via Envoy? [YES/NO]" if language=="EN" else
                            f" Overiť presný pojem „{asked}“ cez Envoy? [ÁNO/NIE]")
                return self.reply(message,language,"ENVOY_SURFACE_PROPOSAL",status="ENVOY_PROPOSAL")
            return self.reply(message,language,"GROUNDED_QUESTION",status="NEEDS_CLARIFICATION")
        from .targeted_envoy import offer, ASPECTS
        pending = None if clarifying else offer(self.runtime, graph, result, question, text)
        if "alias_topic_mismatch" in ((result.get("audit_trace") or {}).get("gaps") or ()):
            if clarifying:
                result["message"] = (
                    f"SIRIUS: I understand that you mean ‘{text}’, but I cannot verify a matching local record. Nothing was saved."
                    if language == "EN" else
                    f"SIRIUS: Rozumiem, že myslíš „{text}“, ale nemám k nemu spoľahlivo priradený miestny záznam. Nič som neuložil.")
            else:
                session.pending_topic_clarification = dict(question)
                # Accent folding can collapse distinct terms, e.g. šálka
                # (cup) and Salka (municipality). Show the two spellings;
                # a rejected alias is never a definition or identity proof.
                from .topic_resolution import exact
                trace = result["audit_trace"]
                asked, target = trace.get("requested_term"), trace.get("resolved_entity")
                if (language == "SK" and asked and target and exact(asked) != exact(target)
                        and normalize(asked) == normalize(target)):
                    result["candidates"] = [asked, target]
                    result["message"] = (
                        f"SIRIUS: Myslíš „{asked}“ alebo „{target}“? "
                        "Tieto heslá neviem bezpečne stotožniť. Napíš „Myslím …“.")
        if pending is not None:
            _, sk, en = ASPECTS[tuple(result["audit_trace"]["aspect"])]
            result["message"] += (f"\nSearch Wikipedia via Envoy for {en} for ‘{pending.entity}’? [YES/NO]"
                                  if language == "EN" else
                                  f"\nChceš cez Envoy na Wikipédii dohľadať {sk} pre pojem „{pending.entity}“? [ÁNO/NIE]")
            session.pending_envoy_aspect = pending
            result["status"] = "ENVOY_PROPOSAL"
        result["response"] = result["message"]
        result["inspektor"] = {"intent": "CONTEXT_FOLLOWUP" if contextual else "GROUNDED_QUESTION",
                               "language": language}
        session.answer = ({"input": text, "entity": result["entity"], "message": result["message"],
                           "question": result["question"], "evidence": result["evidence"],
                           "audit_trace": deepcopy(result.get("audit_trace"))}
                          if result.get("entity") else {})
        return result

    def _follow(self, intent, language, session, text, previous):
        en = language == "EN"
        entity = previous.entity if previous else None
        if not entity:
            return self.reply("Which topic do you mean? Please name it." if en else "O ktorej téme hovoríme? Napíš prosím pojem.", language, "CONTEXT_FOLLOWUP")
        aspect = {"simplify": "simple", "example": "examples", "more": "overview"}[intent]
        self._clear_pending()
        return self._grounded({"topic": None, "kind": "what", "aspect": aspect}, text,
                              language, session, contextual=True, context_entity=entity)
