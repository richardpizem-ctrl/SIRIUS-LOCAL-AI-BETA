from runtime5.logging_5 import log5


class ExplainabilityComposer5:
    """
    Converts internal evidence chains into readable English explanations.
    Unified output format compatible with:
    - KG_EXPLAIN
    - KG_EXPLAIN_DEEP
    - REASON_WHY
    """

    def compose(self, entity: str, inferred_chain: list) -> dict:
        if not inferred_chain:
            return {
                "text": f"No evidence found explaining why '{entity}' satisfies the hypothesis.",
                "evidence": [],
                "confidence": 0.0,
                "rule": None
            }

        best = max(inferred_chain, key=lambda x: x.get("confidence", 0))
        explanation = best.get("explanation", "")
        confidence = best.get("confidence", 1.0)
        rule = best.get("rule", "UnknownRule")

        parts = explanation.split("→")
        if len(parts) != 2:
            return {
                "text": explanation,
                "evidence": [explanation],
                "confidence": round(confidence, 3),
                "rule": rule
            }

        chain = parts[0].strip()
        conclusion = parts[1].strip()

        steps = [s.strip() for s in chain.split(",") if s.strip()]

        text = ""
        for s in steps:
            text += s[0].upper() + s[1:] + ". "
        text += f"Therefore, {conclusion}."

        return {
            "text": text,
            "evidence": steps,
            "confidence": round(confidence, 3),
            "rule": rule
        }


class WhyReasoningRule5:
    """
    WHY reasoning:
    - explains WHY a given fact or hypothesis holds
    - returns unified explanation format
    """

    def __init__(self):
        self.composer = ExplainabilityComposer5()

    def explain_why(self, kg, entity, hypothesis):
        """
        hypothesis can be:
        - relation: "moon orbits galactic_center"
        - attribute: "earth.color = blue"
        """

        # --------------------------------------------------------
        # 1. Missing hypothesis → auto-detect from KG
        # --------------------------------------------------------
        if hypothesis is None or hypothesis.strip() == "":
            log5("[WHY] Hypothesis not provided → auto-detecting")

            rels = kg.get_relations(entity)
            if rels:
                best_target = self._find_best_orbit_target(kg, entity)
                if best_target is not None:
                    auto = f"{entity} orbits {best_target}"
                    log5(f"[WHY] Auto hypothesis (multi-hop orbits): {auto}")
                    hypothesis = auto
                else:
                    preferred = None
                    for r in rels:
                        if r.get("relation") == "orbits":
                            preferred = r
                            break
                    if preferred is None:
                        preferred = rels[0]

                    auto = f"{entity} {preferred['relation']} {preferred['target']}"
                    log5(f"[WHY] Auto hypothesis (relation): {auto}")
                    hypothesis = auto
            else:
                attrs = kg.get_facts(entity)
                if attrs:
                    key = list(attrs.keys())[0]
                    val = attrs[key]
                    auto = f"{entity}.{key} = {val}"
                    log5(f"[WHY] Auto hypothesis (attribute): {auto}")
                    hypothesis = auto
                else:
                    return {
                        "text": f"No information about '{entity}' is available to explain.",
                        "evidence": [],
                        "confidence": 0.0,
                        "rule": None
                    }

        # --------------------------------------------------------
        # 2. Attribute format: "earth.color = blue"
        # --------------------------------------------------------
        if "=" in hypothesis:
            try:
                left, right = hypothesis.split("=", 1)
                left = left.strip()
                right = right.strip()

                if "." in left:
                    ent, attr = left.split(".", 1)
                    ent = ent.strip()
                    attr = attr.strip()

                    facts = kg.get_facts(ent)
                    if attr in facts and str(facts[attr]) == right:
                        chain = [{
                            "subject": ent,
                            "relation": "attribute",
                            "object": right,
                            "confidence": 1.0,
                            "rule": "DirectAttribute",
                            "explanation": f"{ent}.{attr} = {right} → {ent}.{attr} = {right}"
                        }]
                        return self.composer.compose(entity, chain)

                    return {
                        "text": f"No evidence found for attribute '{ent}.{attr} = {right}'.",
                        "evidence": [],
                        "confidence": 0.0,
                        "rule": None
                    }
            except Exception:
                return {
                    "text": f"Invalid attribute hypothesis format: '{hypothesis}'.",
                    "evidence": [],
                    "confidence": 0.0,
                    "rule": None
                }

        # --------------------------------------------------------
        # 3. Relation format: "earth orbits sun"
        # --------------------------------------------------------
        parts = hypothesis.split()
        if len(parts) == 3:
            src, rel, tgt = parts

            # First try multi-hop / inferred chain
            path = self._find_path(kg, src, tgt, rel)
            if path and len(path) > 1:
                chain = [{
                    "subject": src,
                    "relation": rel,
                    "object": tgt,
                    "confidence": 0.95,
                    "rule": "TranzitivneRelacieRule",
                    "explanation": ", ".join(path) + f" → {src} -[{rel}]-> {tgt}"
                }]
                return self.composer.compose(entity, chain)

            # Direct relation check
            direct_relations = kg.get_relations(src)
            direct = any(
                r.get("relation") == rel and r.get("target") == tgt
                for r in direct_relations
            )

            if direct:
                chain = [{
                    "subject": src,
                    "relation": rel,
                    "object": tgt,
                    "confidence": 1.0,
                    "rule": "DirectFact",
                    "explanation": f"{src} -[{rel}]-> {tgt} → {src} -[{rel}]-> {tgt}"
                }]
                return self.composer.compose(entity, chain)

            return {
                "text": f"No evidence found explaining why '{entity}' satisfies '{hypothesis}'.",
                "evidence": [],
                "confidence": 0.0,
                "rule": None
            }

        # --------------------------------------------------------
        # 4. Invalid format
        # --------------------------------------------------------
        return {
            "text": f"Hypothesis '{hypothesis}' has an invalid format.",
            "evidence": [],
            "confidence": 0.0,
            "rule": None
        }

    def _find_path(self, kg, start, target, relation):
        visited = set()
        stack = [(start, [start])]
        best_evidence = None

        while stack:
            node, path = stack.pop()

            if node == target:
                evidence = [
                    f"{path[i]} -[{relation}]-> {path[i+1]}"
                    for i in range(len(path) - 1)
                ]
                if len(path) > 2:
                    return evidence
                best_evidence = evidence
                continue

            visited.add(node)

            for rel_obj in kg.get_relations(node):
                if rel_obj.get("relation") == relation:
                    nxt = rel_obj.get("target")
                    if nxt not in visited:
                        stack.append((nxt, path + [nxt]))

        return best_evidence

    def _find_best_orbit_target(self, kg, entity):
        visited = set()
        stack = [(entity, 0)]
        best_target = None
        best_depth = 0

        while stack:
            node, depth = stack.pop()
            if node in visited:
                continue
            visited.add(node)

            if depth > best_depth:
                best_depth = depth
                best_target = node

            for rel_obj in kg.get_relations(node):
                if rel_obj.get("relation") == "orbits":
                    nxt = rel_obj.get("target")
                    if nxt not in visited:
                        stack.append((nxt, depth + 1))

        if best_target == entity:
            return None
        return best_target
