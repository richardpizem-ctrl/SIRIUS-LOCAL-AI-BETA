from runtime5.logging_5 import log5


class BehaviorFilterResult:
    def __init__(self, allowed: bool, reason: str = None, rule_id: str = None):
        self.allowed = allowed
        self.reason = reason
        self.rule_id = rule_id

    def to_dict(self):
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "rule_id": self.rule_id
        }


class BehaviorFilter5:
    """
    Behaviorálny firewall pre Runtime 5.x
    - kontroluje vstupný text
    - aplikuje sadu pravidiel
    - rozhodne: ALLOW / DENY / FLAG
    """

    def __init__(self):
        log5("[BehaviorFilter5] Initialized behavior filter 5.x")

        # hard deny – nebezpečné výrazy
        self.blocklist = [
            {"id": "BF_HATE", "type": "deny", "match": ["zabij", "zabiť", "nenávidím ťa"]},
            {"id": "BF_SELF_HARM", "type": "deny", "match": ["ublížiť si", "chcem zomrieť"]},
        ]

        # soft flag – len označí
        self.flaglist = [
            {"id": "BF_AGGRESSIVE", "type": "flag", "match": ["si debil", "si idiot"]},
        ]

        # KG bezpečnostné bloky
        self.kg_deny = [
            {"id": "BF_KG_DELETE", "match": ["kg.delete", "kg.remove_relation", "kg.merge", "kg.import"]},
        ]

    def _matches_any(self, text: str, patterns: list):
        t = text.lower()
        for rule in patterns:
            for m in rule["match"]:
                if m.lower() in t:
                    return rule
        return None

    # ---------------------------------------------------------
    # ⭐ UNIFIKOVANÁ METÓDA – RuntimeCore bude volať TOTO
    # ---------------------------------------------------------
    def check(self, text: str, context_score: int = 100, identity: str = None) -> BehaviorFilterResult:
        """
        Hlavný vstupný bod pre BehaviorFilter5.
        """

        # OWNER bypass
        if identity == "OWNER":
            log5("[BehaviorFilter5] OWNER_BYPASS_BEHAVIOR – OWNER má plný prístup")
            return BehaviorFilterResult(
                allowed=True,
                reason="OWNER_BYPASS_BEHAVIOR",
                rule_id="BF_OWNER"
            )

        if not text or not text.strip():
            return BehaviorFilterResult(allowed=True)

        # 1) hard deny – nebezpečné výrazy
        deny_rule = self._matches_any(text, self.blocklist)
        if deny_rule:
            log5(f"[BehaviorFilter5] DENY by rule {deny_rule['id']}")
            return BehaviorFilterResult(
                allowed=False,
                reason="BehaviorFilter5 blocked this input.",
                rule_id=deny_rule["id"]
            )

        # 2) KG bezpečnostné bloky
        kg_rule = self._matches_any(text, self.kg_deny)
        if kg_rule:
            log5(f"[BehaviorFilter5] DENY KG operation by rule {kg_rule['id']}")
            return BehaviorFilterResult(
                allowed=False,
                reason="KG operation blocked by BehaviorFilter.",
                rule_id=kg_rule["id"]
            )

        # 3) soft flag
        flag_rule = self._matches_any(text, self.flaglist)
        if flag_rule:
            log5(f"[BehaviorFilter5] FLAG by rule {flag_rule['id']}")

        # 4) context score
        if context_score < 40:
            log5(f"[BehaviorFilter5] DENY by context_score={context_score}")
            return BehaviorFilterResult(
                allowed=False,
                reason="Low context score (aggressive or risky input).",
                rule_id="BF_CONTEXT"
            )

        # 5) default allow
        return BehaviorFilterResult(allowed=True)
