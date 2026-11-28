from runtime5.security.permission_matrix_5_x import PermissionMatrix5_x
from runtime5.security.family_safety_rules_5_x import FamilySafetyRules5_x
from runtime5.security.identity_engine_3_1 import IdentityEngine3_1
from runtime5.security.behavior_filter import BehaviorFilter
from runtime5.security.contextual_behavior_engine_5 import ContextualBehaviorEngine5


class DecisionGate5:
    """
    Primitive ALLOW/DENY gate.
    COLNIK is intentionally simple and cannot be influenced by autonomy.
    """

    def evaluate(self, context):
        """
        Finálna brána nad autonómiou.
        Všetky moduly musia byť SAFE → ALLOW.
        Ak ktorýkoľvek modul vráti riziko → DENY.
        """

        raw_text = context.get("input", "") or context.get("raw", "")

        # 1. Identity check
        identity = IdentityEngine3_1().get_identity(context)
        if identity in ["STRANGER", "UNKNOWN", None]:
            return "DENY"

        # 2. Permission matrix
        perm = PermissionMatrix5_x().check(context)
        if perm != "ALLOW":
            return "DENY"

        # 3. Family safety rules
        family = FamilySafetyRules5_x().evaluate(
            {"role": identity},
            {"input": raw_text}
        )
        if not family.get("allowed", False):
            return "DENY"

        # 4. Behavior filter
        behavior = BehaviorFilter().scan({"input": raw_text})
        if behavior != "SAFE":
            return "DENY"

        # 5. Contextual behavior engine
        ctx = ContextualBehaviorEngine5().validate({"input": raw_text})
        if ctx != "CONTEXT_OK":
            return "DENY"

        # Ak všetko prešlo → ALLOW
        return "ALLOW"
