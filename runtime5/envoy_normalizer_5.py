# runtime5/envoy_normalizer_5.py
# Modern ENVOY normalizer for Runtime 5.x
# SAFE VERSION + HYBRID EN-SK CLEAN v3 (100% grammar-safe + Contextual Semantic Extractor + Metric Extractor + Clean Sentence Polisher)

import datetime
import json
import re
from typing import Any, Dict, List, Optional, Set, Union

from bs4 import BeautifulSoup, Comment
from runtime5.logging_5 import log5

MAX_CONTENT = 50000


def strip_article_navigation(text: str) -> str:
    return re.sub(
        r"(?:^|(?<=[.!?])\s+)(?:"
        r"(?:podrobnosti|viac(?:\s+informácií)?)[^.!?]*?\bpozri\s+nižšie"
        r"|(?:for\s+more\s+(?:details|information)[^.!?,]*,?\s+)?see\s+below"
        r")\s*[.!?]?\s*$",
        "", text, flags=re.IGNORECASE,
    ).strip()


# Find boundaries on the original text, not on a cut buffer: a decimal
# or an abbreviation at the cut cannot become a sentence terminator.
_ABBREVIATION = re.compile(
    r"(?i)(?:\b(?:resp|napr|tzv|tzn|t\. j|t\.j|č|ods|str|p|pp|fig|mr|mrs|ms|dr|prof|vs|etc|e\.g|i\.e)|\b[A-Z])\.$"
)


def disambiguation_intro(text):
    return bool(re.match(
        r"(?is)^\s*(?:[^.!?\n:]{1,120}\s(?:môže\s+(?:byť|označovať)|may\s+(?:refer to|mean))\s*(?::|\b)|"
        r"[^.!?\n]{0,160}\b(?:rozlišovacia stránka|disambiguation page)\b)",
        text,
    ))


def article_lead(text):
    # A mathematical equality is not a MediaWiki heading. Require paired heading markers.
    return re.split(r"(?:^|\s)(={2,6})[^=\n]{1,120}\1(?=\s|$)", text, maxsplit=1)[0].strip()


def complete_article_excerpt(text, max_chars=450):
    text = " ".join(strip_article_navigation(text).split())
    if not text or disambiguation_intro(text):
        return ""
    boundary = 0
    for m in re.finditer(r"""[.!?]+["“”’»]?(?=\s|$)""", text):
        end = m.end()
        if end > max_chars:
            break
        prefix = text[:end]
        if "..." in m.group() or _ABBREVIATION.search(prefix.rstrip('"“”’»')):
            continue
        if prefix.count("(") == prefix.count(")") and prefix.count("[") == prefix.count("]"):
            boundary = end
    return text[:boundary].strip()


# ------------------------------------------------------------
# HYBRID EN-SK CLEAN v3
# ------------------------------------------------------------
class HybridCleanV3:
    """Inteligentný hybridný normalizátor:
    - SK skloňovanie (motor/motora, les/lese…)
    - SK plurály (primaty → primat)
    - EN slová sa nemenia
    - technické slová sa nemenia
    - príkazy KG sa NIKDY neupravujú
    - žiadne deštruktívne odrezávanie koncoviek
    """

    TECHNICAL_WORDS = {
        "prevodovka",
        "karburator",
        "karburátor",
        "alternator",
        "alternátor",
        "diferencial",
        "diferenciál",
        "spojka",
        "kompresor",
        "ventilator",
        "ventilátor",
        "chladic",
        "chladič",
        "internet",
        "protokol",
        "server",
        "router",
    }

    SK_DECLENSIONS = {
        "motora": "motor",
        "motore": "motor",
        "lese": "les",
        "dome": "dom",
        "obale": "obal",
        "primaty": "primat",
        "primáty": "primat",
        "zvierata": "zviera",
        "zvieratá": "zviera",
    }

    def clean_word(self, w: str) -> str:
        lw = w.lower().strip()

        if lw in self.TECHNICAL_WORDS:
            return w
        if lw in self.SK_DECLENSIONS:
            return self.SK_DECLENSIONS[lw]
        if re.match(r"^[a-zA-Z]+$", w):
            return w
        return w

    def clean_text(self, text: str) -> str:
        words = text.split()
        cleaned = [self.clean_word(w) for w in words]
        return " ".join(cleaned)


