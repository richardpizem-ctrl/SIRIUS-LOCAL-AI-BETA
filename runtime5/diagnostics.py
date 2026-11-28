"""Shared diagnostic events for TECHNIC and Professor."""

import json
from functools import partial


def decision(component, language, entity, reason, **details):
    payload = {"language": language, "entity": entity, "reason": reason, **details}
    print(f"[SIRIUS DIAGNOSTICS] {component} {json.dumps(payload, ensure_ascii=False)}")


professor_decision = partial(decision, "PROFESSOR")


def technic_conclusion(language, entity, conclusion):
    decision(
        "TECHNIC", language, entity, "conclusion",
        relation=conclusion["relation"], target=conclusion["target"],
        rule=conclusion.get("rule") or "transitive_membership",
        premises=conclusion["premises"],
    )
