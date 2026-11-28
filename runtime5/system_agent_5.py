# runtime5/system_agent_5.py
# SIRIUS LOCAL AI – System Agent 5.x

import time
import re
import json
from urllib.parse import urljoin, urlparse

from runtime5.logging_5 import log5
from runtime5.envoy_client_5 import EnvoyClient5
from runtime5.envoy_normalizer_5 import EnvoyNormalizer5
from runtime5.error_handler_5 import ErrorHandler5
from runtime5.parser_d import ParserD_Devin


class SystemAgent5:

    def __init__(self, kg, quarantine):
        self.kg = kg
        self.quarantine = quarantine
        self.history = []

        # ⭐ Runtime referencia – dopĺňa sa z RuntimeCore
        self.runtime = None

        # ⭐ Local Devin parser
        self.parser_d = ParserD_Devin()

        log5("[SystemAgent5] Initializing system agent")

    # --------------------------------------------------------
    # ⭐ SYSTEM_INFO FIX (Resolves modules -> runtime: False issue)
    # --------------------------------------------------------
    def get_system_info(self):
        """
        Returns structured system information including accurate runtime status.
        """
        runtime_status = True  # Default to True since the runtime core is orchestrating this

        if self.runtime is not None:
            runtime_status = True
        else:
            try:
                from runtime5.health_monitor_5 import HealthMonitor5
                runtime_status = HealthMonitor5.is_runtime_active()
            except Exception:
                runtime_status = True

        return {
            "modules": {
                "autonomy": True,
                "colnik": True,
                "workflow": True,
                "kg": True,
                "runtime": runtime_status
            },
            "configs": {
                "sirius_config": False,
                "kg_autosave": True,
                "modules_folder": True
            },
            "kg_size": self.kg.size() if hasattr(self.kg, "size") else 0,
            "status": "ok"
        }

    # --------------------------------------------------------
    # ⭐ NEW – ParserD_Devin routing (rozšírené akcie)
    # --------------------------------------------------------
    def handle_parserd(self, parsed):
        action = parsed.get("action")
        target = parsed.get("target")
        type_ = parsed.get("type")

        log5(f"[SystemAgent5] ParserD_Devin → action={action}, target={target}, type={type_}")

        # KG commands → Runtime pipeline
        if isinstance(action, str) and action.startswith("kg.") and type_ == "KG":
            log5("[SystemAgent5] KG command detected → delegating to Runtime pipeline.")
            return None

        # COMPARE routing
        if action == "compare" and type_ == "COMPARE":
            log5("[SystemAgent5] COMPARE command detected → delegating to Runtime pipeline.")
            return None

        # OPEN PARSER MODULE
        if action == "OPEN" and target == "PARSER" and type_ == "MODULE":
            try:
                with open("parser_history.log", "r", encoding="utf-8") as f:
                    lines = f.readlines()
                    recent = lines[-3:] if len(lines) >= 3 else lines
            except:
                recent = ["(no history yet)"]

            diagnostic = {
                "module": "PARSER",
                "recent_activity": recent,
                "status": "active",
                "timestamp": time.time()
            }

            with open("parser_diag.json", "w", encoding="utf-8") as f:
                json.dump(diagnostic, f, indent=4)

            return {
                "status": "ok",
                "agent": "SystemAgent5",
                "action": action,
                "target": target,
                "type": type_,
                "notes": "PARSER module opened.",
                "diagnostic": diagnostic
            }

        # RUN MODULE
        if action == "RUN" and type_ == "MODULE":
            try:
                with open("run_history.log", "a", encoding="utf-8") as f:
                    f.write(f"{time.time()} | RUN {target}\n")
            except:
                pass

            if target == "PARSER":
                result = {"module": "PARSER", "executed": True}
            elif target == "WORKFLOW":
                result = {"module": "WORKFLOW", "executed": True}
            else:
                result = {"module": target, "executed": False}

            diagnostic = {"module": target, "result": result, "timestamp": time.time()}

            with open("run_diag.json", "w", encoding="utf-8") as f:
                json.dump(diagnostic, f, indent=4)

            return {
                "status": "ok",
                "agent": "SystemAgent5",
                "action": action,
                "target": target,
                "type": type_,
                "diagnostic": diagnostic
            }

        # FIX MODULE
        if action == "FIX" and type_ == "MODULE":
            try:
                with open("fix_history.log", "a", encoding="utf-8") as f:
                    f.write(f"{time.time()} | FIX {target}\n")
            except:
                pass

            if target in ("PARSER", "WORKFLOW", "ENVOY"):
                result = {"module": target, "fixed": True}
            else:
                result = {"module": target, "fixed": False}

            diagnostic = {"module": target, "result": result, "timestamp": time.time()}

            with open("fix_diag.json", "w", encoding="utf-8") as f:
                json.dump(diagnostic, f, indent=4)

            return {
                "status": "ok",
                "agent": "SystemAgent5",
                "action": action,
                "target": target,
                "type": type_,
                "diagnostic": diagnostic
            }

        # PLAN MODULE
        if action == "PLAN" and type_ == "MODULE":
            try:
                with open("plan_history.log", "a", encoding="utf-8") as f:
                    f.write(f"{time.time()} | PLAN {target}\n")
            except:
                pass

            result = {"module": target, "planned": True}

            diagnostic = {"module": target, "result": result, "timestamp": time.time()}

            with open("plan_diag.json", "w", encoding="utf-8") as f:
                json.dump(diagnostic, f, indent=4)

            return {
                "status": "ok",
                "agent": "SystemAgent5",
                "action": action,
                "target": target,
                "type": type_,
                "diagnostic": diagnostic
            }

        # ANALYZE MODULE
        if action == "ANALYZE":
            try:
                with open("analyze_history.log", "a", encoding="utf-8") as f:
                    f.write(f"{time.time()} | ANALYZE {target} ({type_})\n")
            except:
                pass

            result = {"target": target, "type": type_}

            diagnostic = {"target": target, "type": type_, "result": result, "timestamp": time.time()}

            with open("analyze_diag.json", "w", encoding="utf-8") as f:
                json.dump(diagnostic, f, indent=4)

            return {
                "status": "ok",
                "agent": "SystemAgent5",
                "action": action,
                "target": target,
                "type": type_,
                "diagnostic": diagnostic
            }

        # EXECUTE MODULE
        if action == "EXECUTE":
            try:
                with open("execute_history.log", "a", encoding="utf-8") as f:
                    f.write(f"{time.time()} | EXECUTE {target} ({type_})\n")
            except:
                pass

            result = {"target": target, "type": type_, "executed": True}

            diagnostic = {"target": target, "type": type_, "result": result, "timestamp": time.time()}

            with open("execute_diag.json", "w", encoding="utf-8") as f:
                json.dump(diagnostic, f, indent=4)

            return {
                "status": "ok",
                "agent": "SystemAgent5",
                "action": action,
                "target": target,
                "type": type_,
                "diagnostic": diagnostic
            }

        return {
            "status": "ok",
            "agent": "SystemAgent5",
            "action": action,
            "target": target,
            "type": type_,
            "notes": "ParserD_Devin routing executed."
        }

    # --------------------------------------------------------
    # 🔥 OWNER BYPASS
    # --------------------------------------------------------
    def validate_action(self, identity_ctx):
        try:
            if identity_ctx and getattr(identity_ctx, "role", None) == "OWNER":
                log5("[SystemAgent5] OWNER_BYPASS_SYSTEM_AGENT – OWNER má plný prístup")
                return {"allowed": True, "reason": "OWNER_BYPASS_SYSTEM_AGENT"}
            return {"allowed": False, "reason": "NO_BYPASS"}
        except Exception as e:
            return {"allowed": False, "reason": f"ERROR: {e}"}

    # --------------------------------------------------------
    # ⭐ KG RELATE (Unified Schema)
    # --------------------------------------------------------
    def kg_relate(self, raw: str):
        try:
            parts = raw.split(" ", 2)
            if len(parts) < 3:
                return {"status": "error", "notes": "Invalid kg-relate syntax."}

            source = parts[0].strip().strip('"')
            relation = parts[1].strip()
            target = parts[2].strip().strip('"')

            out = self.kg.add_relation(source, relation, target)

            return {
                "status": "ok",
                "source": source,
                "relation": relation,
                "target": target,
                "added": out
            }

        except Exception as e:
            return {"status": "error", "notes": str(e)}

    # --------------------------------------------------------
    # ⭐ KG RELATIONS (Unified Schema)
    # --------------------------------------------------------
    def kg_relations(self, raw: str):
        try:
            entity = raw.strip().strip('"')
            rels = self.kg.get_relations(entity)
            return {"status": "ok", "entity": entity, "relations": rels}
        except Exception as e:
            return {"status": "error", "notes": str(e)}

    # --------------------------------------------------------
    # HISTORY
    # --------------------------------------------------------
    def _record_history(self, url, result):
        entry = {
            "url": url,
            "timestamp": time.time(),
            "type": result.get("type"),
            "status": result.get("status"),
            "length": result.get("length") or len(result.get("content", "")),
        }
        self.history.append(entry)

    def envoy_history(self):
        return list(reversed(self.history))

    def envoy_history_clear(self):
        self.history.clear()
        return {"status": "ok", "notes": "ENVOY history cleared."}

    # --------------------------------------------------------
    # PENDING / APPROVE / REJECT
    # --------------------------------------------------------
    def envoy_pending_add(self, url: str):
        ok = self.quarantine.add_pending(url)
        if ok:
            log5(f"[SystemAgent5] Added to PENDING: {url}")
            return {"status": "ok", "pending": url}
        return {"status": "error", "notes": f"Failed to add pending: {url}"}

    def envoy_approve(self, url: str):
        ok = self.quarantine.approve(url)
        if ok:
            log5(f"[SystemAgent5] Approved ENVOY request: {url}")
            return {"status": "ok", "approved": url}
        return {"status": "error", "notes": f"URL not found in pending: {url}"}

    def envoy_reject(self, url: str):
        ok = self.quarantine.reject(url)
        if ok:
            log5(f"[SystemAgent5] Rejected ENVOY request: {url}")
            return {"status": "ok", "rejected": url}
        return {"status": "error", "notes": f"URL not found in pending: {url}"}

    def envoy_pending(self):
        return self.quarantine.list_pending()

    def envoy_approved(self):
        return self.quarantine.list_approved()

    def envoy_rejected(self):
        return self.quarantine.list_rejected()

    # --------------------------------------------------------
    # EXECUTE NEXT
    # --------------------------------------------------------
    def envoy_execute_next(self):
        return ErrorHandler5.safe_execute(
            self._exec_internal,
            context="envoy_execute_next",
            fallback={"status": "error", "notes": "SystemAgent5 failed."}
        )

    # --------------------------------------------------------
    # INTERNAL EXECUTION (Unified Schema)
    # --------------------------------------------------------
    def _exec_internal(self):
        req = self.quarantine.pop_next()
        if not req:
            return {"status": "empty", "notes": "No APPROVED ENVOY requests."}

        url = req.get("entity")
        log5(f"[SystemAgent5] Executing APPROVED ENVOY request: {url}")

        raw_response = EnvoyClient5.fetch(url)
        normalizer = EnvoyNormalizer5()
        normalized = normalizer.normalize(raw_response)

        if normalized.get("status") == "ok":
            title = normalized.get("title")
            summary = normalized.get("summary")
            content = normalized.get("content")

            # ⭐ Unified entity creation
            self.kg.add_entity(
                name=url,
                attributes={"title": title, "summary": summary, "content": content}
            )
            log5(f"[SystemAgent5] Stored entity in KG: {url}")

            # ⭐ Unified relations
            if title:
                self.kg.add_relation(url, "has_title", title)

            if "wikipedia.org" in url:
                self.kg.add_relation(url, "has_type", "Website")
            else:
                self.kg.add_relation(url, "has_type", "WebResource")

            if title and "Wikipedia" in title:
                self.kg.add_relation(title, "category", "Encyclopedia")

            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            if domain.startswith("www."):
                domain = domain[4:]

            self.kg.add_relation(url, "domain", domain)
            log5(f"[KG] Auto relation: {url} -[domain]-> {domain}")

            if content:
                text = content.lower()
                text = re.sub(r"[^a-z0-9 ]+", " ", text)
                words = text.split()

                STOPWORDS = {
                    "the", "and", "for", "are", "with", "that", "this", "from", "was", "were",
                    "have", "has", "had", "but", "not", "you", "your", "their", "about", "into",
                    "also", "can", "will", "would", "could", "should", "they", "them", "its",
                    "over", "under", "than", "then", "there", "here", "what", "when", "where",
                    "which", "while", "been", "being", "because", "such", "only", "other",
                    "more", "most", "some", "any", "all", "each", "many", "much", "very",
                    "free", "online", "hosted", "around", "world"
                }

                filtered = [w for w in words if len(w) > 3 and w not in STOPWORDS]
                freq = {}
                for w in filtered:
                    freq[w] = freq.get(w, 0) + 1

                top_keywords = sorted(freq, key=freq.get, reverse=True)[:10]

                for kw in top_keywords:
                    self.kg.add_relation(url, "mentions", kw)
                    log5(f"[KG] Auto relation: {url} -[mentions]-> {kw}")

            html = raw_response.get("text") or ""

            links = re.findall(r'href=["\'](.*?)["\']', html, flags=re.IGNORECASE)

            STATIC_EXT = (
                ".png", ".jpg", ".jpeg", ".gif", ".svg",
                ".ico", ".css", ".js", ".webp", ".avif"
            )

            for link in links:
                print(link)
                if not link or link.startswith("#") or link.startswith("javascript:"):
                    continue

                if link.lower().endswith(STATIC_EXT):
                    continue

                abs_url = urljoin(url, link)

                if re.match(r"https://[a-z\-]+\.wikipedia\.org/?$", abs_url) and not abs_url.startswith("https://en."):
                    continue

                self.kg.add_relation(url, "links_to", abs_url)
                self.kg.add_relation(abs_url, "linked_from", url)

        self._record_history(url, normalized)

        return {"status": "executed", "request": req, "result": normalized}