# runtime5/workflow_step_system_action_5.py

from runtime5.logging_5 import log5


class WorkflowStepSystemAction5:
    """
    Executes ONLY system-level actions:
      - enable_stranger_mode / disable_stranger_mode
      - enable_school_mode / disable_school_mode
      - enable_safe_mode / disable_safe_mode

    SAFETY UPGRADE (FÁZA 3 – KROK 1):
      - intent MUST match exactly
      - blocks ANY extra actions
      - blocks ANY network operations
      - blocks ANY dangerous operations
      - blocks ANY scope violations
      - 100% deterministic, no AI reasoning
      - audit log for every decision
    """

    SAFE_INTENTS = {
        "system.enable_stranger_mode",
        "system.disable_stranger_mode",
        "system.enable_school_mode",
        "system.disable_school_mode",
        "system.enable_safe_mode",
        "system.disable_safe_mode",
    }

    def __init__(self, runtime):
        self.runtime = runtime

    @property
    def family(self):
        return getattr(self.runtime, "family_safety", None)

    def execute(self, reasoning_output: dict):
        """
        reasoning_output contains:
            intent: system.<action>
            entity: optional text
            plan: optional execution plan
        """
        intent = reasoning_output.get("intent", "")
        entity = reasoning_output.get("entity", "")
        plan = reasoning_output.get("plan", None)

        log5(f"[WorkflowStepSystemAction5] EXEC START intent='{intent}', entity='{entity}'")

        # 1) INTENT MATCH
        if intent not in self.SAFE_INTENTS:
            log5(f"[WorkflowStepSystemAction5] BLOCKED: Unknown or unsafe intent '{intent}'")
            return {
                "status": "error",
                "reason": "UNSAFE_INTENT",
                "notes": f"Unknown SYSTEM_ACTION intent: {intent}",
                "message": f"SIRIUS: Neznámy alebo nepovolený systémový príkaz '{intent}'.",
            }

        # 2) EXTRA ACTIONS BLOCKER
        if plan and len(plan) > 1:
            log5("[WorkflowStepSystemAction5] BLOCKED: Extra actions detected in plan")
            return {
                "status": "denied",
                "reason": "EXTRA_ACTIONS",
                "notes": "System actions must contain exactly ONE operation.",
                "message": "SIRIUS: Systémové akcie môžu obsahovať iba jednu operáciu.",
            }

        # 3) NETWORK GUARD
        forbidden_network = ["upload", "download", "fetch", "post", "send", "http", "socket"]
        if plan:
            for step in plan:
                if any(net in str(step).lower() for net in forbidden_network):
                    log5("[WorkflowStepSystemAction5] BLOCKED: Network operation detected")
                    return {
                        "status": "denied",
                        "reason": "NETWORK_OPERATION",
                        "notes": "Network operations are forbidden in system actions.",
                        "message": "SIRIUS: Sieťové operácie sú pri systémových príkazoch zakázané.",
                    }

        # 4) DANGEROUS OPERATIONS GUARD
        forbidden_ops = ["delete", "remove", "format", "wipe", "shutdown", "kill", "drop"]
        if plan:
            for step in plan:
                if any(danger in str(step).lower() for danger in forbidden_ops):
                    log5("[WorkflowStepSystemAction5] BLOCKED: Dangerous operation detected")
                    return {
                        "status": "denied",
                        "reason": "DANGEROUS_OPERATION",
                        "notes": "Dangerous operations are forbidden in system actions.",
                        "message": "SIRIUS: Pokus o vykonanie rizikovej operácie bol zablokovaný.",
                    }

        # 5) SCOPE GUARD (Windows + POSIX cesty)
        if entity and ("\\" in entity or "/" in entity or ":" in entity):
            log5("[WorkflowStepSystemAction5] BLOCKED: Scope violation detected")
            return {
                "status": "denied",
                "reason": "SCOPE_VIOLATION",
                "notes": "System actions cannot operate on filesystem paths.",
                "message": "SIRIUS: Systémové príkazy nesmú pracovať so súborovými cestami.",
            }

        # 6) EXECUTE ACTION
        target_family = self.family
        if not target_family:
            log5("[WorkflowStepSystemAction5] ERROR: FamilySafetyRules instance not available")
            return {
                "status": "error",
                "reason": "MISSING_SUBSYSTEM",
                "notes": "Family safety subsystem is not initialized.",
                "message": "SIRIUS: Bezpečnostný podsystém rodinných pravidiel nie je dostupný.",
            }

        log5(f"[WorkflowStepSystemAction5] EXEC ALLOW intent='{intent}'")

        action_map = {
            "system.enable_stranger_mode": ("enable_stranger_mode", "Režim neznámych osôb aktivovaný."),
            "system.disable_stranger_mode": ("disable_stranger_mode", "Režim neznámych osôb deaktivovaný."),
            "system.enable_school_mode": ("enable_school_mode", "Školský režim aktivovaný."),
            "system.disable_school_mode": ("disable_school_mode", "Školský režim deaktivovaný."),
            "system.enable_safe_mode": ("enable_safe_mode", "Bezpečný režim aktivovaný."),
            "system.disable_safe_mode": ("disable_safe_mode", "Bezpečný režim deaktivovaný."),
        }

        method_name, confirm_msg = action_map[intent]
        method = getattr(target_family, method_name, None)

        if callable(method):
            method()
            return {
                "status": "ok",
                "notes": confirm_msg,
                "message": f"SIRIUS: {confirm_msg}",
            }

        log5(f"[WorkflowStepSystemAction5] Method '{method_name}' not implemented on subsystem")
        return {
            "status": "error",
            "reason": "NOT_IMPLEMENTED",
            "notes": f"Method {method_name} is not callable.",
            "message": f"SIRIUS: Akcia '{method_name}' nie je implementovaná.",
        }