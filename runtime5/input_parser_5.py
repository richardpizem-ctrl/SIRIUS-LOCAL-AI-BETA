# runtime5/input_parser_5.py
import re
import shlex
import unicodedata
from runtime5.logging_5 import log5
from runtime5.grammar_engine import GrammarEngine

RESERVED_WORDS = {
    "kg", "reason", "envoy", "system", "workflow", "runtime",
    "compare", "fetch", "why", "set", "get", "unset", "add",
    "delete", "remove", "exists", "list", "stats",
}

OPEN_KEYWORDS = {
    "otvor", "otvoriť", "otvorit", "otváraj", "otvaraj", "open",
    "spust", "spusti", "spusť", "spustiť", "spustit", "spúšťaj", "spustaj",
    "start", "run", "launch", "execute", "zapni", "zapnúť", "zapnut",
    "zapínaj", "zapinaj", "ukaz", "ukáž", "zobraz", "zobraziť", "zobrazit",
    "show", "nahod", "nahoď", "odpal", "odpál",
}

QUESTION_WORDS = {
    "kto", "koho", "komu", "čím", "cim", "čo", "co", "kde", "kam", "kedy",
    "prečo", "preco", "ako", "aká", "aka", "aký", "aky", "aké", "ake",
    "akú", "aku", "akých", "akych", "akého", "akeho", "ktorá", "ktora",
    "ktorý", "ktory", "ktoré", "ktore", "koľko", "kolko", "odkiaľ", "odkial",
    "what", "who", "where", "when", "why", "how", "which"
}


