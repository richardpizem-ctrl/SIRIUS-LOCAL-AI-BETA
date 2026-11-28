# SIRIUS LOCAL AI — Workflow Step: KG_EXPLAIN_DEEP (FIXED, STABLE)
from runtime5.logging_5 import log5
import time
import os
import json

RESET = "\033[0m"
RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
MAGENTA = "\033[95m"
BLUE = "\033[94m"


class WorkflowStepKGExplainDeep5:
    """
    KG_EXPLAIN_DEEP — multi-hop vysvetlenie entít + proof trace + evidence +
    applied rules + reasoning metrics + JSON export + HTML vizualizácia.
    """

    def __init__(self, runtime):
        self.runtime = runtime
        self.kg = runtime.kg
        self.query = runtime.kg_query
        self.reasoner = runtime.reasoner

    # ------------------------------------------------------------
    # NORMALIZER (rovnaký ako KG_RELATE / KG_PATH)
    # ------------------------------------------------------------
    def _normalize(self, name: str) -> str:
        if not name:
            return ""

        n = str(name).strip().strip('"').lower()

        # odstránenie prefixov typu "reason.why moon" → "moon"
        if " " in n:
            parts = n.split()
            if parts[0].startswith("reason") or parts[0].startswith("kg") or parts[0] == "why":
                n = parts[-1]

        # odstránenie prefixov typu "reason.why.moon" → "moon"
        if "." in n:
            prefix, core = n.split(".", 1)
            if prefix in {"reason", "kg", "why"}:
                n = core

        if n.startswith("www."):
            n = n[4:]

        if "." in n:
            n = n.split(".", 1)[0]

        return n

    # ------------------------------------------------------------
    # EXECUTE
    # ------------------------------------------------------------
    def execute(self, reasoning_output: dict):

        start_time = time.time()

        raw_entity = reasoning_output.get("entity")
        entity = self._normalize(raw_entity)

        if not entity:
            return {"status": "error", "notes": "KG_EXPLAIN_DEEP missing entity."}

        log5(f"[KG_EXPLAIN_DEEP] Deep explaining entity: {entity}")

        # --- BASE DATA FROM KG ---
        attrs = self.kg.get_attributes(entity)
        outbound = self.kg.get_relations_outbound(entity)
        inbound = self.kg.get_relations_inbound(entity)
        neighbors_traversal = self.query.traverse_multi_hop(entity, max_depth=3)

        # --- CATEGORY / INHERITANCE CHAINS ---
        chain = self._build_category_chain(entity)
        inheritance = self._build_inheritance_chain(entity)

        summary = self._build_summary(entity, chain, inheritance)
        confidence = self._compute_confidence(chain, inheritance)

        # --- PROOF STEPS ---
        proof_steps = []
        for i, (src, rel, tgt) in enumerate(chain, start=1):
            proof_steps.append({
                "step": i,
                "fact": f"{src} {rel} {tgt}",
                "src": src,
                "relation": rel,
                "tgt": tgt
            })

        # --- CONCLUSION ---
        if chain:
            last_src, last_rel, last_tgt = chain[-1]
            conclusion = f"{entity} je {last_tgt}"
            question = f"Prečo je {entity} {last_tgt}?"
        else:
            conclusion = None
            question = f"Prečo je {entity} kategorizovaná tak, ako je?"

        # --- JSON PROOF TREE ---
        nodes = []
        edges = []

        nodes.append({
            "id": f"entity:{entity}",
            "type": "entity",
            "label": entity,
            "proof_type": "root"
        })

        if chain:
            inferred_tgt = chain[-1][2]
            nodes.append({
                "id": "rel:0",
                "type": "relation",
                "label": f"{entity} → je_v → {inferred_tgt}",
                "proof_type": "deduced"
            })
            edges.append({
                "from": "rel:0",
                "to": f"entity:{inferred_tgt}",
                "relation": "je_v"
            })

        # --- ASCII PROOF TREE ---
        ascii_proof_tree = f"{MAGENTA}Proof Tree for: {CYAN}{entity}{RESET}\n\n"
        if chain:
            inferred_tgt = chain[-1][2]
            ascii_proof_tree += (
                f"{CYAN}{entity}{RESET} "
                f"──[{YELLOW}je_v{RESET}]──▶ "
                f"{CYAN}{inferred_tgt}{RESET}\n"
            )
        else:
            ascii_proof_tree += f"{YELLOW} └── <no deduction>{RESET}\n"

        # --- ASCII CATEGORY TREE ---
        ascii_category_tree = f"{MAGENTA}Category Chain for: {CYAN}{entity}{RESET}\n\n"
        if chain:
            ascii_category_tree += f"{CYAN}{chain[0][0]}{RESET}"
            for (_, _, tgt) in chain:
                ascii_category_tree += f"\n    └── {CYAN}{tgt}{RESET}"
        else:
            ascii_category_tree += f"{YELLOW} └── <no category chain>{RESET}"

        # --- ASCII INHERITANCE TREE ---
        ascii_inheritance_tree = f"{MAGENTA}Inheritance Chain for: {CYAN}{entity}{RESET}\n\n"
        if inheritance:
            ascii_inheritance_tree += f"{CYAN}{inheritance[0][0]}{RESET}"
            for (_, _, tgt) in inheritance:
                ascii_inheritance_tree += f"\n    └── {CYAN}{tgt}{RESET}"
        else:
            ascii_inheritance_tree += f"{YELLOW} └── <no inheritance>{RESET}"

        # --- EXPLICIT FACTS ---
        explicit_info = []
        for (src, rel, tgt) in chain:
            explicit_info.append({
                "type": "explicit_relation",
                "fact": f"{src} -> {rel} -> {tgt}",
                "src": src,
                "relation": rel,
                "tgt": tgt,
                "confidence": 1.0
            })

        # --- EVIDENCE ---
        evidence = []
        if chain:
            inferred_tgt = chain[-1][2]
            evidence.append({
                "type": "transitive_reasoning",
                "fact": f"{entity} -> je_v -> {inferred_tgt}",
                "src": entity,
                "relation": "je_v",
                "tgt": inferred_tgt,
                "confidence": 0.95
            })

        # --- APPLIED RULES ---
        applied_rules = []
        for ev in evidence:
            applied_rules.append({
                "rule": "TransitiveCategoryRule",
                "fact": ev["fact"],
                "confidence": ev["confidence"]
            })

        # --- FINAL CONFIDENCE ---
        base_conf = confidence
        avg_evidence = sum(e["confidence"] for e in evidence) / len(evidence) if evidence else 0.0
        final_confidence = round((base_conf + avg_evidence) / 2, 3)

        # --- EVIDENCE TREE ---
        evidence_tree = {
            "root": f"entity:{entity}",
            "children": [
                {
                    "type": ev["type"],
                    "fact": ev["fact"],
                    "confidence": ev["confidence"]
                }
                for ev in evidence
            ]
        }

        # --- REASONING METRICS ---
        reasoning_metrics = {
            "depth": len(chain),
            "node_count": len(chain) + 1,
            "visited_nodes": [src for (src, _, _) in chain] + ([chain[-1][2]] if chain else []),
            "visited_relations": [rel for (_, rel, _) in chain],
            "inference_cost": len(chain),
            "execution_time_ms": round((time.time() - start_time) * 1000, 3)
        }

        # --- HTML PROOF TREE ---
        html_proof_tree = f"<h3>Proof Tree for: {entity}</h3>"
        if chain:
            inferred_tgt = chain[-1][2]
            html_proof_tree += f"<ul><li>{entity} &mdash;[je_v]&rarr; {inferred_tgt}</li></ul>"
        else:
            html_proof_tree += "<p>&lt;no deduction&gt;</p>"

        # --- ASCII CONTEXT ---
        ascii_context = ""
        if outbound or inbound:
            ascii_context += f"\n{MAGENTA}Context around: {CYAN}{entity}{RESET}\n\n"
            ascii_context += f"{YELLOW}Outbound relations:{RESET}\n"
            if outbound:
                for r in outbound:
                    ascii_context += (
                        f"  {CYAN}{r['source']}{RESET} "
                        f"-[{MAGENTA}{r['relation']}{RESET}]-> "
                        f"{CYAN}{r['target']}{RESET}\n"
                    )
            else:
                ascii_context += "  (none)\n"

            ascii_context += f"\n{YELLOW}Inbound relations:{RESET}\n"
            if inbound:
                for r in inbound:
                    ascii_context += (
                        f"  {CYAN}{r['source']}{RESET} "
                        f"-[{MAGENTA}{r['relation']}{RESET}]-> "
                        f"{CYAN}{r['target']}{RESET}\n"
                    )
            else:
                ascii_context += "  (none)\n"

        # --- FINAL RESULT ---
        result = {
            "status": "ok",
            "action": "KG_EXPLAIN_DEEP",
            "entity": entity,
            "attributes": attrs,
            "outbound": outbound,
            "inbound": inbound,
            "neighbors_traversal": neighbors_traversal,

            "category_chain": chain,
            "inheritance_chain": inheritance,
            "summary": summary,
            "confidence": confidence,

            "explicit_info": explicit_info,
            "evidence": evidence,
            "final_confidence": final_confidence,
            "evidence_tree": evidence_tree,
            "applied_rules": applied_rules,
            "reasoning_metrics": reasoning_metrics,

            "question": question,
            "proof_steps": proof_steps,
            "rule": "TransitiveCategoryRule",
            "conclusion": conclusion,

            "proof_tree": {
                "root": f"entity:{entity}",
                "nodes": nodes,
                "edges": edges
            },

            "ascii_proof_tree": ascii_proof_tree,
            "ascii_category_tree": ascii_category_tree,
            "ascii_inheritance_tree": ascii_inheritance_tree,
            "ascii_context": ascii_context,

            "html_proof_tree": html_proof_tree
        }

        # --- JSON EXPORT ---
        try:
            base_dir = os.path.dirname(os.path.dirname(__file__))
            export_dir = os.path.join(base_dir, "exports")
            os.makedirs(export_dir, exist_ok=True)

            safe_name = entity.replace(" ", "_")
            export_path = os.path.join(export_dir, f"kg_explain_deep_{safe_name}.json")

            with open(export_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            log5(f"[KG_EXPLAIN_DEEP] Exported reasoning JSON to: {export_path}")
        except Exception as e:
            log5(f"[KG_EXPLAIN_DEEP] JSON export failed: {e}")

        log5(f"[KG_EXPLAIN_DEEP] Completed: {result}")
        return result

    # ---------------------------------------------------------
    # CATEGORY CHAIN
    # ---------------------------------------------------------
    def _build_category_chain(self, entity):
        chain = []
        current = entity
        visited = set()

        while True:
            if current in visited:
                break
            visited.add(current)

            rels = self.runtime.kg.get_relations(current)

            next_nodes = [
                r["target"]
                for r in rels
                if r["relation"] in ("je_v", "is_a") and r["target"] != current
            ]

            if not next_nodes:
                break

            nxt = next_nodes[0]

            if nxt in visited:
                break

            chain.append((current, "je_v", nxt))
            current = nxt

        return chain

    # ---------------------------------------------------------
    # INHERITANCE CHAIN
    # ---------------------------------------------------------
    def _build_inheritance_chain(self, entity):
        chain = []
        current = entity
        visited = set()

        while True:
            if current in visited:
                break
            visited.add(current)

            rels = self.runtime.kg.get_relations(current)

            next_nodes = [
                r["target"]
                for r in rels
                if r["relation"] == "dedicnost" and r["target"] != current
            ]

            if not next_nodes:
                break

            nxt = next_nodes[0]

            if nxt in visited:
                break

            chain.append((current, "dedicnost", nxt))
            current = nxt

        return chain

    # ---------------------------------------------------------
    # SUMMARY
    # ---------------------------------------------------------
    def _build_summary(self, entity, chain, inheritance):
        parts = [f"Deep vysvetlenie entity {entity}:"]

        if chain:
            text = " → ".join([a for (a, _, _) in chain] + [chain[-1][2]])
            parts.append(f"Kategória dedukcie: {text}.")
        else:
            parts.append("Entita nemá kategóriu dedukcie.")

        if inheritance:
            text = " → ".join([a for (a, _, _) in inheritance] + [inheritance[-1][2]])
            parts.append(f"Dedičnosť vlastností: {text}.")
        else:
            parts.append("Entita nemá dedičnosť vlastností.")

        return " ".join(parts)

    # ---------------------------------------------------------
    # CONFIDENCE
    # ---------------------------------------------------------
    def _compute_confidence(self, chain, inheritance):
        score = 0.3 + 0.2 * len(chain) + 0.2 * len(inheritance)
        return min(1.0, round(score, 3))
