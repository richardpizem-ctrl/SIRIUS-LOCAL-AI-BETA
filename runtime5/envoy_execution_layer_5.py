# runtime5/envoy_execution_layer_5.py
import difflib
from time import monotonic
import re
import unicodedata
import urllib.parse
import requests
from runtime5.error_handler_5 import ErrorHandler5
from runtime5.envoy_normalizer_5 import article_lead, complete_article_excerpt, disambiguation_intro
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
        "poranenie meniskusu": "Poranenie menisku",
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
        self.failed_lookups: dict[tuple[str,str],float] = {}

        log5(
            "[EnvoyExecutionLayer5] Initialized ENVOY Execution Layer 5.x (shared runtime)"
        )

    def _failure_key(self, entity_name, language):
        return language.upper(), unicodedata.normalize("NFC", entity_name.strip()).casefold()

    def is_failed(self, entity_name: str, language: str) -> bool:
        if not entity_name:
            return False
        key = self._failure_key(entity_name, language)
        expires = self.failed_lookups.get(key, 0)
        if expires <= monotonic():
            self.failed_lookups.pop(key, None)
            return False
        return True

    def mark_failed(self, entity_name: str, language: str) -> None:
        # Temporary negative lookup cache, scoped by exact spelling and language.
        if entity_name:
            now = monotonic()
            self.failed_lookups = {k:v for k,v in self.failed_lookups.items() if v>now}
            if len(self.failed_lookups)>=256:
                self.failed_lookups.pop(next(iter(self.failed_lookups)))
            self.failed_lookups[self._failure_key(entity_name,language)] = now+120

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

        # An unqualified term cannot authorize choosing a qualified sense.
        if c_norm != c_clean and q_norm != c_norm:
            return False
        if q_norm == c_norm:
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
        self, entity_name: str, headers: dict, wiki_lang: str = "sk", *, approved_url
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
            if not approved_url(opensearch_url):
                return search_term, ""
            resp = requests.get(opensearch_url, headers=headers, timeout=5, allow_redirects=False)
            if resp.status_code == 200:
                data = resp.json()
                titles = data[1] if len(data) > 1 else []

                if titles:
                    from .envoy_meanings import competing_titles
                    options=competing_titles(search_term,titles,wiki_lang.upper(),data[2] if len(data)>2 else [])
                    if options:return search_term,options
                    # 1. Presná zhoda bez ohľadu na diakritiku
                    for title in titles:
                        t_low = title.lower()
                        t_clean = t_low.strip()
                        t_no_acc = self._strip_accents(t_clean)
                        q_no_acc = self._strip_accents(search_term).lower()
                        q_raw_no_acc = self._strip_accents(low_clean)

                        if t_no_acc in (q_no_acc, q_raw_no_acc):
                            return title, ""

                    safe = list(dict.fromkeys(
                        title for title in titles
                        if not any(word in title.casefold() for word in blacklisted)
                        and (self._is_safe_title_match(search_term, title)
                             or self._is_safe_title_match(low_clean, title))
                    ))
                    if len(safe) == 1:
                        return safe[0], ""
        except Exception as e:
            log5(f"[EnvoyExecutionLayer5] OpenSearch warning: {e}")

        return search_term.capitalize(), ""

    @staticmethod
    def _article_url(title, wiki_lang, *, recipe=False):
        params = {
            "action": "query", "titles": title, "prop": "extracts|info|pageprops",
            "inprop": "url", "ppprop": "disambiguation", "explaintext": 1, "exsectionformat": "wiki",
            "format": "json", "redirects": 1,
        }
        if recipe:
            params.pop("explaintext")  # Keep structured recipe lists.
        return f"https://{wiki_lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)

    @staticmethod
    def _page_source(page, wiki_lang):
        title = page.get("title")
        for field in ("canonicalurl", "fullurl"):
            url = page.get(field)
            if not isinstance(url, str):
                continue
            try:
                parts = urllib.parse.urlsplit(url)
                if (parts.scheme == "https" and parts.netloc == f"{wiki_lang}.wikipedia.org"
                        and (parts.path.startswith("/wiki/") or parts.path == "/w/index.php")
                        and isinstance(title, str) and title.strip() and page.get("ns", 0) == 0):
                    return {"origin": "Wikipedia / Envoy" if wiki_lang == "en" else "Wikipédia / Envoy",
                            "article_title": title, "source_url": url}
            except ValueError:
                continue
        return {}

    @staticmethod
    def _is_disambiguation(page):
        return ("disambiguation" in (page.get("pageprops") or {})
                or disambiguation_intro(page.get("extract") or ""))

    def _qualified_lookup(self, entity, lang):
        # A qualifier must be explicit, not inferred from search ranking.
        # An enclosing article is permitted only with an exact subtopic heading.
        scopes = {
            "sk": {"na kolene": ("anatómia", "Kolenný kĺb"),
                   "v kolene": ("anatómia", "Kolenný kĺb"),
                   "v anatomii": ("anatómia", None), "v optike": ("optika", None),
                   "v hydrostatike": ("hydrostatika", None), "v hudbe": ("hudba", None)},
            "en": {"in the knee": ("anatomy", "Knee"), "of the knee": ("anatomy", "Knee"),
                   "in anatomy": ("anatomy", None), "in optics": ("optics", None),
                   "in hydrostatics": ("hydrostatics", None), "in music": ("music", None)},
        }
        normalized = self._strip_accents(entity).casefold()
        for qualifier, (domain, container) in scopes[lang].items():
            if normalized.endswith(" " + qualifier):
                topic = entity[:-(len(qualifier) + 1)].strip()
                if re.fullmatch(r"[\w -]{2,70}", topic):
                    return topic, domain, container
        return None

    def _named_section(self, text, topic):
        headings = list(re.finditer(r"(?m)^[ \t]*(={2,})[ \t]*(.*?)[ \t]*\1[ \t]*$", text))
        for i, heading in enumerate(headings):
            if self._strip_accents(heading[2]).casefold() == self._strip_accents(topic).casefold():
                return text[heading.end():headings[i+1].start() if i+1 < len(headings) else len(text)].strip()
        return ""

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

    def approved_public_recipe(self, dish, language, *, approved=False):
        """Dedicated exact cookbook provider, never a generic URL or KG learning."""
        from .cookbook_provider import lookup_recipe
        return lookup_recipe(dish, language, self.permission, approved=approved)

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

        claim = request.get("claim_search")
        if claim is not None:
            from inspektor_general.targeted_envoy import public_claim
            if (url or request.get("targeted_aspect") is not None or not public_claim(claim)
                    or language not in {"SK", "EN"}):
                return {"status": "envoy-error"}
            # This route searches only the approved text. It never follows a
            # result URL, downloads an article, caches, or publishes evidence.
            target_search_url = (
                f"https://{wiki_lang}.wikipedia.org/w/api.php?"
                + urllib.parse.urlencode({"action": "query", "list": "search",
                    "srnamespace": 0, "srsearch": claim, "srlimit": 5, "format": "json"}))
        targeted_aspect = request.get("targeted_aspect")
        if targeted_aspect is not None:
            from .envoy_aspects import ASPECTS, COUNT_FIELDS, aspect_excerpt, count_evidence, exact_source, suitable_topic
            entity_name = url.removeprefix("envoy://local/")
            if (not url.startswith("envoy://local/") or not suitable_topic(entity_name)
                    or targeted_aspect not in {*(spec[0] for spec in ASPECTS.values()), *COUNT_FIELDS, "recipe"}
                    or (targeted_aspect == "recipe" and language not in {"SK", "EN"})):
                return {"status": "envoy-error"}
            # For a known topic, query only its exact article. Do not send the
            # whole question to the web or treat a similarly named page as proof.
            target_search_url = self._article_url(entity_name, wiki_lang, recipe=targeted_aspect == "recipe")

        elif url.startswith("envoy://local/"):
            entity_name = url.replace("envoy://local/", "").strip()
            if is_en:
                entity_name = self._strip_leading_articles(entity_name)
            is_internal_query = True

            if self.is_failed(entity_name, language):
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

        if claim is not None:
            def read_claim_candidates():
                response = requests.get(target_search_url, headers=headers, timeout=8, allow_redirects=False)
                if response.status_code != 200:
                    return {"status": "envoy-error"}
                rows = response.json().get("query", {}).get("search", [])
                if not isinstance(rows, list):
                    return {"status": "envoy-error"}
                found = {}
                for row in rows[:5]:
                    if not isinstance(row, dict):
                        continue
                    title, page_id = row.get("title"), row.get("pageid")
                    if (row.get("ns") != 0 or not isinstance(title, str) or not title.strip()
                            or len(title) > 160 or not title.isprintable()
                            or any(char in title for char in "[]<>")
                            or type(page_id) is not int or page_id <= 0):
                        continue
                    found.setdefault(page_id, {"title": title,
                        "url": f"https://{wiki_lang}.wikipedia.org/?curid={page_id}"})
                return {"status": "envoy-candidates", "candidates": list(found.values())}
            return ErrorHandler5.safe_execute(read_claim_candidates,
                context={"action": "claim_candidate_search"}, fallback={"status": "envoy-error"})

        if targeted_aspect is not None:
            def read_targeted():
                response = requests.get(target_search_url, headers=headers, timeout=8, allow_redirects=False)
                if response.status_code != 200:
                    return {"status": "envoy-error"}
                pages = response.json().get("query", {}).get("pages", {})
                if not isinstance(pages, dict) or len(pages) != 1:
                    return {"status": "envoy-not-found"}
                page = next(iter(pages.values()))
                if not isinstance(page, dict) or "missing" in page or self._is_disambiguation(page):
                    return {"status": "envoy-not-found"}
                provenance = self._page_source(page, wiki_lang)
                if not exact_source(provenance, entity_name, language):
                    return {"status": "envoy-not-found"}
                if targeted_aspect == "recipe":
                    from .envoy_recipe import recipe_from_extract, recipe_source
                    if not recipe_source(provenance, entity_name, language):
                        return {"status": "envoy-not-found"}
                    recipe = recipe_from_extract(page.get("extract"), language)
                    if not recipe:
                        return {"status": "envoy-not-found"}
                    return {"status": "envoy-success", "normalized": {
                        "aspect": "recipe", "recipe": recipe, "provenance": provenance}}
                if targeted_aspect in COUNT_FIELDS:
                    count = count_evidence(page["title"], page.get("extract"), targeted_aspect, language)
                    if count is None:
                        return {"status": "envoy-not-found"}
                    return {"status": "envoy-success", "normalized": {
                        "aspect": targeted_aspect, "count": count, "provenance": provenance}}
                excerpt = aspect_excerpt(page["title"], page.get("extract"), targeted_aspect,
                                         "EN" if is_en else "SK")
                if not excerpt:
                    return {"status": "envoy-not-found"}
                return {"status": "envoy-success", "normalized": {
                    "aspect": targeted_aspect, "excerpt": excerpt, "provenance": provenance}}
            return ErrorHandler5.safe_execute(
                read_targeted, context={"url": target_search_url}, fallback={"status": "envoy-error"})
        qualification = self._qualified_lookup(entity_name, wiki_lang) if is_internal_query else None

        def approved_url(candidate):
            result = checker(candidate, user_approved=approved)
            if isinstance(result, dict):
                allowed = result.get("allowed")
                label = result.get("decision_type") or result.get("decision") or result.get("status")
            else:
                allowed = getattr(result, "allowed", None)
                label = (getattr(result, "decision_type", None) or getattr(result, "decision", None)
                         or getattr(result, "status", None))
            return allowed is True and str(label or "").upper() not in {
                "PENDING_UI_APPROVAL", "DENY", "DENIED", "BLOCK", "BLOCKED", "REJECT"
            }

        candidate_rows = None

        def search_context_options():
            nonlocal candidate_rows
            # Only the exact previously approved public topic is transmitted.
            # Candidate titles never authorize downloads, aliasing or writes.
            from .envoy_meanings import contextual_candidates, _qualifier
            from inspektor_general.targeted_envoy import public_claim
            if (not is_internal_query or formation_query or habitat_query or
                    not public_claim(entity_name)):
                return []
            search_url = f"https://{wiki_lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
                "action":"query","list":"search","srnamespace":0,"srsearch":entity_name,
                "srlimit":8,"format":"json"})
            if candidate_rows is None and not approved_url(search_url):
                return []
            try:
                if candidate_rows is None:
                    reply=requests.get(search_url,headers=headers,timeout=5,allow_redirects=False)
                    if reply.status_code!=200 or len(reply.text)>500000:
                        return []
                    candidate_rows=reply.json().get("query",{}).get("search",[])
                options=contextual_candidates(entity_name,candidate_rows,language)
                log5(f"[EnvoyExecutionLayer5] Context candidate titles: {[x['title'] for x in options]}")
                return options
            except (requests.RequestException,ValueError,TypeError,AttributeError):
                return []

        def choice_result(options):
            return {"status":"envoy-ambiguous","envoy_choices":options,
                    "error":"Choose a specific article." if is_en else "Vyber konkrétny článok."}

        if is_internal_query:
            if not qualification:
                resolved_title, alternatives = self._resolve_wikipedia_title(
                    entity_name, headers, wiki_lang=wiki_lang, approved_url=approved_url
                )
                if alternatives and not (formation_query or habitat_query):
                    return {"status":"envoy-ambiguous","envoy_choices":alternatives,
                            "error":"Choose a specific article." if is_en else "Vyber konkrétny článok."}
            if not resolved_title:
                resolved_title = entity_name
            if qualification:
                topic, domain, _ = qualification
                resolved_title = f"{topic} ({domain})"
            target_search_url = self._article_url(resolved_title, wiki_lang)
            log5(
                f"[EnvoyExecutionLayer5] Resolving internal entity '{entity_name}' ->"
                f" Exact Title Match '{resolved_title}' on {wiki_lang}.wikipedia.org"
            )

        def _exec():
            nonlocal target_search_url, resolved_title, entity_name, candidate_rows
            log5(f"[EnvoyExecutionLayer5] Performing HTTP GET: {target_search_url}")
            if is_internal_query and not approved_url(target_search_url):
                return {"status": "envoy-denied"}
            response = requests.get(target_search_url, headers=headers, timeout=10, allow_redirects=not is_internal_query)
            log5(f"[EnvoyExecutionLayer5] HTTP status: {response.status_code}")

            if is_internal_query and response.status_code == 403:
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

            if is_internal_query and response.status_code != 200:
                return {"status": "envoy-error", "error": f"HTTP {response.status_code}"}

            if is_internal_query:
                try:
                    wiki_data = response.json()
                    pages = wiki_data.get("query", {}).get("pages", {})

                    # 1. Ak článok chýba (-1), skúsime rozšírený OpenSearch fallback s diakritikou
                    if not qualification and pages and "-1" in pages:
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
                            if not approved_url(search_api):
                                continue
                            r_search = requests.get(search_api, headers=headers, timeout=5, allow_redirects=False)
                            if r_search.status_code != 200:
                                continue

                            s_data = r_search.json()
                            s_titles = s_data[1] if len(s_data) > 1 else []
                            from .envoy_meanings import competing_titles
                            alternatives=competing_titles(entity_name or resolved_title,s_titles,language,s_data[2] if len(s_data)>2 else [])
                            if alternatives and not (formation_query or habitat_query):
                                return {"status":"envoy-ambiguous","envoy_choices":alternatives,
                                        "error":"Choose a specific article." if is_en else "Vyber konkrétny článok."}
                            eligible = list(dict.fromkeys(
                                title for title in s_titles
                                if self._is_safe_title_match(entity_name or resolved_title, title)
                            ))
                            if len(eligible) != 1:
                                continue
                            for cand_t in eligible:
                                log5(f"[EnvoyExecutionLayer5] OpenSearch verified match: '{cand_t}'")
                                candidate_url = self._article_url(cand_t, wiki_lang)
                                if not approved_url(candidate_url):
                                    continue
                                r_cand = requests.get(candidate_url, headers=headers, timeout=10, allow_redirects=False)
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
                    if qualification and (len(pages) != 1 or "-1" in pages or any(
                        self._is_disambiguation(p) or
                        self._strip_accents(p.get("title", "")).casefold() != self._strip_accents(resolved_title).casefold()
                        for p in pages.values()
                    )):
                        pages = {}
                        topic, _, container = qualification
                        if container:
                            candidate_url = self._article_url(container, wiki_lang)
                            if approved_url(candidate_url):
                                fallback = requests.get(candidate_url, headers=headers, timeout=10, allow_redirects=False)
                                if fallback.status_code == 200:
                                    candidates = fallback.json().get("query", {}).get("pages", {})
                                    if len(candidates) == 1:
                                        p = next(iter(candidates.values()))
                                        section = self._named_section(p.get("extract", ""), topic)
                                        if (section and not self._is_disambiguation(p)
                                                and self._strip_accents(p.get("title", "")).casefold()
                                                == self._strip_accents(container).casefold()):
                                            pages = {"section": {**p, "extract": section}}
                    if not qualification and (not pages or "-1" in pages):
                        search_url = (
                            f"https://{wiki_lang}.wikipedia.org/w/api.php?"
                            + urllib.parse.urlencode({
                                "action": "query", "list": "search", "srnamespace": 0,
                                "srsearch": entity_name or resolved_title, "srlimit": 5,
                                "format": "json",
                            })
                        )
                        search_response = requests.get(search_url, headers=headers, timeout=5, allow_redirects=False) if approved_url(search_url) else None
                        if search_response is not None and search_response.status_code == 200:
                            results = search_response.json().get("query", {}).get("search", [])
                            candidate_rows = results
                            related_titles = list(dict.fromkeys(
                                row["title"] for row in results if row.get("title")
                            ))
                            safe_titles = [
                                title for title in related_titles
                                if self._is_safe_title_match(entity_name or resolved_title, title)
                            ]
                            if len(safe_titles) == 1:
                                candidate = safe_titles[0]
                                candidate_url = self._article_url(candidate, wiki_lang)
                                candidate_response = requests.get(candidate_url, headers=headers, timeout=10, allow_redirects=False) if approved_url(candidate_url) else None
                                if candidate_response is not None and candidate_response.status_code == 200:
                                    candidate_pages = candidate_response.json().get("query", {}).get("pages", {})
                                    if candidate_pages and "-1" not in candidate_pages:
                                        wiki_data = candidate_response.json()
                                        pages = candidate_pages
                                        resolved_title = candidate
                                        content = candidate_response.content
                                        text_data = candidate_response.text

                    if not pages or "-1" in pages:
                        options=search_context_options()
                        if options:
                            return choice_result(options)
                        display_name = (resolved_title or entity_name).capitalize()
                        self.mark_failed(entity_name or resolved_title, language)
                        log5(f"[EnvoyExecutionLayer5] No verified Wikipedia title for '{display_name}'. Rejecting addition to KG.")
                        err_summary = (
                            f"I couldn't find a matching Wikipedia article for '{display_name}'."
                            if is_en
                            else f"Pre „{display_name}“ sa nepodarilo nájsť zodpovedajúci článok na Wikipédii."
                        )
                        err_summary += (" Nothing was saved." if is_en else " Ni\u010d som neulo\u017eil.")
                        if related_titles:
                            hint = (" Unverified suggestions: " if is_en else
                                    " Neoveren\u00e9 n\u00e1vrhy: ")
                            choice = (" If one matches what you meant, ask a new question using its full title."
                                      if is_en else
                                      " Ak si niektor\u00fd myslel, zadaj nov\u00fa ot\u00e1zku s jeho cel\u00fdm n\u00e1zvom.")
                            err_summary += hint + ", ".join(related_titles[:5]) + "." + choice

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

                    pages = [p for p in pages.values() if "missing" not in p and p.get("extract")]
                    if len(pages) != 1:
                        return {"status": "envoy-not-found"}
                    page = pages[0]
                    final_title = page["title"]
                    raw_extract = page["extract"]
                    provenance = self._page_source(page, wiki_lang)
                    # A returned page title is not in itself proof of a redirect.
                    redirects = wiki_data.get("query", {}).get("redirects", ())
                    target = entity_name.casefold()
                    for link in redirects:
                        if link.get("from", "").casefold() == target:
                            target = link.get("to", "").casefold()
                    confirmed_redirect = target != entity_name.casefold() and target == final_title.casefold()
                    habitat_choices = self._habitat_disambiguation_choices(raw_extract) if habitat_query else []
                    if self._is_disambiguation(page) and not habitat_choices:
                        choices = []
                        if not formation_query and not habitat_query:
                            from .envoy_aspects import suitable_topic
                            from .envoy_meanings import extract_options
                            if suitable_topic(final_title) and page.get("ns", 0) == 0:
                                options_url = (f"https://{wiki_lang}.wikipedia.org/w/api.php?" +
                                               urllib.parse.urlencode({"action": "parse", "page": final_title,
                                                   "prop": "text", "format": "json", "formatversion": "2"}))
                                try:
                                    if approved_url(options_url):
                                        options_response = requests.get(options_url, headers=headers,
                                                                        timeout=5, allow_redirects=False)
                                        if options_response.status_code == 200 and len(options_response.text) <= 500000:
                                            row = options_response.json().get("parse", {})
                                            if (row.get("title", "").casefold() == final_title.casefold()
                                                    and row.get("ns", 0) == 0):
                                                choices = extract_options(row.get("text"), final_title, language)
                                except (requests.RequestException, ValueError, TypeError, AttributeError) as e:
                                    log5(f"[EnvoyExecutionLayer5] Meaning list unavailable: {e}")
                        if not choices:
                            choices=search_context_options()
                        return {
                            "status": "envoy-ambiguous",
                            "envoy_choices": choices,
                            "error": ("This term has multiple meanings. Please specify the field or a full article title."
                                      if is_en else "Pojem má viac významov. Uveď odbor alebo celý názov článku."),
                        }

                    # Keep only the selected article lead (or explicit named section).
                    wiki_lead = article_lead(raw_extract)
                    if not (formation_query or habitat_query):
                        excerpt = complete_article_excerpt(wiki_lead)
                        # Allow a bounded extension for an exact, sourced
                        # article only when the normal boundary falls inside
                        # a parenthetical. The result still needs a complete,
                        # balanced sentence; never save a clipped fragment.
                        if (not excerpt and provenance and page.get("ns", 0) == 0
                                and final_title.casefold() == entity_name.casefold()):
                            prefix = " ".join(wiki_lead.split())[:450]
                            if prefix.count("(") > prefix.count(")"):
                                excerpt = complete_article_excerpt(wiki_lead, max_chars=750)
                        if not excerpt or not provenance:
                            return {
                                "status": "envoy-incomplete",
                                "error": (("No recorded article URL; nothing was saved." if is_en else
                                           "Chýba presný odkaz na článok; nič som neuložil.") if not provenance else
                                          ("No complete text; nothing was saved." if is_en else
                                           "Chýba úplný text; nič som neuložil.")),
                            }
                except Exception as e:
                    log5(f"[EnvoyExecutionLayer5] Failed to parse Wikipedia JSON: {e}")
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
            if is_internal_query:
                # The generic HTML normalizer can write semantic nodes before
                # Runtime validates a definition. Keep article ingestion read-only here.
                # Reuse documented spelling forms; the write gate independently
                # checks their exact shape and provenance, never an open fuzzy
                # similarity. Redirects alone do not authorize any alias.
                forms=self.PHONETIC_AND_ACCENT_MAP_EN if is_en else self.PHONETIC_AND_ACCENT_MAP_SK
                known_form=forms.get(entity_name.casefold()) or forms.get(self._strip_accents(entity_name.casefold()))
                documented=bool(known_form and self._strip_accents(known_form.casefold())==
                                self._strip_accents(final_title.casefold()) and entity_name.casefold()!=final_title.casefold())
                normalized = {
                    "title": final_title, "summary": excerpt, "provenance": provenance,
                    "scope_kind": ("qualified" if qualification else "documented_form" if documented
                                   else "redirect" if confirmed_redirect else "exact"),
                }
                # A rejected meaning must not end the retrieval path when
                # explicit context can yield other read-only suggestions.
                from .envoy_meanings import _qualifier
                if _qualifier(entity_name)[1] or final_title.casefold()!=entity_name.casefold():
                    from inspektor_general.envoy_write_guard import make_sense
                    if make_sense(entity_name,normalized,language) is None:
                        options=search_context_options()
                        if options:
                            return choice_result(options)
            else:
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
        if res.get("status") == "envoy-not-found":
            self.mark_failed(entity_name or resolved_title, language)
        return res
