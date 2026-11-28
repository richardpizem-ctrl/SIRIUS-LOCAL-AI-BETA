# runtime5/envoy_execution_layer_5.py
import difflib
import re
import unicodedata
import urllib.parse
from html import escape
import requests
from runtime5.error_handler_5 import ErrorHandler5
from runtime5.health_monitor_5 import HealthMonitor5
from runtime5.logging_5 import log5


class EnvoyExecutionLayer5:
    """ENVOY EXECUTION LAYER 5.x

    - Performs safe HTTP GET (Dynamically routes to sk.wikipedia.org or en.wikipedia.org)
    - Semantic-Aware Disambiguation Triage (Rozšírené o vedeckú a matematickú preferenciu)
    - Strict Fuzzy Title Matching with Consonant-Core Verification & Diacritics Auto-Resolution
    - Role / Profession Safety Gates (prevents person -> village mismatches)
    - Fallback na OpenSearch s automatickou rekonštrukciou slovenskej diakritiky (saty -> Šaty)
    - Evidencia neúspešných dopytov (zamedzuje cykleniu Envoy otázok)
    - Normalizes output & stores RAW only in quarantine/cache
    """

    PHONETIC_AND_ACCENT_MAP_SK = {
        "saty": "Odev",
        "šaty": "Odev",
        "sata": "Odev",
        "satov": "Odev",
        "nohavice": "nohavice",
        "noznice": "nožnice",
        "hodvab": "hodváb",
        "latka": "látka",
        "kava": "káva",
        "telefon": "telefón",
        "skrypt": "skript",
        "skript": "skript",
        "linka": "telefónna linka",
        "pevna linka": "pevná linka",
        "mobilny telefon": "mobilný telefón",
        "ovcia vlna": "vlna",
        "vlna": "vlna",
        "zemepis": "geografia",
        "slony": "slon",
        "slachta": "šľachta",
        "macka": "mačka",
        "vtak": "vták",
        "ryba": "ryba",
        "ryby": "ryba",
        "korytnacka": "korytnačky",
        "zubar": "zubný lekár",
        "zubny lekar": "zubný lekár",
        "chladnicka": "chladnička",
        "mraznicka": "mraznička",
        "komoda": "komoda",
        "kometa": "kométa",
        "tesar": "tesár",
        "stolar": "stolár",
        "kovac": "kováč",
        "murar": "murár",
        "obojzivelnik": "obojživelníky",
        "obojzivelniky": "obojživelníky",
        "cicavec": "cicavce",
        "cicavce": "cicavce",
        "mixer": "mixér",
        "mixér": "mixér",
        "graf": "Graf (matematika)",
        "serval selma": "serval (šelma)",
        "murovacia malta": "Malta (stavebníctvo)",
        "stavebna malta": "Malta (stavebníctvo)",
        "malta stavebnictvo": "Malta (stavebníctvo)",
        "malta stavebníctvo": "Malta (stavebníctvo)",
    }

    PHONETIC_AND_ACCENT_MAP_EN = {
        "mixer": "Mixer (appliance)",
        "a mixer": "Mixer (appliance)",
        "mortar": "Mortar (masonry)",
        "building mortar": "Mortar (masonry)",
        "masonry mortar": "Mortar (masonry)",
        "serval": "Serval",
        "a serval": "Serval",
        "graph": "Graph (discrete mathematics)",
    }

    def __init__(self, runtime):
        self.runtime = runtime
        self.quarantine = runtime.quarantine
        self.permission = runtime.permission_layer
        self.normalizer = runtime.envoy_normalizer
        self.failed_lookups: set[str] = set()

        log5(
            "[EnvoyExecutionLayer5] Initialized ENVOY Execution Layer 5.x (shared runtime)"
        )

    def is_failed(self, entity_name: str) -> bool:
        """Overí, či daná entita už v minulosti zlyhala pri hľadaní na webe."""
        if not entity_name:
            return False
        clean = self._strip_accents(entity_name).strip().lower()
        return clean in self.failed_lookups

    def mark_failed(self, entity_name: str) -> None:
        """Zaznamená entitu do pamäte neúspešných dopytov."""
        if entity_name:
            clean = self._strip_accents(entity_name).strip().lower()
            self.failed_lookups.add(clean)

    def _strip_accents(self, text: str) -> str:
        if not isinstance(text, str):
            return ""
        return "".join(
            c
            for c in unicodedata.normalize("NFD", text)
            if unicodedata.category(c) != "Mn"
        )

    def _strip_leading_articles(self, phrase: str) -> str:
        if not phrase:
            return ""
        p = phrase.strip()
        for art in ("a ", "an ", "the "):
            if p.lower().startswith(art):
                return p[len(art):].strip()
        return p

    def _extract_consonant_skeleton(self, text: str) -> str:
        stripped = self._strip_accents(text).lower()
        return "".join(c for c in stripped if c in "bcdfghjklmnpqrstvwxz")

    def _is_safe_title_match(self, query: str, candidate_title: str) -> bool:
        q_norm = self._strip_accents(query).strip().lower()
        c_norm = self._strip_accents(candidate_title).strip().lower()
        c_clean = re.sub(r"\(.*?\)", "", c_norm).strip()

        # 1. Úplná zhoda normalizovaných tvarov bez diakritiky
        if q_norm == c_norm or q_norm == c_clean:
            return True

        # Ochrana remesiel pred zamenou s obcami (napr. Tesáre)
        if q_norm in {"tesar", "stolar", "kovac", "rybar"} and c_clean.endswith("e"):
            return False

        # 2. Celé slovo vo viacslovnom názve
        pattern = r"\b" + re.escape(q_norm) + r"\b"
        if re.search(pattern, c_clean):
            if len(q_norm.split()) == 1 and len(c_clean.split()) > 2:
                return False
            return True

        # 3. Zhodný skeleton spoluhlások pre krátke slová
        skel_q = self._extract_consonant_skeleton(q_norm)
        skel_c = self._extract_consonant_skeleton(c_clean)
        if skel_q and skel_c and skel_q == skel_c:
            if abs(len(q_norm) - len(c_clean)) <= 2:
                return True

        # 4. Fuzzy SequenceMatcher
        if abs(len(q_norm) - len(c_clean)) <= 2:
            ratio = difflib.SequenceMatcher(None, q_norm, c_clean).ratio()
            if ratio >= 0.80 and skel_q == skel_c:
                return True

        return False

    def _resolve_wikipedia_title(
        self, entity_name: str, headers: dict, wiki_lang: str = "sk"
    ) -> tuple[str, str]:
        clean_name = entity_name.strip()
        if wiki_lang == "en":
            clean_name = self._strip_leading_articles(clean_name)
        low_clean = clean_name.lower()

        if "(" in clean_name and ")" in clean_name:
            return clean_name, ""

        accent_map = (
            self.PHONETIC_AND_ACCENT_MAP_EN
            if wiki_lang == "en"
            else self.PHONETIC_AND_ACCENT_MAP_SK
        )

        norm_key = self._strip_accents(low_clean)
        if low_clean in accent_map:
            search_term = accent_map[low_clean]
        elif norm_key in accent_map:
            search_term = accent_map[norm_key]
        else:
            search_term = clean_name

        if "(" in search_term:
            return search_term, ""

        encoded_query = urllib.parse.quote(search_term)
        opensearch_url = (
            f"https://{wiki_lang}.wikipedia.org/w/api.php?action=opensearch&search={encoded_query}&limit=8&namespace=0&format=json"
        )

        blacklisted = [
            "album", "pieseň", "song", "singel", "single", "film", "movie",
            "skupina", "band", "klub", "club", "družstvo", "tím", "team",
            "automobil", "car", "rozlišovacia stránka", "disambiguation",
            "telenovela", "seriál", "tv series", "reality show", "relácia",
            "relacia", "televízna relácia", "televizna relacia", "program",
            "spoločnosť", "akciová spoločnosť", "podnik", "company", "corporation"
        ]

        professions = {"tesar", "stolar", "kovac", "zubar", "lekar", "murar"}
        if self._strip_accents(low_clean) in professions:
            blacklisted.extend(["obec", "okres", "dedina", "sídlo", "village", "municipality"])

        try:
            resp = requests.get(opensearch_url, headers=headers, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                titles = data[1] if len(data) > 1 else []

                if titles:
                    # 1. Presná zhoda bez ohľadu na diakritiku
                    for title in titles:
                        t_low = title.lower()
                        t_clean = re.sub(r"\(.*?\)", "", t_low).strip()
                        t_no_acc = self._strip_accents(t_clean)
                        q_no_acc = self._strip_accents(search_term).lower()
                        q_raw_no_acc = self._strip_accents(low_clean)

                        if t_no_acc in (q_no_acc, q_raw_no_acc):
                            return title, ""

                    # 2. Bezpečný fuzzy match
                    for title in titles:
                        t_low = title.lower()
                        if any(b in t_low for b in blacklisted):
                            continue
                        if self._is_safe_title_match(search_term, title) or self._is_safe_title_match(low_clean, title):
                            return title, ""

                    # 3. Prvý výsledok, ak nie je na blackliste a sedí kmeň
                    if not any(b in titles[0].lower() for b in blacklisted):
                        if self._is_safe_title_match(search_term, titles[0]) or self._is_safe_title_match(low_clean, titles[0]):
                            return titles[0], ""
        except Exception as e:
            log5(f"[EnvoyExecutionLayer5] OpenSearch warning: {e}")

        return search_term.capitalize(), ""

    def _fetch_article_extract(self, title: str, headers: dict, wiki_lang: str) -> tuple[str, str] | None:
        """Pomocná metóda na bezpečné stiahnutie konkrétneho článku podľa presného názvu."""
        enc = urllib.parse.quote(title)
        target_url = (
            f"https://{wiki_lang}.wikipedia.org/w/api.php?action=query&titles={enc}&prop=extracts&explaintext=1&format=json&redirects=1"
        )
        try:
            r = requests.get(target_url, headers=headers, timeout=10)
            if r.status_code == 200:
                pages = r.json().get("query", {}).get("pages", {})
                for pid, pdata in pages.items():
                    if pid != "-1" and pdata.get("extract"):
                        ext = pdata.get("extract", "").strip()
                        if len(ext) > 30:
                            return pdata.get("title", title), ext
        except Exception:
            pass
        return None

    def _triage_disambiguation(
        self, original_entity: str, text: str, headers: dict, wiki_lang: str = "sk"
    ) -> tuple[str, str] | None:
        lower_text = text.lower()
        is_disambig = (
            "môže byť:" in lower_text
            or "rozlišovacia stránka" in lower_text
            or "may refer to:" in lower_text
            or "disambiguation" in lower_text
        )
        if not is_disambig:
            return None

        log5(
            f"[EnvoyExecutionLayer5] [TRIAGE] Detected disambiguation page for '{original_entity}'."
            " Performing contextual evaluation..."
        )

        orig_clean = self._strip_accents(original_entity).strip().lower()
        if wiki_lang == "en":
            orig_clean = self._strip_leading_articles(orig_clean)

        # 1. Priame smerovania pre typické rozcestníky
        if orig_clean in {"graf", "graph"}:
            preferred = ["Graf (matematika)", "Graf (diagram)", "Teória grafov"] if wiki_lang == "sk" else ["Graph (discrete mathematics)", "Graph (chart)"]
            for target in preferred:
                res = self._fetch_article_extract(target, headers, wiki_lang)
                if res:
                    log5(f"[EnvoyExecutionLayer5] [TRIAGE] Direct resolution for '{orig_clean}' -> '{res[0]}'")
                    return res

        if orig_clean in {"ryba", "ryby", "fish"}:
            direct_target = "Fish" if wiki_lang == "en" else "Ryba"
            res = self._fetch_article_extract(direct_target, headers, wiki_lang)
            if res:
                return res

        if orig_clean in {"mixer", "mixér"}:
            direct_target = "Mixer (appliance)" if wiki_lang == "en" else "Mixér"
            res = self._fetch_article_extract(direct_target, headers, wiki_lang)
            if res:
                return res

        # 2. Slovníky vedeckých, technických a spotrebných termínov
        science_keywords = [
            "matematik", "informatik", "fyzik", "chém", "teória", "diagram",
            "štatistik", "funkcia", "vrchol", "hrana", "uzol", "sieť", "vzorec",
            "mathematics", "computer science", "physics", "chart", "discrete", "network"
        ]
        appliance_keywords = [
            "zariadenie", "stroj", "prístroj", "spotrebič", "skriňa", "nábytok",
            "technika", "predmet", "device", "machine", "tool", "appliance",
            "furniture", "instrument", "kuchynský", "cooking", "food"
        ]
        biology_keywords = [
            "druh", "rod", "trieda", "rad", "živočích", "zviera", "cicavec",
            "vták", "plaz", "obojživelník", "huba", "rastlina", "čeľaď", "taxón",
            "šelma", "dravé zviera", "mäsožravce",
            "species", "genus", "class", "order", "animal", "mammal", "bird",
            "reptile", "amphibian", "fungus", "plant", "family", "taxon", "cat"
        ]

        target_keywords = science_keywords + biology_keywords + appliance_keywords
        lines = [line.strip() for line in text.split("\n") if line.strip()]

        candidate_target = None

        # 3. Hľadanie v riadkoch odrážok rozcestníka
        for line in lines:
            line_low = line.lower()
            if any(k in line_low for k in target_keywords):
                # A: Tvar "pozri ..."
                m_pozri = re.search(r"(?:pozri|see|refer to)\s+([a-zA-Zá-žÁ-Ž0-9\s\-_()]+)", line, re.IGNORECASE)
                if m_pozri:
                    raw_cand = m_pozri.group(1).split(",")[0].strip()
                    if not any(stop in raw_cand.lower() for stop in ["názov", "bývalého", "článok", "stránka", "name", "article", "page"]):
                        candidate_target = raw_cand
                        break

                # B: Tvar hesla s odkazom v zátvorke, napr. "Graf (matematika)"
                m_bracket = re.search(rf"\b({re.escape(orig_clean)}\s*\([^)]+\))", line_low)
                if m_bracket:
                    candidate_target = m_bracket.group(1).capitalize()
                    break

                # C: Prvé slovné spojenie pred pomlčkou / dvojbodkou
                m_dash = re.search(r"^[•\*\-\s]*([^–—:\-]+)[–—:\-]", line)
                if m_dash:
                    raw_part = m_dash.group(1).strip()
                    if 3 <= len(raw_part) <= 40 and not any(stop in raw_part.lower() for stop in ["môže byť", "rozlišovacia", "stránka"]):
                        candidate_target = raw_part
                        break

        # 4. Pokus stiahnuť vytipovaného kandidáta
        if candidate_target and len(candidate_target) > 2:
            log5(f"[EnvoyExecutionLayer5] [TRIAGE] Extracted target from disambiguation -> '{candidate_target}'")
            res = self._fetch_article_extract(candidate_target, headers, wiki_lang)
            if res:
                return res

        # 5. Fallback skúška vedeckých prípon (napr. "Pojem (matematika)")
        fallback_suffixes = (
            [" (matematika)", " (teória grafov)", " (fyzika)", " (chémia)", " (biológia)", " (diagram)"]
            if wiki_lang == "sk"
            else [" (mathematics)", " (physics)", " (chemistry)", " (biology)", " (computing)"]
        )
        for sfx in fallback_suffixes:
            probe_title = (original_entity.strip() + sfx).capitalize()
            res = self._fetch_article_extract(probe_title, headers, wiki_lang)
            if res:
                log5(f"[EnvoyExecutionLayer5] [TRIAGE] Resolved via scientific suffix probe -> '{res[0]}'")
                return res

        # 6. Ak nič nenašiel, zostaví aspoň zhrnutie z prvých 3 definícií rozcestníka, aby zhrnutie nebolo prázdne
        meaningful_lines = [
            l.strip(" *•-\t")
            for l in lines
            if len(l.strip()) > 15
            and not any(x in l.lower() for x in ["môže byť:", "rozlišovacia stránka", "refer to:"])
        ]
        if meaningful_lines:
            synthesized_extract = f"{original_entity.capitalize()} môže označovať: " + "; ".join(meaningful_lines[:3]) + "."
            log5(f"[EnvoyExecutionLayer5] [TRIAGE] Synthesized summary from disambiguation points for '{original_entity}'")
            return original_entity.capitalize(), synthesized_extract

        return None

    @staticmethod
    def _habitat_from_article(text, entity_name, title):
        if re.search(r"ako taxón|môže označovať|rozlišovacia stránka", text, re.I):
            return None
        names = [name for name in (entity_name, title) if name]
        alias = re.match(rf"{re.escape(title)}\s+alebo\s+([^()\n]+?)\s*\(", text, re.I) if title else None
        if alias:
            names.append(alias[1].strip())
        subjects = "|".join(re.escape(name) for name in dict.fromkeys(names))
        if not subjects:
            return None
        pattern = (
            rf"(?:{subjects})\s+(?:(?:žij(?:e|ú)|vyskytuj(?:e|ú)\s+sa)\s+"
            r"((?:v|vo|na|pri|pod)\s+[^.!?]+)|obýva(?:jú)?\s+([^.!?]+))"
        )
        for sentence in re.split(r"[.!?]\s+|\n+", text):
            match = re.fullmatch(pattern, sentence.strip().rstrip(".!?"), re.I)
            if match:
                return (match[1] or match[2]).strip()
        lead = re.split(r"(?m)^\s*={2,}", text, maxsplit=1)[0]
        species = re.search(r"\blat\.\s+([A-Z][a-z]+ [a-z]+)\b", lead)
        if species:
            rows = re.findall(
                rf"(?m)^([^\n(]+?)\s+\({re.escape(species[1])} [a-z]+(?:;[^\n)]*)?\)\s+[–—]\s+([^\n]+)$",
                text,
            )
            if rows:
                examples = "; ".join(
                    f"{label.split('/')[0].strip()} – {places.strip()}"
                    for label, places in rows[:3]
                )
                return f"príklady výskytu podľa poddruhu: {examples}"
        return None

    @staticmethod
    def _habitat_disambiguation_choices(text):
        if not re.search(r"môže\s+(?:označovať|byť)\s*:", text, re.I):
            return []
        return list(dict.fromkeys(
            match.strip() for match in re.findall(
                r"synonymum pre (?:druh|poddruh)\s+([^();\n]+?)\s*\(", text, re.I
            )
        ))

    def execute(self, request: dict):
        url = request.get("entity", "")
        language = str(request.get("language", "SK")).upper()
        wiki_lang = "en" if language.startswith("EN") else "sk"
        is_en = wiki_lang == "en"
        habitat_query = request.get("attribute") == "vyskyt" and not is_en and url.startswith("envoy://local/")
        formation_query = request.get("attribute") == "formation" and url.startswith("envoy://local/")

        log5(f"[EnvoyExecutionLayer5] Executing ENVOY request: {url} (Wiki Language: {wiki_lang})")

        target_search_url = url
        is_internal_query = False
        resolved_title = None
        entity_name = ""

        headers = {
            "User-Agent": (
                "SiriusLocalAI/6.x (Local Knowledge Runtime; contact: dev@localhost)"
            )
        }

        # SECURITY GATE (fail-closed): no HTTP request, including title
        # resolution/OpenSearch, is permitted before explicit approval.
        # RuntimeCore must pass user_approved=True ONLY in its exact YES branch.
        approved = request.get("user_approved") is True
        if not approved:
            log5("[EnvoyExecutionLayer5] HTTP paused: explicit user approval required.")
            return {
                "status": "envoy-pending-approval",
                "error": "Čaká sa na potvrdenie používateľa [ÁNO/NIE].",
                "degraded": HealthMonitor5.is_degraded(),
            }

        if url.startswith("envoy://local/"):
            entity_name = url.replace("envoy://local/", "").strip()
            if is_en:
                entity_name = self._strip_leading_articles(entity_name)
            is_internal_query = True

            if self.is_failed(entity_name):
                log5(f"[EnvoyExecutionLayer5] Entity '{entity_name}' is in failed_lookups cache. Skipping network call.")
                msg = (
                    f"Entity '{entity_name}' does not have any further online details."
                    if is_en
                    else f"Pre entitu '{entity_name}' nie sú dostupné žiadne ďalšie informácie."
                )
                return {
                    "status": "envoy-not-found",
                    "url": url,
                    "error": msg,
                    "degraded": HealthMonitor5.is_degraded(),
                }

            # Policy check BEFORE _resolve_wikipedia_title(), which itself
            # performs an HTTP GET to Wikipedia OpenSearch.
            target_search_url = (
                f"https://{wiki_lang}.wikipedia.org/w/api.php"
                f"?action=opensearch&search={urllib.parse.quote(entity_name)}"
                "&limit=8&namespace=0&format=json"
            )

        # Forward the confirmed request to PermissionLayer5 so it can
        # apply the URL rules without asking for a second confirmation.
        try:
            checker = getattr(self.permission, "check_url", None)
            if not callable(checker):
                raise RuntimeError("PermissionLayer5.check_url is unavailable")

            decision = checker(target_search_url, user_approved=approved)
            if isinstance(decision, dict):
                decision_type = str(
                    decision.get("decision_type") or decision.get("decision")
                    or decision.get("status") or ""
                ).upper()
                reason_msg = str(decision.get("reason") or "Policy not approved")
                is_allowed = decision.get("allowed") is True
            else:
                decision_type = str(
                    getattr(decision, "decision_type", None)
                    or getattr(decision, "decision", None)
                    or getattr(decision, "status", None)
                    or ""
                ).upper()
                reason_msg = str(getattr(decision, "reason", None) or "Policy not approved")
                is_allowed = getattr(decision, "allowed", None) is True

            if decision_type == "PENDING_UI_APPROVAL":
                return {
                    "status": "envoy-pending-approval",
                    "error": reason_msg,
                    "degraded": HealthMonitor5.is_degraded(),
                }
            if not is_allowed or decision_type in {"DENY", "DENIED", "BLOCK", "BLOCKED", "REJECT"}:
                log5(f"[EnvoyExecutionLayer5] DENIED by Permission Layer: {reason_msg}")
                return {
                    "status": "envoy-denied",
                    "error": reason_msg,
                    "degraded": HealthMonitor5.is_degraded(),
                }
        except Exception as e:
            log5(f"[EnvoyExecutionLayer5] Permission check error (denying safely): {e}")
            return {
                "status": "envoy-error",
                "error": f"Permission Layer Error: {e}",
                "degraded": HealthMonitor5.is_degraded(),
            }

        if is_internal_query:
            resolved_title, _ = self._resolve_wikipedia_title(
                entity_name, headers, wiki_lang=wiki_lang
            )
            if not resolved_title:
                resolved_title = entity_name
            encoded_title = urllib.parse.quote(resolved_title)
            target_search_url = (
                f"https://{wiki_lang}.wikipedia.org/w/api.php?action=query&titles={encoded_title}&prop=extracts&explaintext=1&format=json&redirects=1"
            )
            log5(
                f"[EnvoyExecutionLayer5] Resolving internal entity '{entity_name}' ->"
                f" Exact Title Match '{resolved_title}' on {wiki_lang}.wikipedia.org"
            )

        def _exec():
            nonlocal target_search_url, resolved_title, entity_name
            log5(f"[EnvoyExecutionLayer5] Performing HTTP GET: {target_search_url}")
            response = requests.get(target_search_url, headers=headers, timeout=10)
            log5(f"[EnvoyExecutionLayer5] HTTP status: {response.status_code}")

            if is_internal_query and response.status_code == 403:
                self.mark_failed(entity_name or resolved_title)
                err_403 = (
                    "Encyclopedia access denied (403 Forbidden)."
                    if is_en
                    else "Prístup k encyklopédii bol odmietnutý (403 Forbidden)."
                )
                return {
                    "status": "envoy-error",
                    "error": err_403,
                    "degraded": HealthMonitor5.is_degraded(),
                }

            content = response.content
            text_data = response.text

            if is_internal_query and response.status_code == 200:
                try:
                    wiki_data = response.json()
                    pages = wiki_data.get("query", {}).get("pages", {})

                    # 1. Ak článok chýba (-1), skúsime rozšírený OpenSearch fallback s diakritikou
                    if pages and "-1" in pages:
                        log5(f"[EnvoyExecutionLayer5] Title '{resolved_title}' missing in Wikipedia. Attempting OpenSearch search fallback...")

                        search_candidates = [entity_name or resolved_title]
                        norm_ent = self._strip_accents(entity_name or resolved_title)
                        if norm_ent not in search_candidates:
                            search_candidates.append(norm_ent)

                        found_match = False
                        for s_query in search_candidates:
                            if found_match:
                                break
                            enc_query = urllib.parse.quote(s_query)
                            search_api = f"https://{wiki_lang}.wikipedia.org/w/api.php?action=opensearch&search={enc_query}&limit=6&namespace=0&format=json"
                            r_search = requests.get(search_api, headers=headers, timeout=5)
                            if r_search.status_code != 200:
                                continue

                            s_data = r_search.json()
                            s_titles = s_data[1] if len(s_data) > 1 else []
                            for cand_t in s_titles:
                                if not self._is_safe_title_match(entity_name or resolved_title, cand_t):
                                    continue

                                log5(f"[EnvoyExecutionLayer5] OpenSearch verified match: '{cand_t}'")
                                enc_cand = urllib.parse.quote(cand_t)
                                r_cand = requests.get(
                                    f"https://{wiki_lang}.wikipedia.org/w/api.php?action=query&titles={enc_cand}&prop=extracts&explaintext=1&format=json&redirects=1",
                                    headers=headers,
                                    timeout=10,
                                )
                                if r_cand.status_code == 200:
                                    c_pages = r_cand.json().get("query", {}).get("pages", {})
                                    if c_pages and "-1" not in c_pages:
                                        wiki_data = r_cand.json()
                                        pages = c_pages
                                        resolved_title = cand_t
                                        content = r_cand.content
                                        text_data = r_cand.text
                                        found_match = True
                                        break

                    related_titles = []
                    if not pages or "-1" in pages:
                        def approved_fallback(url):
                            result = checker(url, user_approved=approved)
                            if isinstance(result, dict):
                                return result.get("allowed") is True and str(
                                    result.get("decision_type") or result.get("decision") or result.get("status") or ""
                                ).upper() not in {"PENDING_UI_APPROVAL", "DENY", "DENIED", "BLOCK", "BLOCKED", "REJECT"}
                            return (getattr(result, "allowed", None) is True and str(
                                getattr(result, "decision_type", None) or getattr(result, "decision", None)
                                or getattr(result, "status", None) or ""
                            ).upper() not in {"PENDING_UI_APPROVAL", "DENY", "DENIED", "BLOCK", "BLOCKED", "REJECT"})

                        search_url = (
                            f"https://{wiki_lang}.wikipedia.org/w/api.php?"
                            + urllib.parse.urlencode({
                                "action": "query", "list": "search", "srnamespace": 0,
                                "srsearch": entity_name or resolved_title, "srlimit": 5,
                                "format": "json",
                            })
                        )
                        search_response = requests.get(search_url, headers=headers, timeout=5) if approved_fallback(search_url) else None
                        if search_response is not None and search_response.status_code == 200:
                            results = search_response.json().get("query", {}).get("search", [])
                            related_titles = list(dict.fromkeys(
                                row["title"] for row in results if row.get("title")
                            ))
                            safe_titles = [
                                title for title in related_titles
                                if self._is_safe_title_match(entity_name or resolved_title, title)
                            ]
                            if len(safe_titles) == 1:
                                candidate = safe_titles[0]
                                candidate_url = (
                                    f"https://{wiki_lang}.wikipedia.org/w/api.php?"
                                    + urllib.parse.urlencode({
                                        "action": "query", "titles": candidate, "prop": "extracts",
                                        "explaintext": 1, "format": "json", "redirects": 1,
                                    })
                                )
                                candidate_response = requests.get(candidate_url, headers=headers, timeout=10) if approved_fallback(candidate_url) else None
                                if candidate_response is not None and candidate_response.status_code == 200:
                                    candidate_pages = candidate_response.json().get("query", {}).get("pages", {})
                                    if candidate_pages and "-1" not in candidate_pages:
                                        pages = candidate_pages
                                        resolved_title = candidate
                                        content = candidate_response.content
                                        text_data = candidate_response.text

                    if not pages or "-1" in pages:
                        display_name = (resolved_title or entity_name).capitalize()
                        self.mark_failed(entity_name or resolved_title)
                        log5(f"[EnvoyExecutionLayer5] No verified Wikipedia title for '{display_name}'. Rejecting addition to KG.")
                        err_summary = (
                            f"I couldn't find a matching Wikipedia article for '{display_name}'."
                            if is_en
                            else f"Pre „{display_name}“ sa nepodarilo nájsť zodpovedajúci článok na Wikipédii."
                        )
                        if related_titles:
                            hint = " Search results: " if is_en else " Výsledky vyhľadávania: "
                            err_summary += hint + ", ".join(related_titles) + "."

                        raw_data = {
                            "status": "not-found",
                            "status_code": 404,
                            "headers": dict(response.headers),
                            "content": content,
                            "text": text_data,
                            "title": display_name,
                            "summary": err_summary,
                        }
                        self.quarantine.store_raw(url, raw_data)

                        return {
                            "status": "envoy-not-found",
                            "url": url,
                            "error": err_summary,
                            "degraded": HealthMonitor5.is_degraded(),
                        }

                    # 3. Štandardné spracovanie nájdeného článku + Triage rozcestníkov
                    combined_extracts = []
                    final_title = resolved_title or ("Unknown Entity" if is_en else "Neznáma entita")

                    for page_id, page_info in pages.items():
                        if page_id == "-1":
                            continue
                        final_title = page_info.get("title", final_title)
                        extract = page_info.get("extract", "")
                        if extract:
                            combined_extracts.append(extract)

                    if combined_extracts:
                        raw_extract = "\n\n".join(combined_extracts)

                        habitat_choices = self._habitat_disambiguation_choices(raw_extract) if habitat_query else []
                        triage_res = None if habitat_choices else self._triage_disambiguation(
                            entity_name or resolved_title, raw_extract, headers, wiki_lang=wiki_lang
                        )
                        if triage_res:
                            final_title, raw_extract = triage_res
                            log5(
                                "[EnvoyExecutionLayer5] [TRIAGE SUCCESS] Replaced"
                                f" disambiguation with article '{final_title}'"
                            )

                        # MediaWiki extracts are plaintext. Keep the article lead
                        # separate from section headings and downstream article noise.
                        wiki_lead = re.split(r"(?m)^\s*={2,}[^\n]+?={2,}\s*$", raw_extract, maxsplit=1)[0].strip()
                        text_data = (
                            f"<html><head><title>{escape(final_title)}</title></head>"
                            f"<body><p>{escape(wiki_lead or raw_extract)}</p></body></html>"
                        )
                        log5(
                            "[EnvoyExecutionLayer5] Successfully extracted deep context"
                            f" knowledge for '{final_title}'"
                        )
                    else:
                        self.mark_failed(entity_name or resolved_title)
                        err_no_data = (
                            f"No valid data extract found for '{final_title}'."
                            if is_en
                            else f"Pre entitu '{final_title}' sa nenašiel žiadny použiteľný text."
                        )
                        return {
                            "status": "envoy-not-found",
                            "url": url,
                            "error": err_no_data,
                            "degraded": HealthMonitor5.is_degraded(),
                        }
                except Exception as e:
                    log5(f"[EnvoyExecutionLayer5] Failed to parse Wikipedia JSON: {e}")
                    self.mark_failed(entity_name or resolved_title)
                    return {
                        "status": "envoy-error",
                        "url": url,
                        "error": f"JSON parse error: {e}",
                        "degraded": HealthMonitor5.is_degraded(),
                    }

            raw_data = {
                "status": "ok",
                "status_code": response.status_code,
                "headers": dict(response.headers),
                "content": content,
                "text": text_data,
            }

            self.quarantine.store_raw(url, raw_data)
            if formation_query:
                heading = r"Formation|Mechanism" if is_en else r"Vznik|Mechanizmus vzniku"
                section = re.search(
                    rf"(?mi)^=+\s*(?:{heading})\s*=+[^\S\n]*\n([\s\S]+?)(?=^\s*=+[^\n]+=+\s*$|\Z)",
                    raw_extract,
                )
                paragraphs = re.split(r"\n\s*\n", (section[1] if section else raw_extract).strip())
                cause = (r"\bcaus\w*\b|\bbecause\b|\bdue to\b|\bforms? when\b|\boccurs? when\b"
                         if is_en else
                         r"\bspôsob\w*\b|\bpretože\b|\bv dôsledku\b|\bvznik(?:á|ajú)(?:\s+vtedy)?\s*,?\s+keď\b")
                candidates = [
                    " ".join(p.split()) for p in paragraphs
                    if 12 <= len(p.split()) and len(p) <= 2200
                    and not p.lstrip().startswith(("=", "*"))
                    and (section or re.search(cause, p, re.I))
                    and not re.search(r"the word comes|etymolog|pôvod slova", p, re.I)
                ]
                optics = (r"temperatur|refract|light rays|image" if is_en else
                          r"teplot|lom svetla|lúč|obraz")
                explanation = max(
                    candidates, key=lambda p: len(set(re.findall(optics, p.casefold()))), default=""
                )
                return {"status": "envoy-success",
                        "normalized": {"formation": explanation}}
            if habitat_query:
                habitat = self._habitat_from_article(raw_extract, entity_name, final_title)
                return {
                    "status": "envoy-success",
                    "normalized": {"title": final_title, "vyskyt": habitat,
                                   "habitat_choices": habitat_choices},
                }
            normalized = self.normalizer.normalize(raw_data)

            return {
                "status": "envoy-success",
                "url": url,
                "normalized": normalized,
                "degraded": HealthMonitor5.is_degraded(),
            }

        res = ErrorHandler5.safe_execute(
            _exec,
            context={"url": target_search_url},
            fallback={
                "status": "envoy-error",
                "error": "ENVOY HTTP execution failed or timed out.",
                "degraded": HealthMonitor5.is_degraded(),
            },
        )
        if res.get("status") in {"envoy-error", "envoy-not-found"}:
            self.mark_failed(entity_name or resolved_title)
        return res
