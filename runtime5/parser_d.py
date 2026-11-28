import re
import unicodedata
from typing import Dict, Any, List


class ParserD_Devin:
    """
    NOVÝ Parser D – Local Devin Ready (SAFE MODE)
    """

    ACTION_MAP = {
        "OPEN": ["open", "otvor", "otvorit"],
        "CREATE": ["create", "vytvor", "sprav"],
        "FIX": ["fix", "oprav", "opravit"],
        "ANALYZE": ["analyzuj", "analyze", "skontroluj"],
        "PLAN": ["plan", "naplanuj", "urob", "urob plan"],
        "RUN": ["run", "spusti"],
        "EXECUTE": ["execute", "exec", "vykonaj", "vykonaj_task"],
        "INFO": ["info", "vysvetli", "co je"],
    }

    TARGET_MAP = {
        "PARSER": ["parser", "parserd", "parse"],
        "KG": ["kg", "knowledge", "graph"],
        "WORKFLOW": ["workflow", "engine", "wf"],
        "MODULE": ["modul", "module"],
        "FILE": ["subor", "file"],
    }

    TYPE_MAP = {
        "MODULE": ["parser", "workflow", "engine", "modul", "module"],
        "TASK": ["task", "uloha", "plan"],
        "ENTITY": ["entity", "entita"],
        "FILE": ["file", "subor"],
    }

    # --------------------------------------------------------
    # SANITIZÁCIA
    # --------------------------------------------------------
    def sanitize(self, text: str) -> str:
        if not text:
            return ""

        if any(x in text for x in ["\\", "/", ".json", ".txt", ".py", ":", "backups", "kg_backup"]):
            return text.lower()

        text = unicodedata.normalize("NFKD", text)
        text = "".join([c for c in text if not unicodedata.combining(c)])
        text = text.lower()
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    # --------------------------------------------------------
    # TOKENIZÁCIA
    # --------------------------------------------------------
    def tokenize(self, clean: str) -> List[str]:
        return clean.split(" ") if clean else []

    # --------------------------------------------------------
    # DETEKCIA KG INTENTOV
    # --------------------------------------------------------
    def detect_kg_intent(self, clean: str, tokens: List[str]) -> str:

        if clean.startswith("kg add "):
            return "kg.add"
        if clean.startswith("kg remove "):
            return "kg.remove"
        if clean.startswith("kg relations "):
            return "kg.relations"
        if clean.startswith("kg relation "):
            return "kg.relation"
        if clean.startswith("kg relate "):
            return "kg.relate"
        if clean.startswith("kg path "):
            return "kg.path"
        if clean.startswith("kg query "):
            return "kg.query"
        if clean.startswith("kg view "):
            return "kg.view"
        if clean.startswith("kg light "):
            return "kg.light"
        if clean.startswith("kg attributes "):
            return "kg.attributes"
        if clean.startswith("kg set "):
            return "kg.set"

        if clean == "kg":
            return "kg"

        return None

    # --------------------------------------------------------
    # DETEKCIA COMPARE
    # --------------------------------------------------------
    def detect_compare(self, tokens: List[str], clean: str):
        if not tokens:
            return None

        if tokens[0] in ("compare", "porovnaj", "cmp"):
            if len(tokens) >= 3:
                return {
                    "action": "compare",
                    "entity_a": tokens[1],
                    "entity_b": tokens[2],
                    "type": "COMPARE",
                    "confidence": 1.0
                }
            else:
                return {
                    "action": "compare",
                    "error": "Missing second entity",
                    "type": "COMPARE",
                    "confidence": 0.5
                }

        return None

    # --------------------------------------------------------
    # DETEKCIA VŠEOBECNEJ AKCIE
    # --------------------------------------------------------
    def detect_action(self, tokens: List[str]) -> str:
        for token in tokens:
            for action, synonyms in self.ACTION_MAP.items():
                if token in synonyms:
                    return action
        return "UNKNOWN"

    # --------------------------------------------------------
    # DETEKCIA TARGETU
    # --------------------------------------------------------
    def detect_target(self, tokens: List[str]) -> str:

        if "modul" in tokens:
            idx = tokens.index("modul")
            if idx + 1 < len(tokens):
                return tokens[idx + 1].upper()

        if "module" in tokens:
            idx = tokens.index("module")
            if idx + 1 < len(tokens):
                return tokens[idx + 1].upper()

        if "subor" in tokens:
            idx = tokens.index("subor")
            if idx + 1 < len(tokens):
                return tokens[idx + 1]

        for token in tokens:
            for target, synonyms in self.TARGET_MAP.items():
                if token in synonyms:
                    return target

        if len(tokens) > 1:
            return tokens[-1].upper()

        return "UNKNOWN"

    # --------------------------------------------------------
    # DETEKCIA TYPE
    # --------------------------------------------------------
    def detect_type(self, tokens: List[str]) -> str:
        for token in tokens:
            for type_, synonyms in self.TYPE_MAP.items():
                if token in synonyms:
                    return type_
        return "UNKNOWN"

    # --------------------------------------------------------
    # HLAVNÁ FUNKCIA PARSOVANIA
    # --------------------------------------------------------
    def parse(self, text: str) -> Dict[str, Any]:

        if any(x in text for x in ["\\", "/", ".json", ".txt", ".py", ":", "backups", "kg_backup"]):
            return {
                "raw": text,
                "clean": text,
                "tokens": text.split(),
                "action": "RAW",
                "target": None,
                "type": "RAW",
                "confidence": 1.0,
            }

        clean = self.sanitize(text)
        tokens = self.tokenize(clean)

        # --------------------------------------------------------
        # KG INTENTY
        # --------------------------------------------------------
        kg_intent = self.detect_kg_intent(clean, tokens)

        if kg_intent:

            # ⭐ KG_ADD → entita = tokens[2]
            if kg_intent == "kg.add":
                entity = tokens[2] if len(tokens) > 2 else None
                return {
                    "raw": text,
                    "clean": clean,
                    "tokens": tokens,
                    "action": "kg.add",
                    "target": entity,
                    "type": "KG",
                    "confidence": 1.0,
                }

            # ⭐ KG_ATTRIBUTES → entita = tokens[2]
            if kg_intent == "kg.attributes":
                entity = tokens[2] if len(tokens) > 2 else None
                return {
                    "raw": text,
                    "clean": clean,
                    "tokens": tokens,
                    "action": "kg.attributes",
                    "target": entity,
                    "type": "KG",
                    "confidence": 1.0,
                }

            # ⭐ KG_SET → entity, key, value
            if kg_intent == "kg.set":
                entity = tokens[2] if len(tokens) > 2 else None
                key = tokens[3] if len(tokens) > 3 else None
                value = tokens[4] if len(tokens) > 4 else None

                return {
                    "raw": text,
                    "clean": clean,
                    "tokens": tokens,
                    "action": "kg.set",
                    "target": entity,
                    "key": key,
                    "value": value,
                    "type": "KG",
                    "confidence": 1.0,
                }

            # ⭐ ostatné KG príkazy → target = posledný token
            entity = tokens[-1] if len(tokens) > 1 else None

            return {
                "raw": text,
                "clean": clean,
                "tokens": tokens,
                "action": kg_intent,
                "target": entity,
                "type": "KG",
                "confidence": 1.0,
            }

        # --------------------------------------------------------
        # COMPARE
        # --------------------------------------------------------
        compare = self.detect_compare(tokens, clean)
        if compare:
            compare["raw"] = text
            compare["clean"] = clean
            compare["tokens"] = tokens
            return compare

        # --------------------------------------------------------
        # VŠEOBECNÉ AKCIE
        # --------------------------------------------------------
        action = self.detect_action(tokens)
        target = self.detect_target(tokens)
        type_ = self.detect_type(tokens)

        return {
            "raw": text,
            "clean": clean,
            "tokens": tokens,
            "action": action,
            "target": target,
            "type": type_,
            "confidence": 1.0 if action != "UNKNOWN" else 0.5,
        }
