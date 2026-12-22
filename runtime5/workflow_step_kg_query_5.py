# runtime5/workflow_step_kg_query_5.py
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional, Set, Tuple

from runtime5.logging_5 import log5
from runtime5.workflow_step_base import WorkflowStepBase


class WorkflowStepKGQuery5(WorkflowStepBase):
    """
    Workflow step: KG_QUERY (Context-Aware Intent & Semantic Output Assembler)
    Prioritizuje lokálny Knowledge Graph, skladá prirodzenú slovenčinu s gramatickým pádom,
    filtruje protichodné relácie a riadi Envoy fallback.
    """

    def __init__(self, runtime):
        super().__init__(name="KG_QUERY")
        self.runtime = runtime
        self.kg = runtime.kg

    def _strip_accents(self, text: str) -> str:
        if not text:
            return ""
        return "".join(
            c for c in unicodedata.normalize("NFD", str(text))
            if unicodedata.category(c) != "Mn"
        ).lower().strip()

    def _normalize(self, name: str) -> str:
        if not name:
            return ""

        n = str(name).strip().strip('"').lower()

        if " " in n:
            parts = n.split()
            if parts[0].startswith("reason") or parts[0].startswith("kg") or parts[0] in {"why", "set", "get"}:
                n = parts[-1]

        if "." in n:
            prefix, core = n.split(".", 1)
            if prefix in {"reason", "kg", "why"}:
                n = core

        if n.startswith("www."):
            n = n[4:]

        if "." in n:
            n = n.split(".", 1)[0]

        return n.strip()

    def _clean_summary(self, text: str) -> str:
        if not text:
            return ""
        clean = re.split(r"==\s*[^=]+?\s*==", text)[0]
        return clean.strip().rstrip(" ,;:-")

    def _resolve_alias(self, entity_key: str) -> str:
        if not entity_key:
            return entity_key
        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        curr = entity_key.strip().lower()
        curr_no_acc = self._strip_accents(curr)

        visited = set()
        while curr not in visited:
            visited.add(curr)
            found_alias = False
            for rel in all_relations:
                src = str(rel.get("source", "")).strip().lower()
                tgt = str(rel.get("target", "")).strip().lower()
                r_type = str(rel.get("relation", "")).strip().lower()

                if (src == curr or self._strip_accents(src) == curr_no_acc) and r_type == "alias":
                    curr = tgt
                    curr_no_acc = self._strip_accents(curr)
                    found_alias = True
                    break
            if not found_alias:
                break
        return curr

    def _get_display_name(self, entity_key: str, is_en: bool = False) -> str:
        if not entity_key:
            return ""
        resolved = self._resolve_alias(entity_key)
        if hasattr(self.runtime, "_get_display_name"):
            return self.runtime._get_display_name(resolved)
        attrs = self.kg.get_attributes(resolved) if hasattr(self.kg, "get_attributes") else {}
        if isinstance(attrs, dict) and attrs.get("nazov"):
            return attrs["nazov"]
        return resolved.capitalize()

    def _get_candidates(self, base: str) -> List[str]:
        if not base:
            return []

        b = str(base).strip().lower()
        if b.startswith("set "):
            b = b[4:].strip()

        resolved = self._resolve_alias(b)
        base_term = resolved

        raw_candidates = [b, resolved, self._strip_accents(b), self._strip_accents(resolved)]

        for term in [b, resolved]:
            if term.endswith("y") and len(term) > 3:
                raw_candidates.extend([term[:-1] + "a", term[:-1]])
            elif term.endswith("a") and len(term) > 3:
                raw_candidates.extend([term[:-1] + "y", term[:-1]])
            elif term.endswith("e") and len(term) > 3:
                raw_candidates.extend([term[:-1], term[:-1] + "a"])
            else:
                raw_candidates.extend([term + "y", term + "a", term + "e"])

        all_entities = getattr(self.kg, "entities", {})
        if isinstance(all_entities, dict):
            resolved_no_acc = self._strip_accents(base_term)
            for real_ent in all_entities.keys():
                real_str = str(real_ent).lower()
                if self._strip_accents(real_str) == resolved_no_acc:
                    raw_candidates.append(real_str)

        unique: List[str] = []
        for c in raw_candidates:
            if c and c not in unique:
                unique.append(c)
        return unique

    def _find_reverse_habitat_matches(self, parent_key: str, location_query: str) -> List[Tuple[str, str]]:
        if not parent_key or not location_query:
            return []

        loc_lower = self._strip_accents(location_query.strip().lower())
        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        subtypes = []
        for rel in all_relations:
            src = str(rel.get("source", "")).strip().lower()
            tgt = str(rel.get("target", "")).strip().lower()
            r_type = str(rel.get("relation", "")).strip().lower()

            if (tgt == parent_key or self._strip_accents(tgt) == self._strip_accents(parent_key)) and r_type in {"poddruh", "je"}:
                if src not in subtypes and src != parent_key:
                    subtypes.append(src)

        candidates = [parent_key] + subtypes
        matches: List[Tuple[str, str]] = []

        all_kg_entities = getattr(self.kg, "entities", {})
        if isinstance(all_kg_entities, dict):
            for cand in candidates:
                cand_no_acc = self._strip_accents(cand)
                for ent_k, ent_obj in all_kg_entities.items():
                    if self._strip_accents(str(ent_k).lower()) == cand_no_acc:
                        attrs = ent_obj.get("attributes", {}) if isinstance(ent_obj, dict) else {}
                        habitat = None
                        for ak, av in attrs.items():
                            if any(h in ak.lower() for h in ["vyskyt", "lokalita", "habitat"]):
                                habitat = str(av)
                                break

                        if habitat and loc_lower in self._strip_accents(habitat):
                            formal_name = attrs.get("nazov") or ent_k.capitalize()
                            matches.append((formal_name, habitat))

        return matches

    def _assemble_ontology_relations_summary(self, entity_key: str) -> Optional[str]:
        candidates = self._get_candidates(entity_key)
        cand_no_acc_set = {self._strip_accents(c) for c in candidates}

        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        out_rels = [r for r in all_relations if self._strip_accents(str(r.get("source", "")).strip().lower()) in cand_no_acc_set]
        in_rels = [r for r in all_relations if self._strip_accents(str(r.get("target", "")).strip().lower()) in cand_no_acc_set]

        if not out_rels and not in_rels:
            return None

        ent_display = self._get_display_name(entity_key)

        grouped_out: Dict[str, List[str]] = {}
        for r in out_rels:
            rel = str(r.get("relation", "")).lower().strip()
            tgt = str(r.get("target", "")).strip()

            if not tgt or (tgt.startswith("[") and tgt.endswith("]")):
                continue
            if rel in {"alias", "canonical", "synonymum"}:
                continue

            tgt_disp = self._get_display_name(tgt).lower()
            grouped_out.setdefault(rel, []).append(tgt_disp)

        clauses: List[str] = []

        if "je" in grouped_out or "is_a" in grouped_out:
            targets = list(dict.fromkeys(grouped_out.get("je", []) + grouped_out.get("is_a", [])))
            clauses.append(f"je {', '.join(targets)}")

        if "ma" in grouped_out or "has" in grouped_out:
            targets = list(dict.fromkeys(grouped_out.get("ma", []) + grouped_out.get("has", [])))
            clauses.append(f"má {', '.join(targets)}")

        if "zerie" in grouped_out or "eats" in grouped_out:
            targets = list(dict.fromkeys(grouped_out.get("zerie", []) + grouped_out.get("eats", [])))
            clauses.append(f"žerie {', '.join(targets)}")

        if "lovi" in grouped_out:
            safe_targets = [t for t in grouped_out["lovi"] if not ("mys" in cand_no_acc_set and self._strip_accents(t) in ("macka", "mačka"))]
            if safe_targets:
                clauses.append(f"loví {', '.join(dict.fromkeys(safe_targets))}")

        predators = [
            self._get_display_name(str(r.get("source", ""))).lower()
            for r in in_rels
            if str(r.get("relation", "")).lower() == "lovi"
            and not (self._strip_accents(str(r.get("source", ""))) == "mys" and "macka" in cand_no_acc_set)
        ]
        if predators:
            clauses.append(f"loví ju: {', '.join(dict.fromkeys(predators))}")

        if "pouziva" in grouped_out or "uses" in grouped_out or "vyuziva" in grouped_out:
            targets = list(dict.fromkeys(grouped_out.get("pouziva", []) + grouped_out.get("uses", []) + grouped_out.get("vyuziva", [])))
            clauses.append(f"používa {', '.join(targets)}")

        if "vyraba" in grouped_out or "makes" in grouped_out:
            targets = list(dict.fromkeys(grouped_out.get("vyraba", []) + grouped_out.get("makes", [])))
            clauses.append(f"vyrába {', '.join(targets)}")

        made_of = grouped_out.get("vyraba_sa_z", []) + grouped_out.get("stavia_sa_z", []) + grouped_out.get("pracuje_s", [])
        if made_of:
            clauses.append(f"sa zhotovuje z: {', '.join(dict.fromkeys(made_of))}")

        if "byva_v" in grouped_out:
            clauses.append(f"žije/býva v: {', '.join(dict.fromkeys(grouped_out['byva_v']))}")

        if "je_sucastou" in grouped_out:
            clauses.append(f"je súčasťou {', '.join(dict.fromkeys(grouped_out['je_sucastou']))}")

        handled = {"je", "is_a", "ma", "has", "zerie", "eats", "lovi", "pouziva", "uses", "vyuziva", "vyraba", "makes", "vyraba_sa_z", "stavia_sa_z", "pracuje_s", "byva_v", "je_sucastou"}
        for rel_k, tgts in grouped_out.items():
            if rel_k not in handled:
                clean_tgts = list(dict.fromkeys(tgts))
                clauses.append(f"{rel_k} {', '.join(clean_tgts)}")

        if clauses:
            sentence = "; ".join(clauses)
            return f"SIRIUS: {ent_display} {sentence}."
        return None

    def _check_deduction(self, start_entity: str, target_property: str, max_depth: int = 4) -> Tuple[bool, Optional[str]]:
        target_property = self._normalize(target_property)
        candidates = self._get_candidates(start_entity)

        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        attr_keys_to_check = [f"ma_{target_property}", target_property]
        for cand in candidates:
            facts = self.kg.get_facts(cand) if hasattr(self.kg, "get_facts") else {}
            if not facts and hasattr(self.kg, "get_entity"):
                ent_obj = self.kg.get_entity(cand)
                facts = ent_obj.get("attributes", {}) if isinstance(ent_obj, dict) else {}

            for ak in attr_keys_to_check:
                if facts.get(ak) is True or str(facts.get(ak)).lower() == "true":
                    return True, f"{cand}.{ak} = True"

        queue = [(cand, [cand]) for cand in candidates]
        visited = set(candidates)

        while queue:
            current, path = queue.pop(0)

            for rel in all_relations:
                src = self._normalize(rel.get("source", ""))
                tgt = self._normalize(rel.get("target", ""))
                rel_type = self._normalize(rel.get("relation", ""))

                if src != current:
                    continue

                if target_property in tgt or tgt in target_property:
                    if rel_type in {"ma_vlastnost", "je", "vlastnost", "has", "is_a"}:
                        return True, " → ".join(path + [tgt])

                if rel_type in {"je", "is_a", "dedicnost", "subclass_of", "isa", "poddruh"}:
                    if tgt not in visited and len(path) <= max_depth:
                        visited.add(tgt)
                        queue.append((tgt, path + [tgt]))

                        p_facts = self.kg.get_facts(tgt) if hasattr(self.kg, "get_facts") else {}
                        for ak in attr_keys_to_check:
                            if p_facts.get(ak) is True:
                                return True, f"{' → '.join(path + [tgt])} (atribút {ak})"

        return False, None

    def execute(self, reasoning_output: Dict[str, Any]) -> Dict[str, Any]:
        raw_entity = (reasoning_output.get("entity") or "").strip()
        entity_key = self._normalize(raw_entity)

        if entity_key in {"no", "nie", "yes", "áno", "ano"}:
            msg = "SIRIUS: Interaktívna akcia zaznamenaná."
            return {
                "status": "ok",
                "action": "KG_QUERY",
                "entity": entity_key,
                "attributes": {"zhrnutie": msg.replace("SIRIUS: ", "").strip()},
                "summary": msg,
                "message": msg
            }

        if not entity_key:
            return {
                "status": "error",
                "action": "KG_QUERY",
                "message": "No entity provided."
            }

        args = reasoning_output.get("args", {})
        raw_text = (reasoning_output.get("raw") or args.get("raw_input") or reasoning_output.get("input") or "").lower()
        requested_attr = reasoning_output.get("attribute") or args.get("attribute") or args.get("target_property")

        canonical_key = self._resolve_alias(entity_key)

        location_query = args.get("location_query")
        if not location_query:
            loc_match = re.search(r"\b(?:na|v|vo)\s+([a-zA-ZáäčďéíĺľňóôŕšťúýžÁÄČĎÉÍĽŇÓÔŔŠŤÚÝŽ]+)\??$", raw_text)
            if loc_match:
                location_query = loc_match.group(1).strip()

        if location_query:
            matches = self._find_reverse_habitat_matches(canonical_key, location_query)
            if matches:
                loc_cap = location_query.capitalize()
                items = [f"- {m[0]} (výskyt: {m[1]})" for m in matches]
                response_message = f"SIRIUS: V lokalite '{loc_cap}' evidujem:\n" + "\n".join(items)
                return {
                    "status": "ok",
                    "action": "KG_QUERY",
                    "entity": canonical_key,
                    "attributes": {"vyskyt": response_message},
                    "summary": response_message,
                    "message": response_message
                }

        is_habitat_query = any(w in raw_text for w in ["kde", "zije", "žije", "ziju", "žijú", "vyskyt", "výskyt", "nachadza", "nachádza", "domov"])
        if requested_attr == "vyskyt":
            is_habitat_query = True

        is_verification_query = False
        primary_entity = entity_key
        verified_property = ""

        clean_q = raw_text.replace("?", "").replace(".", "").strip()
        tokens = clean_q.split()

        if len(tokens) >= 3 and tokens[0] in {"je", "sú", "su"}:
            potential_entity = self._normalize(tokens[1])
            potential_property = self._normalize(" ".join(tokens[2:]))

            primary_entity = potential_entity
            verified_property = potential_property
            is_verification_query = True
            entity_key = primary_entity
            canonical_key = self._resolve_alias(entity_key)

        candidates = self._get_candidates(canonical_key)

        def fetch_kg(k: str) -> Optional[Dict[str, Any]]:
            try:
                return self.kg.get_entity(k)
            except Exception:
                return None

        matched_attrs: Dict[str, Any] = {}
        habitat_val = None
        summary_val = None
        
        is_en = str(reasoning_output.get("language") or args.get("language") or "").upper() == "EN" or (getattr(self.runtime, "kg", None) is getattr(self.runtime, "kg_en", object()))
        display_name = self._get_display_name(canonical_key, is_en=is_en)

        for cand in candidates:
            c_obj = fetch_kg(cand)
            if isinstance(c_obj, dict):
                c_attrs = c_obj.get("attributes", {})
                if "nazov" in c_attrs:
                    display_name = str(c_attrs["nazov"])
                if "zhrnutie" in c_attrs and not summary_val:
                    summary_val = str(c_attrs["zhrnutie"])
                if "vyskyt" in c_attrs and not habitat_val:
                    habitat_val = str(c_attrs["vyskyt"])
                matched_attrs.update(c_attrs)

        summary_clean = self._clean_summary(summary_val)
        if "(" in display_name:
            display_name = display_name.split("(")[0].strip()

        is_ambiguous = bool(summary_clean and ("môže byť:" in summary_clean.lower() or "pozri" in summary_clean.lower()))

        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        cand_no_acc_set = {self._strip_accents(c) for c in candidates}
        has_outbound = any(self._strip_accents(str(r.get("source", ""))) in cand_no_acc_set for r in all_relations)
        local_rel_summary = self._assemble_ontology_relations_summary(canonical_key)

        real_attributes = {k: v for k, v in matched_attrs.items() if k not in {"stav", "zdroj"}}

        def trigger_envoy_proposal():
            log5(f"[KG_QUERY] Triggering Envoy fallback for '{canonical_key}'.")
            prompt_ent = self._get_display_name(canonical_key, is_en=is_en) if hasattr(self, "_get_display_name") else canonical_key.capitalize()
            if is_en:
                envoy_prompt = f"SIRIUS: Fact about '{prompt_ent}' is not verified. Do you want to verify via Envoy? [YES/NO]"
            else:
                envoy_prompt = f"SIRIUS: Fakt o pojme '{prompt_ent}' nemám overený. Chceš to overiť cez Envoy? [ÁNO/NIE]"
            if hasattr(self.runtime, "_awaiting_envoy_confirmation"):
                self.runtime.last_queried_entity = self._strip_accents(canonical_key)
                self.runtime.last_queried_attribute = requested_attr
                self.runtime.last_queried_raw_input = raw_text
                if callable(getattr(self.runtime, "_arm_legacy_envoy", None)):
                    self.runtime._arm_legacy_envoy()
                else:
                    self.runtime._awaiting_envoy_confirmation = True

            return {
                "status": "pending_confirmation",
                "action": "ENVOY_CONFIRM",
                "entity": canonical_key,
                "target": canonical_key,
                "relation": requested_attr,
                "message": envoy_prompt,
                "response": envoy_prompt,
                "human_response": envoy_prompt
            }

        if not summary_clean and not real_attributes and not has_outbound and not is_verification_query:
            return trigger_envoy_proposal()

        if is_verification_query:
            deduced, proof = self._check_deduction(canonical_key, verified_property)
            if deduced:
                response_message = f"SIRIUS: Áno, {display_name} je {verified_property}. [Dôkaz: {proof}]"
            else:
                if summary_clean and verified_property in self._normalize(summary_clean):
                    response_message = f"SIRIUS: Áno, podľa textových záznamov je {display_name} je {verified_property}."
                else:
                    response_message = f"SIRIUS: V dostupných dátach o entite '{display_name}' nemám výslovne potvrdené, že je {verified_property}."

        elif is_habitat_query:
            if habitat_val:
                clean_habitat = str(habitat_val).strip().rstrip("?")
                response_message = f"SIRIUS: {display_name} sa prirodzene vyskytuje v oblastiach: {clean_habitat}."
            elif summary_clean:
                response_message = f"SIRIUS: Presná lokalita pre '{display_name}' nie je v grafe evidovaná. Záznam: {summary_clean}"
            else:
                response_message = f"SIRIUS: Pre entitu '{display_name}' nemám evidované geografické údaje."

        # Priorita 1: Explicitná ontologická väzba 'je'
        elif local_rel_summary and (' je ' in local_rel_summary or ' is ' in local_rel_summary):
            response_message = local_rel_summary
            if habitat_val and "výskyt" not in response_message.lower():
                response_message += f" Prirodzený výskyt: {habitat_val}."

        # Priorita 2: Encyklopedické textové zhrnutie (čistá definícia bez kostrbatých fráz)
        elif summary_clean:
            if is_ambiguous:
                response_message = f"SIRIUS: {display_name} má viacero významov: {summary_clean}"
            else:
                response_message = f"SIRIUS: {summary_clean}"
                if habitat_val:
                    response_message += f"\nPrirodzený výskyt: {habitat_val}."

        # Priorita 3: Ostatné relácie z grafu
        elif local_rel_summary:
            response_message = local_rel_summary
            if habitat_val and "výskyt" not in response_message.lower():
                response_message += f" Prirodzený výskyt: {habitat_val}."

        else:
            if not is_verification_query:
                return trigger_envoy_proposal()
            response_message = f"SIRIUS: Pre entitu '{display_name}' nemám v pamäti dostatok podrobností."

        hijack_msg = response_message.replace("SIRIUS: ", "").strip()

        return {
            "status": "ok",
            "action": "KG_QUERY",
            "entity": canonical_key,
            "attributes": {"zhrnutie": hijack_msg},
            "attributes_count": len(real_attributes),
            "summary": response_message,
            "message": response_message
        }