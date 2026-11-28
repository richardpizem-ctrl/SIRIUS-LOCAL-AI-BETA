# runtime5/policy_engine_5.py
# SIRIUS LOCAL AI – ENVOY Policy Engine 5.x

from pathlib import Path
import json
import re
from runtime5.logging_5 import log5


class PolicyEngine5:
    """
    ENVOY Policy Engine 5.x
    Evaluates ENVOY requests against JSON-defined rules.
    """

    def __init__(self, policy_file):
        self.policy_file = Path(__file__).resolve().parents[1] / policy_file
        self.rules = []
        self.load()

    # --------------------------------------------------------
    # LOAD RULES
    # --------------------------------------------------------
    def load(self):
        try:
            with open(self.policy_file, "r", encoding="utf-8") as f:
                data = json.load(f)

                if isinstance(data, dict):
                    self.rules = data.get("rules", [])
                elif isinstance(data, list):
                    self.rules = data
                else:
                    self.rules = []

            log5(f"[PolicyEngine5] Loaded {len(self.rules)} rules.")
        except Exception as e:
            log5(f"[PolicyEngine5] ERROR loading rules: {e}")
            self.rules = []

    # --------------------------------------------------------
    # EVALUATE INTENT
    # --------------------------------------------------------
    def evaluate(self, intent: str):
        """
        Returns:
            "ALLOW" | "DENY" | "WARN"
        """

        if not self.rules:
            return 'DENY'

        for rule in self.rules:
            effect = rule.get("effect", "allow").upper()
            pattern = rule.get("pattern", "")
            reason = rule.get("reason", "No reason provided.")

            if not pattern:
                continue

            try:
                if re.search(pattern, intent, re.IGNORECASE):
                    log5(f"[PolicyEngine5] MATCH intent='{intent}' → effect={effect} ({reason})")
                    return effect
            except re.error:
                log5(f"[PolicyEngine5] Invalid regex: {pattern}")

        return "ALLOW"