class InputParser5:
    """Input Parser 5.x (Modern Architecture)

    Univerzálna sémantická extrakcia s čistou gramatikou a diakritikou:
    - Kanonické nominatívne tvary (dĺžne, mäkčene, zhoda prídavných mien)
    - Algoritmická lematizácia slovenských gramatických pádov bez nutnosti manuálneho kŕmenia
    - Ochrana pomnožných mien (šaty, nohavice, dvere) pred komolením na singulár
    - Presné rozlišovanie medzi výrobou remesla (vyraba), surovinami (vyraba_sa_z) a výstavbou (stavia_sa_z)
    - Separácia definičných dotazov (Čo je X / Kto je X -> kg.query) od relačných väzieb
    - Podpora príkazu pre mazanie entít a relácií (kg.delete, kg.remove_relation)
    - Ochrana pred uložením opytovacích zámen a preklepov ako nových entít
    - Integrácia GrammarEngine pre presnú extrakciu vetných členov a zvratných slovies
    """

    KNOWN_ENTITY_FIXES = {
        # Zvieratá a živá príroda
        "mys": "myš",
        "mysi": "myš",
        "myši": "myš",
        "macka": "mačka",
        "macku": "mačka",
        "kocka": "mačka",
        "pes": "pes",
        "psa": "pes",
        "slon": "slon",
        "slona": "slon",
        "slony": "slon",
        "korytnacka": "korytnačka",
        "zralok": "žralok",
        "tucniak": "tučniak",
        "vtakopysk": "vtákopysk",
        "selma": "šelma",
        "zviera": "zviera",
        "cicavec": "cicavec",
        "hlodavec": "hlodavec",
        # Audio / Video & Technika
        "mixazny pult": "mixážny pult",
        "mixazna pult": "mixážny pult",
        "mixazne pulty": "mixážny pult",
        "mixazny": "mixážny",
        "mixazna": "mixážny",
        "pult": "pult",
        # Profesie & nástroje
        "stolar": "stolár",
        "tesar": "tesár",
        "kovac": "kováč",
        "hrnciar": "hrnčiar",
        "hrnciarstvo": "hrnčiarstvo",
        "sekera": "sekera",
        "sekeru": "sekera",
        "tesarska": "tesárska",
        "tesarsku": "tesárska",
        "kladivo": "kladivo",
        "pila": "píla",
        "hoblik": "hoblík",
        "freza": "fréza",
        "bruska": "brúska",
        # Textil & odevy
        "saty": "šaty",
        "nohavice": "nohavice",
        "dvere": "dvere",
        "noznice": "nožnice",
        "hodvab": "hodváb",
        "latka": "látka",
        "odev": "odev",
        "lan": "ľan",
        # Základné stavebné materiály
        "drevo": "drevo",
        "tehla": "tehla",
        "beton": "betón",
        "kamen": "kameň",
        "ocel": "oceľ",
        "sklo": "sklo",
        "plech": "plech",
        "kov": "kov",
        "hlinik": "hliník",
        "med": "meď",
        "zinok": "zinok",
        "plast": "plast",
        # Šikmé strechy a krov
        "dom": "dom",
        "mur": "múr",
        "priecka": "priečka",
        "strecha": "strecha",
        "krov": "krov",
        "krokva": "krokva",
        "pomurnica": "pomúrnica",
        "kontralata": "kontralata",
        "latovanie": "latovanie",
        "skridla": "škridla",
        "sindel": "šindeľ",
        "parozabrana": "parozábrana",
        "tepelna izolacia": "tepelná izolácia",
        # Ploché strechy, klampiarske prvky a podklady
        "plocha strecha": "plochá strecha",
        "spadovy beton": "spádový betón",
        "zelezobetonova doska": "železobetónová doska",
        "hydroizolacia": "hydroizolácia",
        "asfaltovany pas": "asfaltovaný pás",
        "lepenka": "asfaltovaný pás",
        "parapet": "parapet",
        "odkvap": "odkvap",
        "zlab": "žľab",
        "odkvapovy plech": "odkvapový plech",
        "odvodnovaci zlab": "odvodňovací žľab",
        # Remeselné výrobky
        "keramika": "keramika",
        "keramiku": "keramika",
        "dzban": "džbán",
        "dzbany": "džbán",
        "miska": "miska",
        "misky": "miska",
        "podkova": "podkova",
        "podkovy": "podkova",
        "brana": "brána",
        "brany": "brána",
        "naradie": "náradie",
        "nastroj": "nástroj",
        "nastroje": "nástroje",
        # Gramatické spojky a komponenty
        "sucast": "súčasť",
        "cast": "časť",
    }

    def __init__(self):
        log5("[InputParser5] Initialized Universal Input Parser 5.x with Grammar Engine")
        self.grammar = GrammarEngine()

    def _strip_accents(self, text: str) -> str:
        if not isinstance(text, str):
            return ""
        return "".join(
            c for c in unicodedata.normalize("NFD", text)
            if unicodedata.category(c) != "Mn"
        )

    def _strip_articles(self, phrase: str) -> str:
        if not phrase:
            return ""
        clean = phrase.strip()
        for art in ("a ", "an ", "the "):
            if clean.lower().startswith(art):
                return clean[len(art):].strip()
        return clean

    def _strip_fillers(self, phrase: str) -> str:
        if not phrase:
            return ""
        p = phrase.strip()
        return re.sub(r"^(?:aj|tiez|tiež|zaroven|zaroveň|also|as\s+well\s+as)\s+", "", p, flags=re.IGNORECASE).strip()

    def _normalize(self, text: str) -> str:
        if not isinstance(text, str):
            return ""
        cleaned = text.replace("“", "").replace("”", "").replace('"', "").replace("'", "")
        cleaned = self._strip_accents(cleaned).strip().lower()
        return " ".join(cleaned.split())

    def _tokenize(self, text: str):
        if not isinstance(text, str):
            return []
        cleaned = text.replace("“", "").replace("”", "").replace('"', "").replace("'", "").strip()
        return cleaned.split() if cleaned else []

    def _smart_split(self, text: str):
        if not isinstance(text, str):
            return []
        cleaned = text.replace("“", '"').replace("”", '"')
        try:
            return shlex.split(cleaned)
        except ValueError:
            return cleaned.split()

    def _is_reserved(self, name: str) -> bool:
        if not isinstance(name, str):
            return False
        n = self._normalize(name)
        return n in RESERVED_WORDS or n in QUESTION_WORDS or n.startswith(("kg ", "kg.", "reason ", "reason.", "set "))

    def _is_noise_or_path(self, text: str) -> bool:
        if not isinstance(text, str):
            return True
        t = self._normalize(text)
        if any(c in t for c in (":", "\\", "/")):
            return True
        return t in {"help", "ls", "dir", "pwd", "cd"}

    def _derive_singular(self, word: str) -> str:
        w = self._strip_articles(self._normalize(word))
        if not w:
            return ""
        if len(w) <= 3:
            return self.KNOWN_ENTITY_FIXES.get(w, w)
        if w in self.KNOWN_ENTITY_FIXES:
            return self.KNOWN_ENTITY_FIXES[w]

        if w.endswith("na") and len(w) > 4:
            base = w[:-2] + "ny"
            return self.KNOWN_ENTITY_FIXES.get(base, base)
        if w.endswith("ne") and len(w) > 4:
            base = w[:-2] + "ny"
            return self.KNOWN_ENTITY_FIXES.get(base, base)

        if w in {"saty", "nohavice", "dvere", "noznice", "pluca", "kiahne"}:
            return self.KNOWN_ENTITY_FIXES.get(w, w)

        if w in {"krov", "kov", "strom", "dvor", "sucast", "cast", "beton", "plech", "parapet", "zlab", "odkvap", "mur", "mys", "pes", "slon", "vlk", "rys", "pult"}:
            return self.KNOWN_ENTITY_FIXES.get(w, w)

        if w.endswith("eho") and len(w) > 5:
            base = w[:-3] + "y"
            return self.KNOWN_ENTITY_FIXES.get(base, base)

        if w.endswith("ej") and len(w) > 4:
            base = w[:-2] + "a"
            return self.KNOWN_ENTITY_FIXES.get(base, base)

        if w.endswith("ou") and len(w) > 4:
            base = w[:-2]
            if not base.endswith("a"):
                base += "a"
            return self.KNOWN_ENTITY_FIXES.get(base, base)

        if (w.endswith("ych") or w.endswith("ich")) and len(w) > 5:
            base = w[:-3] + "y"
            return self.KNOWN_ENTITY_FIXES.get(base, base)

        if w.endswith("u") and len(w) > 4 and not w.endswith(("ou", "sku")):
            base = w[:-1]
            if base in self.KNOWN_ENTITY_FIXES:
                return self.KNOWN_ENTITY_FIXES[base]
            if base.endswith(("ch", "t", "m", "n", "k", "v", "l", "r", "s", "d")):
                return base

        if w.endswith("om") and len(w) > 4:
            base = w[:-2]
            return self.KNOWN_ENTITY_FIXES.get(base, base)

        if w.endswith("e") and len(w) > 4 and not w.endswith(("ie", "te")):
            base = w[:-1]
            if base in self.KNOWN_ENTITY_FIXES:
                return self.KNOWN_ENTITY_FIXES[base]
            if base.endswith(("t", "n", "m", "ch", "k", "r")):
                return base

        if w.endswith("sku"):
            return w[:-1] + "a"
        if w.endswith("u") and len(w) > 3 and not w.endswith(("sku", "ou")):
            base = w[:-1]
            if base in self.KNOWN_ENTITY_FIXES:
                return self.KNOWN_ENTITY_FIXES[base]
            return base + "a"

        if w.endswith("hal") or w.endswith("hiel"):
            return "tehla"
        if w.endswith(("och", "ach")):
            return w[:-3] + "y"
        # Do not strip -ov blindly: it is part of nouns such as nazov and ostrov.

        if w.endswith("y") and len(w) <= 4:
            return self.KNOWN_ENTITY_FIXES.get(w, w)

        if w.endswith("y") and not w.endswith("ky"):
            return w[:-1] + "a"
        if w.endswith("i") and len(w) > 4:
            return w[:-1]

        return self.KNOWN_ENTITY_FIXES.get(w, w)

    def _lemmatize_target(self, target_phrase: str) -> str:
        t = self._strip_fillers(self._strip_articles(self._normalize(target_phrase)))
        tokens = t.split()
        preps = {"v", "vo", "na", "z", "zo", "s", "so", "do", "k", "pri", "in", "at", "to", "from", "with"}
        while tokens and tokens[0] in preps:
            tokens = tokens[1:]

        cleaned_phrase = " ".join(tokens)
        if cleaned_phrase in self.KNOWN_ENTITY_FIXES:
            return self.KNOWN_ENTITY_FIXES[cleaned_phrase]

        lemmatized_tokens = [self._derive_singular(tok) for tok in tokens]
        reconstructed = " ".join(lemmatized_tokens).strip(" .,:;!?\"'“”")

        recon_norm = self._normalize(reconstructed)
        if recon_norm in self.KNOWN_ENTITY_FIXES:
            return self.KNOWN_ENTITY_FIXES[recon_norm]

        final_words = []
        for word in reconstructed.split():
            w_norm = self._normalize(word)
            final_words.append(self.KNOWN_ENTITY_FIXES.get(w_norm, word))

        return " ".join(final_words).strip()

    def parse(self, raw_input: str) -> dict:
        if not isinstance(raw_input, str):
            return {"intent": "UNKNOWN", "entity": None, "args": {}, "raw": str(raw_input), "normalized": ""}

        clean_raw = raw_input.strip()
        clean = self._normalize(clean_raw)
        tokens = self._tokenize(clean_raw)
        smart_tokens = self._smart_split(clean_raw)

        if not tokens:
            return {"intent": "UNKNOWN", "entity": None, "args": {}, "raw": clean_raw, "normalized": clean}

        first_word = self._normalize(tokens[0].strip(".,:;!?"))

        # Explicit read-only exploration; keep the original entity spelling.
        if first_word in {"preskumaj", "explore"}:
            entity = clean_raw.split(maxsplit=1)[1] if len(tokens) > 1 else ""
            entity = entity.strip().strip('"\'')
            return {
                "intent": "kg.explore", "entity": entity,
                "args": {"entity": entity, "technic": True},
                "raw": clean_raw, "normalized": clean,
            }

        # 1. SYSTEM / PATH GUARD
        if first_word in {"python", "py", "pip", "cmd", "powershell", "cls", "exit"} or ".py" in clean or self._is_noise_or_path(clean_raw):
            return {
                "intent": "UNKNOWN", "entity": None,
                "args": {"reason": "System path or noise ignored", "raw_input": clean_raw},
                "raw": clean_raw, "normalized": clean
            }

        # 2. INTERAKTÍVNE ROZHODNUTIA
        clean_no_punct = clean.strip(" ?.!\"'“”")
        if clean_no_punct in {"yes", "ano", "no", "nie"}:
            return {
                "intent": "WORKFLOW_CONTINUE" if clean_no_punct in {"yes", "ano"} else "INTERACTIVE_CANCEL",
                "entity": clean_no_punct,
                "args": {"choice": clean_no_punct, "raw_input": clean_raw, "mode": "interactive"},
                "raw": clean_raw, "normalized": clean
            }

        # 3. IDENTITA POUŽÍVATEĽA
        if clean in ["kto som", "kto som?", "ako sa volam", "ako sa volam?", "who am i", "who am i?"]:
            return {"intent": "kg.query", "entity": "používateľ", "args": {"entity": "používateľ", "mode": "developer"}, "raw": clean_raw, "normalized": clean}

        for prefix in ["som ", "volam sa ", "moje meno je ", "i am ", "my name is "]:
            if clean.startswith(prefix):
                intro = clean_raw.split(maxsplit=len(prefix.split()))[-1]
                words = intro.strip(" .,:;!?").split(maxsplit=1)
                name = words[0].strip(",\"'") if words else ""
                tail = self._normalize(words[1]).split() if len(words) > 1 else []
                if prefix in ("som ", "i am "):
                    if tail and not words[0].endswith(",") and tail[0] not in {"autor", "autorka", "author"}:
                        name = ""
                    if name and not name[0].isupper():
                        name = ""
                if not name.replace("-", "").replace("'", "").replace("\u2019", "").isalpha():
                    name = ""
                if name.isupper():
                    name = name.title()
                return {
                    "intent": "conversation.introduce",
                    "entity": None,
                    "args": {"name": name},
                    "raw": clean_raw,
                    "normalized": clean,
                }

        # 4. EXPLICITNÉ PRÍKAZY PRE KNOWLEDGE GRAPH (VRÁTANE MAZANIA)
        if clean.startswith(("delete ", "zmaz ", "remove ")):
            body = smart_tokens if len(smart_tokens) > 1 else tokens
            target_ent = self._lemmatize_target(" ".join(body[1:]))
            return {
                "intent": "kg.delete",
                "entity": target_ent,
                "args": {"entity": target_ent, "mode": "developer"},
                "raw": clean_raw,
                "normalized": clean
            }

        if clean.startswith(("kg remove relation ", "kg.remove_relation ", "remove relation ")):
            body = smart_tokens if len(smart_tokens) > 1 else tokens
            idx = 0
            while idx < len(body) and self._normalize(body[idx]) in {"kg", "remove", "relation", "kg.remove_relation"}:
                idx += 1
            rem_tokens = body[idx:]
            if len(rem_tokens) >= 3:
                src_ent = self._lemmatize_target(rem_tokens[0])
                rel_type = self._normalize(rem_tokens[1])
                tgt_ent = self._lemmatize_target(" ".join(rem_tokens[2:]))
                return {
                    "intent": "kg.remove_relation",
                    "entity": src_ent,
                    "source": src_ent,
                    "relation": rel_type,
                    "target": tgt_ent,
                    "args": {
                        "source": src_ent,
                        "relation": rel_type,
                        "target": tgt_ent,
                        "mode": "developer"
                    },
                    "raw": clean_raw,
                    "normalized": clean
                }

        if first_word in {"set", "kg.set", "kg_set"} or (len(tokens) >= 2 and first_word == "kg" and self._normalize(tokens[1]) == "set"):
            prefix_len = 2 if first_word == "kg" else 1
            body = " ".join(smart_tokens[prefix_len:]).strip()
            if "=" in body:
                left, val = body.split("=", 1)
                lparts = left.strip().split()
                ent, attr = (" ".join(lparts[:-1]), lparts[-1]) if len(lparts) >= 2 else (lparts[0], "hodnota")
                lem_ent = self._lemmatize_target(ent)
                return {"intent": "kg.set", "entity": lem_ent, "args": {"entity": lem_ent, "attribute": self._normalize(attr), "value": val.strip().strip('"\''), "mode": "developer"}, "raw": clean_raw, "normalized": clean}

        if clean.startswith(("kg.relate ", "kg relate ")):
            body = smart_tokens[1:] if len(smart_tokens) > 1 else tokens[1:]
            if body and body[0] in {"relate", "kg.relate"}:
                body = body[1:]
            if len(body) >= 3:
                src_ent = self._lemmatize_target(body[0])
                tgt_ent = self._lemmatize_target(" ".join(body[2:]))
                return {
                    "intent": "kg.relate", "entity": src_ent,
                    "args": {"source": src_ent, "relation": self._normalize(body[1]), "target": tgt_ent, "mode": "developer"},
                    "raw": clean_raw, "normalized": clean
                }

        # 5. OTVÁRANIE APLIKÁCIÍ
        if first_word in OPEN_KEYWORDS and len(tokens) >= 2:
            app_target = " ".join(tokens[1:]).strip().strip('"\'')
            return {"intent": "OPEN_APP", "entity": app_target, "args": {"app": app_target, "action": "open"}, "raw": clean_raw, "normalized": clean}

        # =========================================================
        # 6. UNIVERZÁLNY DISPEČER OTÁZOK
        # =========================================================
        clean_stripped = clean.rstrip("?.,!;:\'\"").strip()

        english_chemistry = re.fullmatch(r"what is (?:the )?(atomic number|chemical symbol|symbol) of (.+)", clean_stripped)
        if english_chemistry:
            entity = english_chemistry[2].strip()
            attribute = "protonove_cislo" if english_chemistry[1] == "atomic number" else "znacka"
            return {
                "intent": "kg.chemistry_property", "entity": entity,
                "args": {"entity": entity, "attribute": attribute},
                "raw": clean_raw, "normalized": clean,
            }

        chemistry = re.fullmatch(r"(aku znacku|ake protonove cislo) ma (.+)", clean_stripped)
        if chemistry:
            entity = chemistry[2].strip()
            attribute = "znacka" if chemistry[1] == "aku znacku" else "protonove_cislo"
            return {
                "intent": "kg.chemistry_property", "entity": entity,
                "args": {"entity": entity, "attribute": attribute},
                "raw": clean_raw, "normalized": clean,
            }


        if "?" not in clean_raw:
            usage = re.fullmatch(
                r"(?:[čc]lovek\s+pou[žz][íi]va\s+(?P<normal>[\w -]+?)|"
                r"(?P<inverted>[\w -]+?)\s+pou[žz][íi]va\s+[čc]lovek)\s+na\s+(?P<purpose>[\w -]+)[.!]?",
                clean_raw, re.IGNORECASE,
            )
            if usage:
                source = (usage["normal"] or usage["inverted"]).casefold()
                target = "na " + usage["purpose"].strip().casefold()
                return {"intent": "kg.learn_usage", "entity": source,
                        "args": {"source": source, "target": target},
                        "raw": clean_raw, "normalized": clean}

        english_usage = re.fullmatch(
            r"humans\s+use\s+([\w -]+?)\s+for\s+([\w -]+)[.!]?",
            clean_raw, re.IGNORECASE,
        )
        if english_usage:
            source, purpose = (part.strip().casefold() for part in english_usage.groups())
            return {"intent": "kg.learn_usage", "entity": source,
                    "args": {"source": source, "target": f"for {purpose}", "english": True},
                    "raw": clean_raw, "normalized": clean}

        from runtime5.use_link_learning import parse_use_link

        use_link = parse_use_link(clean_raw)
        if use_link:
            language, source, target = use_link
            return {"intent": "kg.learn_use_link", "entity": source,
                    "args": {"source": source, "target": target, "english": language == "EN"},
                    "raw": clean_raw, "normalized": clean}

        for prefix_pat in ["na co sa pouziva", "na co sluzi", "ako funguje", "co robi"]:
            if clean_stripped.startswith(prefix_pat):
                target_phrase = clean_stripped[len(prefix_pat):].strip()
                target = self._lemmatize_target(target_phrase)
                
                if "pouziva" in prefix_pat or "sluzi" in prefix_pat or "funguje" in prefix_pat:
                    rel = "pouziva"
                else:
                    rel = "vyraba"

                return {
                    "intent": "kg.relations",
                    "entity": target,
                    "args": {
                        "entity": target,
                        "target": target,
                        "relation": rel,
                        "reverse": False,
                        "mode": "developer",
                        "raw_input": clean_raw
                    },
                    "raw": clean_raw,
                    "normalized": clean
                }

        is_question = (
            clean_raw.endswith("?")
            or (first_word in QUESTION_WORDS)
            or clean_stripped.startswith(("z coho", "z akeho", "z akych", "je sucastou", "je castou", "je "))
        )

        if is_question:
            q_tokens = clean_stripped.split()

            if clean_stripped.startswith((
                "co je ", "čo je ", "co su ", "čo sú ",
                "kto je ", "kto je?", "kto su ", "kto sú ",
                "what is ", "what are ", "who is ", "who are "
            )):
                target_word = " ".join(q_tokens[2:]).strip()
                target = self._lemmatize_target(target_word)
                return {
                    "intent": "kg.query",
                    "entity": target,
                    "args": {"entity": target, "mode": "developer"},
                    "raw": clean_raw,
                    "normalized": clean
                }

            if clean_stripped.startswith(("co je sucastou", "co je castou")):
                target = self._lemmatize_target(" ".join(q_tokens[3:]))
                return {
                    "intent": "kg.relations",
                    "entity": target,
                    "args": {
                        "entity": target,
                        "target": target,
                        "relation": "je_sucastou",
                        "reverse": True,
                        "mode": "developer",
                        "raw_input": clean_raw
                    },
                    "raw": clean_raw,
                    "normalized": clean
                }

            if clean_stripped.startswith((
                "z coho sa sklada", "z coho sa vyraba", "z coho sa vyrabaju",
                "z coho sa stavia", "z coho sa stava", "z coho pozostava",
                "z coho je", "co tvori", "co sklada"
            )):
                target = self._lemmatize_target(q_tokens[-1])
                if "vyraba" in clean_stripped:
                    rel_type = "vyraba_sa_z"
                    is_rev = False
                elif any(m in clean_stripped for m in ["stavia", "stava"]):
                    rel_type = "stavia_sa_z"
                    is_rev = False
                else:
                    rel_type = "je_sucastou"
                    is_rev = True

                return {
                    "intent": "kg.relations",
                    "entity": target,
                    "args": {
                        "entity": target,
                        "target": target,
                        "relation": rel_type,
                        "reverse": is_rev,
                        "mode": "developer",
                        "raw_input": clean_raw
                    },
                    "raw": clean_raw,
                    "normalized": clean
                }

            if clean_stripped.startswith(("je sucastou", "je castou")) and len(q_tokens) >= 4:
                container = self._lemmatize_target(q_tokens[2])
                component = self._lemmatize_target(" ".join(q_tokens[3:]))
                return {
                    "intent": "kg.relations",
                    "entity": component,
                    "args": {
                        "entity": component,
                        "target": container,
                        "relation": "je_sucastou",
                        "reverse": False,
                        "mode": "developer",
                        "raw_input": clean_raw
                    },
                    "raw": clean_raw,
                    "normalized": clean
                }

            if clean_stripped.startswith("je ") and ("sucastou" in clean_stripped or "castou" in clean_stripped):
                kw = "sucastou" if "sucastou" in clean_stripped else "castou"
                parts = clean_stripped.split(kw)
                comp = self._lemmatize_target(parts[0].replace("je ", "").strip())
                cont = self._lemmatize_target(parts[1].strip())
                return {
                    "intent": "kg.relations",
                    "entity": comp,
                    "args": {
                        "entity": comp,
                        "target": cont,
                        "relation": "je_sucastou",
                        "reverse": False,
                        "mode": "developer",
                        "raw_input": clean_raw
                    },
                    "raw": clean_raw,
                    "normalized": clean
                }

            if clean_stripped.startswith(("z akych materialov", "z akeho materialu", "what materials")):
                target = self._lemmatize_target(q_tokens[-1])
                return {
                    "intent": "kg.relations",
                    "entity": target,
                    "args": {
                        "entity": target,
                        "target": target,
                        "relation": "material",
                        "reverse": False,
                        "mode": "developer",
                        "raw_input": clean_raw
                    },
                    "raw": clean_raw,
                    "normalized": clean
                }

            if len(q_tokens) >= 4 and q_tokens[0] in {"z", "zo"} and q_tokens[1] in {"coho", "cim"}:
                ent_candidate = self._lemmatize_target(q_tokens[-1])
                return {
                    "intent": "kg.relations",
                    "entity": ent_candidate,
                    "args": {
                        "entity": ent_candidate,
                        "target": ent_candidate,
                        "relation": "vyraba_sa_z",
                        "reverse": False,
                        "mode": "developer",
                        "raw_input": clean_raw
                    },
                    "raw": clean_raw,
                    "normalized": clean
                }

            if len(q_tokens) >= 3 and q_tokens[0] in QUESTION_WORDS:
                q_word = q_tokens[0]
                rest_tokens = list(q_tokens[1:])
                verb_tokens = []

                while rest_tokens and (
                    rest_tokens[0] in {"sa", "si", "v", "vo", "na", "z", "zo"}
                    or rest_tokens[0] in {
                        "nachadza", "nachadzaju", "byva", "zije", "robi", "vyraba", "stavia", "stava",
                        "pouziva", "sluzi", "lovi", "zerie", "strazi", "spravuje", "sklada"
                    }
                ):
                    verb_tokens.append(rest_tokens.pop(0))

                if not verb_tokens and rest_tokens:
                    verb_tokens.append(rest_tokens.pop(0))

                verb_part = "_".join(verb_tokens)
                ent_phrase = " ".join(rest_tokens)
                ent_candidate = self._lemmatize_target(ent_phrase)

                if q_word in {"kde", "kam", "where"} or "nachadz" in verb_part:
                    rel_norm = "byva_v" if "byva" in verb_part else "je_sucastou"
                elif "sklada" in verb_part:
                    rel_norm = "je_sucastou"
                elif "vyraba" in verb_part:
                    if any(z in clean_stripped for z in ["z coho", "z akeho", "sa vyraba"]):
                        rel_norm = "vyraba_sa_z"
                    else:
                        rel_norm = "vyraba"
                elif any(k in verb_part for k in ["stavia", "stava"]):
                    rel_norm = "stavia_sa_z"
                elif any(k in verb_part for k in ["byva", "zije"]):
                    rel_norm = "byva_v"
                elif any(k in verb_part for k in ["strazi", "chrani"]):
                    rel_norm = "strazi"
                elif any(k in verb_part for k in ["robi"]):
                    rel_norm = "vyraba"
                elif any(k in verb_part for k in ["pouziva", "sluzi"]):
                    rel_norm = "pouziva"
                elif any(k in verb_part for k in ["lovi"]):
                    rel_norm = "lovi"
                elif any(k in verb_part for k in ["zerie", "papa"]):
                    rel_norm = "zerie"
                elif any(k in verb_part for k in ["spravuje", "opravuje"]):
                    rel_norm = "spravuje"
                else:
                    rel_norm = verb_part

                is_reverse = False
                if q_word in {"kto", "who"} or "sklada" in verb_part:
                    is_reverse = True
                elif any(p in verb_tokens for p in ["v", "vo", "na"]):
                    is_reverse = True
                elif any(p in ent_phrase for p in ["semen", "plod", "seker"]):
                    is_reverse = True

                return {
                    "intent": "kg.relations",
                    "entity": ent_candidate,
                    "args": {
                        "entity": ent_candidate,
                        "target": ent_candidate,
                        "relation": rel_norm,
                        "reverse": is_reverse,
                        "mode": "developer",
                        "raw_input": clean_raw
                    },
                    "raw": clean_raw,
                    "normalized": clean
                }

            if len(q_tokens) >= 2 and (q_tokens[0] in QUESTION_WORDS or q_tokens[0] in {"je", "su"}):
                ent_candidate = self._lemmatize_target(" ".join(q_tokens[1:]))
                return {
                    "intent": "kg.query",
                    "entity": ent_candidate,
                    "args": {"entity": ent_candidate, "mode": "developer"},
                    "raw": clean_raw,
                    "normalized": clean
                }

        # =========================================================
        # 7. UNIVERZÁLNY S-V-O ROZPOZNÁVAČ PRE OZNAMOVACIE VETY
        # =========================================================
        padded_clean = f" {clean} "

        if clean.startswith(("sucastou ", "castou ")) and " je " in clean:
            parts = clean.split(" je ", 1)
            target_container = self._lemmatize_target(parts[0].replace("sucastou", "").replace("castou", "").strip())
            source_component = self._lemmatize_target(parts[1].strip())
            return {
                "intent": "kg.relate",
                "entity": source_component,
                "args": {
                    "source": source_component,
                    "relation": "je_sucastou",
                    "target": target_container,
                    "mode": "developer"
                },
                "raw": clean_raw,
                "normalized": clean
            }

        multi_verbs = [
            (" sa vyraba z ", "vyraba_sa_z"), (" sa vyrabaju z ", "vyraba_sa_z"),
            (" vyrobene z ", "vyraba_sa_z"), (" vyrobeny z ", "vyraba_sa_z"), (" vyrobena z ", "vyraba_sa_z"),
            (" sa stavia z ", "stavia_sa_z"), (" sa stava z ", "stavia_sa_z"),
            (" postaveny z ", "stavia_sa_z"), (" postavena z ", "stavia_sa_z"),
            (" byva v ", "byva_v"), (" byva vo ", "byva_v"), (" zije v ", "byva_v"),
            (" patri do ", "patri_do"), (" patri k ", "patri_k"),
            (" nachadza sa v ", "nachadza_sa_v"), (" nachadza sa na ", "nachadza_sa_na"),
            (" je sucastou ", "je_sucastou"), (" je castou ", "je_sucastou"),
            (" je na ", "je_na"), (" je v ", "byva_v"), (" je vo ", "byva_v"),
        ]
        for mv, rel_tag in multi_verbs:
            if mv in padded_clean:
                sparts = padded_clean.split(mv, 1)
                src = self._lemmatize_target(sparts[0])
                tgt = self._lemmatize_target(sparts[1])
                return {
                    "intent": "kg.relate", "entity": src,
                    "args": {"source": src, "relation": rel_tag, "target": tgt, "mode": "developer"},
                    "raw": clean_raw, "normalized": clean
                }

                        # 7.1 GRAMMAR ENGINE EXCLUSIVE DISPATCHER
        triplets = self.grammar.extract_triplets(clean_raw)
        if triplets:
            item = triplets[0]
            if isinstance(item, dict):
                t_src = item.get('source') or item.get('subject')
                t_rel = item.get('relation') or item.get('predicate')
                t_obj = item.get('target') or item.get('object')
            elif isinstance(item, (list, tuple)) and len(item) >= 3:
                t_src, t_rel, t_obj = item[0], item[1], item[2]
            else:
                t_src, t_rel, t_obj = None, None, None

            if t_src and t_rel and t_obj:
                copula = item.get("copula") if isinstance(item, dict) else None
                s_cand = t_src if copula else self._lemmatize_target(t_src)
                r_clean = self._normalize(t_rel).replace(' ', '_')
                o_clean = str(t_obj).strip(' .,;!?')
                if s_cand and not self._is_reserved(s_cand) and s_cand not in QUESTION_WORDS:
                    return {
                        'intent': 'kg.relate',
                        'entity': s_cand,
                        'source': s_cand,
                        'relation': r_clean,
                        'target': o_clean,
                        'targets': [o_clean],
                        'args': {'source': s_cand, 'relation': r_clean, 'target': o_clean, 'mode': 'developer',
                                 **({'copula': copula} if copula else {})},
                        'raw': clean_raw,
                        'normalized': clean
                    }

# =========================================================
        # 8. FALLBACK PRE PRIAME HĽADANIE ENTITY
        # =========================================================
        direct_ent = self._lemmatize_target(clean)
        return {
            "intent": "kg.query",
            "entity": direct_ent,
            "args": {"entity": direct_ent, "mode": "developer"},
            "raw": clean_raw,
            "normalized": clean
        }