# ------------------------------------------------------------
# ENVOY NORMALIZER 5.x
# ------------------------------------------------------------
class EnvoyNormalizer5:

    KNOWN_ENTITY_FIXES = {
        "korytn acka": "korytnačka",
        "korytnacka": "korytnačka",
        "kava": "káva",
        "kavala": "káva",
        "telefon": "telefón",
        "ericsson": "telefón",
        "skrypt": "skript",
        "skryta vasen": "skript",
        "skrytá vášeň": "skript",
        "medved baribal": "medveď baribal",
        "baribal": "medveď baribal",
    }

    def __init__(self, runtime=None):
        log5(
            "[EnvoyNormalizer5] Initialized normalizer 5.x with Contextual Semantic"
            " Extractor & Metric Extractor"
        )
        self.cleaner = HybridCleanV3()
        self.runtime = runtime
        self.kg = getattr(runtime, "kg", None) if runtime else None

    def _get_kg(self):
        if self.kg:
            return self.kg
        try:
            from runtime5.kg_core import KnowledgeGraph

            self.kg = KnowledgeGraph()
            return self.kg
        except Exception:
            return None

    def _filter_disambiguation_and_noise(self, text: str) -> str:
        """Odstráni biografický šum z rozcestníkov (napr. zoznamy nositeľov priezviska,
        roky narodenia/úmrtia), ak ide o všeobecný vecný pojem či remeslo.
        """
        if not text:
            return ""

        raw_query = ""
        if self.runtime:
            raw_query = str(getattr(self.runtime, "last_queried_raw_input", "") or "").lower()

        is_explicit_bio = any(
            w in raw_query for w in ["kto bol", "kto je", "prezident", "politik", "zivotopis", "biografia"]
        )

        lines = text.split("\n") if "\n" in text else [text]
        clean_lines = []

        for line in lines:
            line_str = line.strip()
            if not line_str:
                continue

            # 1. Odseknutie zoznamu priezvisk pri rozcestníkoch
            if not is_explicit_bio and any(
                p in line_str.lower() for p in ["priezvisko, pozri", "pozri (priezvisko)", "priezvisko:"]
            ):
                break

            # 2. Odfiltrovanie riadkov s rokmi narodenia a úmrtia (* 1912, 1903 – 1974)
            if not is_explicit_bio:
                if re.search(r"\(\*\s*\d{4}\)", line_str) or re.search(r"\(\d{4}\s*[–-]\s*\d{4}\)", line_str):
                    continue
                if any(
                    occ in line_str.lower()
                    for occ in ["slovenský dôstojník", "slovenský rapper", "slovenský futbalista", "účastník snp"]
                ):
                    continue

            clean_lines.append(line_str)

        result = " ".join(clean_lines).strip()

        # 3. Očistenie úvodnej vety rozcestníka "X môže byť: "
        if "môže byť:" in result.lower():
            result = re.sub(r"^[^:]+môže byť:\s*", "", result, flags=re.IGNORECASE).strip()

        # Remove inline navigation notes without cutting off the definition.
        result = re.sub(
            r"\s*\([^()]*\b(?:pozri\s+nižšie|see\s+below)\b[^()]*\)",
            "", result, flags=re.IGNORECASE,
        )
        result = re.sub(
            r"(^|(?<=[.!?])\s+)(?:pozri|see also)\s+[^.!?]*(?:[.!?]|$)",
            r"\1", result, flags=re.IGNORECASE,
        ).strip()

        return strip_article_navigation(result)

    def _clean_and_truncate_summary(self, text: str, max_chars: int = 450) -> str:
        """Odstráni technický balast Wikipédie, rozcestníkový šum a oreže text na konci vety."""
        if not text:
            return ""

        # 1. Odstránenie značiek sekcií/nadpisov Wikipédie (napr. == Nadpis ==)
        cleaned = re.sub(r"={2,}\s*[^=]+?\s*={2,}", " ", text)

        # 2. Filter rozcestníkov
        cleaned = self._filter_disambiguation_and_noise(cleaned)

        # 3. Odstránenie viacnásobných medzier
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

        if len(cleaned) <= max_chars:
            return cleaned

        candidate = cleaned[:max_chars]

        # 4. Hľadanie prirodzeného konca vety
        sentence_end_matches = list(re.finditer(r"[.!?](?=\s|$)", candidate))
        for match in reversed(sentence_end_matches):
            sentence_prefix = candidate[:match.end()]
            if sentence_prefix.count("(") == sentence_prefix.count(")"):
                return sentence_prefix.strip()

        last_space_idx = candidate.rfind(" ")
        if last_space_idx != -1:
            return candidate[:last_space_idx].strip() + "..."

        return candidate.strip() + "..."

    def _clean_entity_key(self, text: str) -> str:
        """Odstráni rozseknuté medzery v slovách a opraví známe omyly."""
        if not text:
            return ""
        norm = " ".join(text.strip().lower().split())

        if norm in self.KNOWN_ENTITY_FIXES:
            return self.KNOWN_ENTITY_FIXES[norm]

        words = norm.split()
        if len(words) == 2 and len(words[0]) >= 4 and len(words[1]) <= 4:
            joined = "".join(words)
            if joined in self.KNOWN_ENTITY_FIXES:
                return self.KNOWN_ENTITY_FIXES[joined]
        return norm

    def _is_noise_or_path(self, text: str) -> bool:
        if not isinstance(text, str):
            return True
        t = text.strip().lower()
        if ":" in t or "\\" in t or "/" in t or "c:\\" in t:
            return True
        noise_words = {
            "som", "help", "ahoj", "uzivatel", "richard", "ls", "dir", "pwd", "cd", "no"
        }
        return t in noise_words

    def _extract_measurements_and_metrics(self, kg_instance, main_entity: str, text: str):
        """Autonómne extrahuje hmotnosť, výšku, dĺžku a číselné parametre z textu."""
        weight_match = re.search(
            r"(?:hmotnosť|hmnotosť|váha|váži|vazi)\s+(?:je\s+)?(?:od\s+)?([0-9]+(?:[.,][0-9]+)?(?:\s*(?:až|-|do)\s*[0-9]+(?:[.,][0-9]+)?)?)\s*(kg|kilogramov|kilogramy|t|ton|gramov|g)\b",
            text,
            re.IGNORECASE,
        )
        if weight_match:
            val = weight_match.group(1).strip()
            unit = weight_match.group(2).strip().lower()
            if unit in ["kilogramov", "kilogramy", "kilogram"]:
                unit = "kg"
            weight_str = f"{val} {unit}"
            kg_instance.set_attribute(main_entity, "vaha", weight_str)
            kg_instance.set_attribute(main_entity, "hmotnost", weight_str)
            log5(f"[EnvoyNormalizer5] Autonomously extracted metric: {main_entity}.vaha = '{weight_str}'")

        length_match = re.search(
            r"(?:dĺžku|dĺžka|výška|vysoký|dosahuje)\s+(?:tela\s+)?([0-9]+(?:[.,][0-9]+)?(?:\s*(?:až|-|do)\s*[0-9]+(?:[.,][0-9]+)?)?)\s*(metra|metrov|metre|m|centimetrov|centimetre|cm)\b",
            text,
            re.IGNORECASE,
        )
        if length_match:
            val = length_match.group(1).strip()
            unit = length_match.group(2).strip().lower()
            if unit in ["metra", "metrov", "metre"]:
                unit = "m"
            elif unit in ["centimetrov", "centimetre"]:
                unit = "cm"
            dim_str = f"{val} {unit}"
            kg_instance.set_attribute(main_entity, "velkost", dim_str)
            log5(f"[EnvoyNormalizer5] Autonomously extracted metric: {main_entity}.velkost = '{dim_str}'")

    def _extract_domain_phrases(self, text: str) -> List[str]:
        """Identifikuje kľúčové odborné viacslovné pojmy a ontologické kategórie."""
        text_lower = text.lower()
        domain_patterns = [
            r"\b(chemický prvok)\b",
            r"\b(alkalický kov)\b",
            r"\b(ušľachtilý plyn)\b",
            r"\b(periodická tabuľka)\b",
            r"\b(lítiová batéria)\b",
            r"\b(akumulátor)\b",
            r"\b(elektrický prúd)\b",
            r"\b(kresťanská sakrálna stavba)\b",
            r"\b(stavebná konštrukcia)\b",
            r"\b(kováčske remeslo)\b",
            r"\b(kováčstvo)\b",
            r"\b(planéta)\b",
            r"\b(joviálne planéty)\b",
            r"\b(mesiac)\b",
        ]
        found = []
        for pat in domain_patterns:
            matches = re.findall(pat, text_lower)
            for m in matches:
                clean_m = m.strip()
                if clean_m not in found:
                    found.append(clean_m)
        return found

    def _extract_and_store_semantic_nodes(self, title: str, text: str):
        """Rozoberie normalizovaný text výhradne na čisté doménové frázy a metriky."""
        if not title or not text:
            return

        kg_instance = self._get_kg()
        if not kg_instance:
            return

        cleaned_title_key = self._clean_entity_key(title)
        main_entity = cleaned_title_key if cleaned_title_key else title.strip().lower()

        kg_instance.add_entity(main_entity, {"type": "envoy_concept", "nazov": title})

        text_lower = text.lower()
        self._extract_measurements_and_metrics(kg_instance, main_entity, text)

        non_bio_blockers = [
            "vedný odbor", "vedná disciplína", "náuka", "veda", "vedecká disciplína",
            "odbor biológie", "spoločnosť", "technológia", "zariadenie", "prístroj",
            "telenovela", "seriál", "film", "mesto", "obec", "okres", "nábytok",
            "postup", "lekársky odbor", "medicínsky odbor", "chemický prvok", "kov",
            "remeslo", "človek zaoberajúci sa"
        ]
        is_blocked = any(re.search(r"\b" + re.escape(nb) + r"\b", text_lower) for nb in non_bio_blockers)

        bio_indicators = [
            "druh cicavca", "druh vtáka", "druh plaza", "druh ryby", "rod cicavcov",
            "rod vtákov", "rod plazov", "rod rýb", "čeľaď", "živočích", "cicavec",
            "vták", "plaz", "obojživelník", "zviera", "zvieratá", "rastlina", "strom"
        ]
        has_bio_indicators = any(re.search(r"\b" + re.escape(bi) + r"\b", text_lower) for bi in bio_indicators)
        is_biological_entity = has_bio_indicators and not is_blocked

        if is_biological_entity:
            geo_keywords_map = {
                "afrika": "Afrika", "subsaharská afrika": "Subsaharská Afrika",
                "tropická afrika": "Tropická Afrika", "severná afrika": "Severná Afrika",
                "južná afrika": "Južná Afrika", "ázia": "Ázia", "južná ázia": "Južná Ázia",
                "juhovýchodná ázia": "Juhovýchodná Ázia", "východná ázia": "Východná Ázia",
                "stredná ázia": "Stredná Ázia", "amerika": "Amerika", "južná amerika": "Južná Amerika",
                "stredná amerika": "Stredná Amerika", "severná amerika": "Severná Amerika",
                "európa": "Európa", "stredná európa": "Stredná Európa", "južná európa": "Južná Európa",
                "austrália": "Austrália", "antarktída": "Antarktída", "madagaskar": "Madagaskar",
                "galapágy": "Galapágy", "galapágach": "Galapágy", "slovensko": "Slovensko",
                "slovensku": "Slovensko", "dažďový prales": "Dažďové pralesy",
                "dažďové pralesy": "Dažďové pralesy", "dažďových pralesoch": "Dažďové pralesy",
                "savana": "Savany", "savanách": "Savany", "džungľa": "Džungle", "džungli": "Džungle"
            }

            vety = re.split(r"[.!?]\s+", text)
            found_geo = []

            for veta in vety:
                veta_lower = veta.lower()
                if any(k in veta_lower for k in ["výskyt", "vyskytuj", "žije", "žijú", "obýva", "obývajú", "rozšíren", "domovom", "endemit"]):
                    for kw, formal_name in geo_keywords_map.items():
                        if re.search(r"\b" + re.escape(kw) + r"\b", veta_lower) and formal_name not in found_geo:
                            found_geo.append(formal_name)

            if found_geo:
                habitat_str = ", ".join(found_geo)
                kg_instance.set_attribute(main_entity, "vyskyt", habitat_str)
                log5(f"[EnvoyNormalizer5] Autonomously extracted attribute '{main_entity}.vyskyt = {habitat_str}'")

        linked_tokens: Set[str] = set()
        domain_phrases = self._extract_domain_phrases(text)

        for phrase in domain_phrases:
            if phrase != main_entity and phrase not in linked_tokens and len(linked_tokens) < 10:
                kg_instance.add_entity(phrase, {"type": "semantic_concept"})
                kg_instance.add_relation(main_entity, "obsahuje_pojem", phrase)
                linked_tokens.add(phrase)

        log5(
            f"[EnvoyNormalizer5] Semantic extraction complete for '{main_entity}':"
            f" linked {len(linked_tokens)} clean domain phrases to KG: {list(linked_tokens)}"
        )

    def normalize(self, response: Union[Dict[str, Any], str]) -> Dict[str, Any]:
        log5("[EnvoyNormalizer5] Normalizing ENVOY response")

        if isinstance(response, str) and self._is_noise_or_path(response):
            log5(f"[EnvoyNormalizer5] BLOCKED noisy/path input from Envoy enrichment: {response}")
            return {
                "status": "error",
                "url": None,
                "type": "filtered",
                "title": None,
                "summary": "",
                "content": "",
                "level1": None,
                "notes": "Input blocked by EnvoyNormalizer5 noise guard.",
            }

        if isinstance(response, str):
            log5("[EnvoyNormalizer5] Received RAW STRING → wrapping safely")
            html = (response or "").strip()

            if not html:
                return {
                    "status": "error",
                    "url": None,
                    "type": "html",
                    "title": None,
                    "summary": "",
                    "content": "",
                    "level1": None,
                    "notes": "Empty string input (SAFE VERSION).",
                }

            if self._looks_like_url(html):
                summary = self._clean_and_truncate_summary(html, max_chars=300)
                content = html[:MAX_CONTENT]
                level1 = {
                    "level": 1,
                    "type": "web_metadata",
                    "url": None,
                    "title": None,
                    "summary": summary,
                    "timestamp": datetime.datetime.utcnow().isoformat(),
                    "source": "ENVOY",
                    "meta": {
                        "description": "",
                        "og_description": "",
                        "language": None,
                        "charset": None,
                    },
                }
                return {
                    "status": "ok",
                    "url": None,
                    "type": "html",
                    "title": None,
                    "summary": summary,
                    "content": content,
                    "level1": level1,
                    "notes": "Normalized HTML response (SAFE VERSION, URL-like string).",
                }

            return self._normalize_html_text(html, url=None, safe_note="SAFE VERSION (raw string)")

        if not isinstance(response, dict):
            return {
                "status": "error",
                "url": None,
                "type": "html",
                "title": None,
                "summary": "",
                "content": "",
                "level1": None,
                "notes": "Invalid response type for EnvoyNormalizer5 (expected dict or str).",
            }

        if not response:
            return {
                "status": "error",
                "url": None,
                "type": "html",
                "title": None,
                "summary": "",
                "content": "",
                "level1": None,
                "notes": "Empty response dict.",
            }

        status = response.get("status")
        url = response.get("url")

        if url and self._is_noise_or_path(str(url)):
            log5(f"[EnvoyNormalizer5] BLOCKED URL/path from Envoy: {url}")
            return {
                "status": "error",
                "url": url,
                "type": "filtered",
                "title": None,
                "summary": "",
                "content": "",
                "level1": None,
                "notes": "URL blocked by EnvoyNormalizer5 noise guard.",
            }

        if status != "ok":
            return {
                "status": status,
                "url": url,
                "type": None,
                "title": None,
                "summary": None,
                "content": None,
                "level1": None,
                "notes": response.get("notes") or response.get("reason") or "Non-OK ENVOY response.",
            }

        html = response.get("text")
        raw = response.get("content", b"")

        if not html:
            if isinstance(raw, (bytes, bytearray)):
                try:
                    html = raw.decode("utf-8", errors="ignore")
                except Exception:
                    html = ""
            else:
                html = str(raw or "")

        html = (html or "").strip()

        if not html:
            return self._binary_fallback(url=url, raw=raw, note="No decodable text (SAFE VERSION).")

        if self._looks_binary(html):
            return self._binary_fallback(
                url=url, raw=raw, note="Binary/compressed-looking text (SAFE VERSION)."
            )

        return self._normalize_html_text(html, url=url, safe_note=None)

    def _looks_like_url(self, text: str) -> bool:
        t = text.strip().lower()
        if t.startswith("http://") or t.startswith("https://"):
            return True
        if " " in t:
            return False
        return "." in t and "/" in t

    def _looks_binary(self, text: str) -> bool:
        sample = text[:400]
        if not sample:
            return False

        non_printable = 0
        for ch in sample:
            if not ch.isprintable() and ch not in ("\n", "\r", "\t"):
                non_printable += 1

        return non_printable > 10

    def _binary_fallback(self, url: str, raw: Any, note: str) -> Dict[str, Any]:
        length = 0
        if isinstance(raw, (bytes, bytearray)):
            length = len(raw)
        else:
            try:
                length = len(str(raw))
            except Exception:
                length = 0

        summary = f"[binary or compressed content, {length} bytes]"
        content = summary

        level1 = {
            "level": 1,
            "type": "web_metadata",
            "url": url,
            "title": None,
            "summary": summary,
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "source": "ENVOY",
            "meta": {
                "description": "",
                "og_description": "",
                "language": None,
                "charset": None,
            },
        }

        return {
            "status": "ok",
            "url": url,
            "type": "binary",
            "summary": summary,
            "content": content,
            "level1": level1,
            "notes": f"Normalized HTML response (SAFE VERSION, {note})",
        }

    def _normalize_html_text(
        self, html: str, url: str, safe_note: str = None
    ) -> Dict[str, Any]:
        import warnings
        from bs4 import MarkupResemblesLocatorWarning

        warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)

        soup = BeautifulSoup(html, "html.parser")

        title = None
        if soup.title and soup.title.string:
            title = soup.title.string.strip()

        if not title:
            h1 = soup.find("h1")
            if h1:
                title = h1.get_text(strip=True)

        meta_desc = soup.find("meta", attrs={"name": "description"})
        meta_text = (
            meta_desc["content"].strip()
            if meta_desc and meta_desc.get("content")
            else ""
        )

        og_desc = soup.find("meta", property="og:description")
        og_text = (
            og_desc["content"].strip() if og_desc and og_desc.get("content") else ""
        )

        noscript_text = ""
        for ns in soup.find_all("noscript"):
            noscript_text += " " + ns.get_text(" ", strip=True)

        hydration_text = ""
        for script in soup.find_all("script"):
            if script.get("type") in ("application/json", "application/ld+json"):
                try:
                    data = json.loads(script.string or "")
                    hydration_text += " " + self._extract_json_text(data)
                except Exception:
                    pass
            if script.string:
                matches = re.findall(r"['\"]([^'\"]{5,})['\"]", script.string)
                for m in matches:
                    hydration_text += " " + m

        for tag in soup(["script", "style"]):
            tag.decompose()

        for c in soup.find_all(string=lambda t: isinstance(t, Comment)):
            c.extract()

        classic_text = soup.get_text(" ", strip=True)
        classic_text = re.sub(r"\s+", " ", classic_text).strip()

        full_text = " ".join(
            [meta_text, og_text, noscript_text, hydration_text, classic_text]
        )
        full_text = re.sub(r"\s+", " ", full_text).strip()

        if title and full_text.lower().startswith(title.lower()):
            full_text = full_text[len(title) :].strip()

        full_text = self._filter_disambiguation_and_noise(full_text)
        full_text = re.sub(r"\s+", " ", full_text).strip()
        full_text = self.cleaner.clean_text(full_text)

        # Normalization is strictly read-only. Arbitrary HTML is not a
        # reviewed graph premise; never create semantic nodes or attributes
        # as a side effect of extracting text.

        summary = self._clean_and_truncate_summary(full_text, max_chars=450) if full_text else ""
        content = full_text[:MAX_CONTENT] if full_text else ""

        level1 = {
            "level": 1,
            "type": "web_metadata",
            "url": url,
            "title": title,
            "summary": summary,
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "source": "ENVOY",
            "meta": {
                "description": meta_text,
                "og_description": og_text,
                "language": soup.html.get("lang") if soup.html else None,
                "charset": soup.meta.get("charset") if soup.meta else None,
            },
        }

        note = (
            "Normalized HTML response (modern extractor + Level 1 metadata + Robust"
            " Semantic KG)."
        )
        if safe_note:
            note = f"Normalized HTML response ({safe_note})."

        return {
            "status": "ok",
            "url": url,
            "type": "html",
            "title": title,
            "summary": summary,
            "content": content,
            "level1": level1,
            "notes": note,
        }

    def _extract_json_text(self, obj: Any) -> str:
        text = ""
        if isinstance(obj, dict):
            for v in obj.values():
                text += " " + self._extract_json_text(v)
        elif isinstance(obj, list):
            for item in obj:
                text += " " + self._extract_json_text(item)
        elif isinstance(obj, str):
            if len(obj) > 5:
                text += " " + obj
        return text.strip()
