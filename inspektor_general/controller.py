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


class InspectorGeneral:
    # The old runtime stores confirmation state on itself. Save/restore it per
    # session under one lock; never let a different channel consume approval.
    STATE = ("_pending_knowledge_facts", "_pending_habitat_choice", "_pending_comparison",
             "_pending_usage_fact", "_awaiting_envoy_confirmation", "last_queried_entity",
             "last_queried_raw_input", "last_queried_attribute")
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
               "odkial si cerpal informacie", "ukaz zdroj", "zobraz zdroj"},
        "EN": {"why this answer", "where did you get that",
               "where did you get that from", "where did this come from", "what is the source",
               "what's the source", "what source did you use", "what did you base that on",
               "show source", "show the source"},
    }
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

    @staticmethod
    def self_question(norm):
        identity = (
            r"(?:kto|co) (?:vlastne )?si(?: ty)?",
            r"(?:k comu|ku comu|s cim) (?:ta|teba) (?:(?:mam|mozem|mozeme) )?(?:porovnat|prirovnat)",
            r"s cim sa das (?:porovnat|prirovnat)",
            r"comu sa podobas",
            r"(?:who|what) are you",
            r"what (?:can|should) i compare you (?:to|with)",
            r"what are you comparable to",
            r"(?:si|are you)(?: an?)? llm",
        )
        if any(re.fullmatch(pattern, norm) for pattern in identity):
            return "SELF_DESCRIPTION"
        # Recognize an unresolved question directed at the assistant, rather
        # than inventing a KG entity out of its wording. Do not match 'si':
        # it is also the chemical symbol for silicon.
        question = re.match(r"^(?:co|kto|ako|aky|aka|ake|preco|k comu|s cim|what|who|how|why|are|do|can)\b", norm)
        pronoun = re.search(r"\b(?:ta|teba|ty|ti|tvoj|tvoja|tvoje|you|your)\b", norm)
        return "SELF_CLARIFY" if question and pronoun else None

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
        norm = normalize(text)
        with self.lock:
            if key not in self.sessions and len(self.sessions) >= 64:
                return self.reply("Session capacity reached." if en else "Kapacita relácií je naplnená.",
                                  language, "CAPACITY", status="ERROR")
            session = self.sessions.setdefault(key, ConversationSession())
            self._load(session)
            try:
                if norm in self.SOURCE_QUESTIONS[language]:
                    message = session.last_source_details or (
                        "No previous answer in this session." if en else
                        "V tejto relácii ešte nemám predchádzajúcu odpoveď.")
                    extra = {"audit_trace": deepcopy(session.last_source_trace)} if session.last_source_trace else {}
                    return self.reply(message, language, "PROVENANCE", source_details=message, **extra)
                result = self._process(data, text, norm, language, session)
                if isinstance(result, dict):
                    from .general import describe_response
                    details = describe_response(result, language)
                    result = {**result, "source_details": details}
                    session.last_source_details = details
                    session.last_source_trace = deepcopy(result.get("audit_trace"))
                return result
            finally:
                self._save(session)

    def _process(self, data, text, norm, language, session):
        from .question_answering import parse_input_question, knowledge_view, find_question_topics

        en = language == "EN"
        if not text:
            return self.reply("Please enter a question." if en else "Napíš otázku alebo požiadavku.", language, "EMPTY")
        social = self.ALIASES.get(norm, norm)
        if social in self.SOCIAL:
            return self.reply(self.SOCIAL[social][int(en)], language, "SOCIAL_CHITCHAT")
        if norm in {"co dokazes", "co vies robit", "what can you do", "inspektor", "inspektor general"}:
            return self.reply(
                ("I can discuss stored topics, compare them, handle existing learning confirmations, and use terminal tools. "
                 "Try: list files; read file name.py; check syntax name.py; terminal: help. "
                 "General autonomous programming is not implemented.") if en else
                ("Viem odpovedať z uložených poznatkov, porovnávať pojmy, spracovať existujúce potvrdenia učenia a použiť nástroje terminálu. "
                 "Skús: vypíš súbory; prečítaj názov.py; skontroluj syntax názov.py; terminál: help. "
                 "Všeobecné samostatné programovanie zatiaľ nie je implementované."), language, "CAPABILITIES")
        question, repaired_question = parse_input_question(text, language)
        graph = self.runtime.kg_en if en else self.runtime.kg_sk
        # Preserve the existing approval flow for completely unknown definitions.
        if question and question['aspect'] == 'definition' and not repaired_question:
            from runtime5.TECHNIC import _edges
            from .topic_resolution import has_alias_edge
            try:
                edges = _edges(graph)
                matches = find_question_topics(question['topic'], knowledge_view(graph, language), edges, language)[0]
                known_alias = has_alias_edge(question['topic'], edges, language)
            except (OSError, ValueError, TypeError, AttributeError):
                # Allow _grounded to fail closed, not to trigger legacy ENVOY.
                pass
            else:
                if not matches and not known_alias:
                    question = None
        contextual = question is not None and question["topic"] is None
        self_intent = None if contextual else self.self_question(norm)
        if self_intent:
            session.answer = {}
            self.runtime._awaiting_envoy_confirmation = False
            self.runtime.last_queried_entity = None
            self.runtime.last_queried_raw_input = None
            self.runtime.last_queried_attribute = None
            if self_intent == "SELF_DESCRIPTION":
                message = ("You can compare me to a local knowledge and tool assistant. "
                           "I use a knowledge graph, rules and supported commands. "
                           "Inspector General coordinates these functions. I do not yet have "
                           "the general conversational understanding of an LLM or autonomous programming abilities like Codex.") if en else (
                           "Môžeš ma prirovnať k lokálnemu znalostnému a nástrojovému asistentovi. "
                           "Pracujem so znalostným grafom, pravidlami a podporovanými príkazmi. "
                           "INŠPEKTOR GENERÁL tieto funkcie koordinuje. Všeobecné porozumenie rozhovoru "
                           "ako pri LLM ani samostatné programovanie ako Codex zatiaľ nemám.")
            else:
                message = ("You are asking about me, but I do not yet understand this wording. "
                           "Do you mean my abilities, my operation, or a comparison with another assistant?") if en else (
                           "Pýtaš sa na mňa, ale tejto formulácii ešte nerozumiem. "
                           "Myslíš moje schopnosti, spôsob fungovania alebo porovnanie s iným asistentom?")
            return self.reply(message, language, self_intent)
        if norm in self.FOLLOW:
            return self._follow(self.FOLLOW[norm], language, session, text)

        if contextual:
            session.pending_tool = None
            self._clear_pending()
            if question["aspect"] == "general":
                question["aspect"] = session.answer.get("question", {}).get("aspect", "general")
            return self._grounded(question, text, language, session, contextual=True)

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
        if re.match(r"^(?:oprav|naprogramuj|fix|implement|execute|spusti)\b", norm):
            session.pending_tool = None
            self._clear_pending()
            return self.reply("I need a supported explicit command or a more specific request. Try terminal: help." if en else
                              "Potrebujem konkrétny podporovaný príkaz alebo spresnenie požiadavky. Skús terminál: help.",
                              language, "UNSUPPORTED_ACTION", status="NOT_SUPPORTED")
        if (yes or no) and not any(getattr(self.runtime, name, None) for name in self.STATE[:6]):
            return self.reply("No pending request in this session." if en else "V tejto relácii nič nečaká na potvrdenie.",
                              language, "NO_PENDING_REQUEST")
        session.pending_tool = None
        if not (yes or no):
            # A new request replaces the old Envoy proposal; a subsequent YES
            # must never authorize a search for a topic the user has left.
            self.runtime._awaiting_envoy_confirmation = False
            self.runtime.last_queried_entity = None
            self.runtime.last_queried_raw_input = None
            self.runtime.last_queried_attribute = None
        if question:
            # Clear stale learning confirmations, select the language graph,
            # and preserve the requested aspect across alias resolution.
            self._clear_pending()
            return self._grounded(question, text, language, session)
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
        result = self.runtime._process_legacy({**data, "language": language})
        if isinstance(result, dict):
            result = dict(result)
            result["inspektor"] = {"intent": "RUNTIME", "language": language}
            entity = result.get("entity") or result.get("dispatcher_result", {}).get("entity")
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

    def _grounded(self, question, text, language, session, *, contextual=False):
        from .question_answering import answer_question

        graph = self.runtime.kg_en if language == "EN" else self.runtime.kg_sk
        context_entity = session.answer.get("entity") if contextual else None
        result = answer_question(graph, question, language, context_entity=context_entity, raw_text=text)
        result["response"] = result["message"]
        result["inspektor"] = {"intent": "CONTEXT_FOLLOWUP" if contextual else "GROUNDED_QUESTION",
                               "language": language}
        session.answer = ({"input": text, "entity": result["entity"], "message": result["message"],
                           "question": result["question"], "evidence": result["evidence"],
                           "audit_trace": deepcopy(result.get("audit_trace"))}
                          if result.get("entity") else {})
        return result

    def _follow(self, intent, language, session, text):
        en = language == "EN"
        entity = session.answer.get("entity")
        if not entity:
            return self.reply("Which topic do you mean? Please name it." if en else "O ktorej téme hovoríme? Napíš prosím pojem.", language, "CONTEXT_FOLLOWUP")
        aspect = {"simplify": "simple", "example": "examples", "more": "overview"}[intent]
        self._clear_pending()
        return self._grounded({"topic": None, "kind": "what", "aspect": aspect}, text,
                              language, session, contextual=True)
