# SIRIUS LOCAL AI — KG_RELATIONS Workflow Step 5.x (ENVOY FALLBACK & GRAMMAR MATCH)
import unicodedata
from runtime5.workflow_step_base import WorkflowStepBase
from runtime5.logging_5 import log5


class WorkflowStepKGRelations5(WorkflowStepBase):
    """
    Workflow step: KG_RELATIONS
    Returns all relations for a given entity:
    - outgoing relations (entity -> X)
    - incoming relations (X -> entity)
    - natural language human response with concrete target entities
    - accurate distinction between manufacturing (vyrába sa z) and construction (stavia sa z)
    - automatic interactive ENVOY fallback only when entity is completely missing
    Fully compatible with Unified KG Schema and RuntimeCore 5.x.
    """

    name = "KG_RELATIONS"

    RELATION_VERB_MAP = {
        "vyraba_sa_z": "sa vyrába z",
        "stavia_sa_z": "sa stavia z",
        "vyrobene_z": "je vyrobené z",
        "material": "využíva materiál",
        "vyraba": "vyrába",
        "pouziva": "používa",
        "pracuje_s": "pracuje s",
        "je": "je",
        "is_a": "je",
        "je_sucastou": "je súčasťou",
        "je_na": "sa nachádza na",
        "skuma": "skúma",
        "ma": "má",
        "lovi": "loví",
        "zerie": "žerie",
        "byva_v": "býva v",
        "strazi": "stráži",
        "spravuje": "spravuje",
    }

    def __init__(self, runtime):
        super().__init__(name="KG_RELATIONS")
        self.runtime = runtime
        self.kg = runtime.kg

    def _strip_accents(self, text: str) -> str:
        if not isinstance(text, str):
            return ""
        return "".join(
            c for c in unicodedata.normalize("NFD", text)
            if unicodedata.category(c) != "Mn"
        )

    def _normalize(self, name: str) -> str:
        if not name:
            return ""

        n = str(name).strip().strip('"').lower()

        if " " in n:
            parts = n.split()
            if parts[0].startswith("reason") or parts[0].startswith("kg") or parts[0] == "why":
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

    def _resolve_kg_entity_key(self, target_entity: str) -> str:
        """Nájde kľúč v KG bez ohľadu na prítomnosť diakritiky v databáze."""
        if not target_entity:
            return None

        all_entities = getattr(self.kg, "entities", {})
        if isinstance(all_entities, dict):
            if target_entity in all_entities:
                return target_entity

            target_no_acc = self._strip_accents(target_entity).lower()
            for ent_key in all_entities.keys():
                ent_str = str(ent_key).lower()
                if ent_str == target_entity.lower():
                    return str(ent_key)
                if self._strip_accents(ent_str) == target_no_acc:
                    return str(ent_key)

        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        t_no_acc = self._strip_accents(target_entity).lower()
        for r in all_relations:
            src = str(r.get("source", ""))
            tgt = str(r.get("target", ""))
            if self._strip_accents(src).lower() == t_no_acc:
                return src
            if self._strip_accents(tgt).lower() == t_no_acc:
                return tgt

        return None

    def _format_relation_phrase(self, entity: str, rel_type: str, targets: list) -> str:
        ent_cap = entity.capitalize()
        targets_str = ", ".join(dict.fromkeys(targets))
        t_clean = targets[0].strip().lower() if len(targets) == 1 else ""

        if rel_type in {"je", "is_a"}:
            if t_clean.startswith(("na ", "v ", "vo ", "pri ", "pod ", "do ", "u ")):
                return f"{ent_cap} sa nachádza {targets_str}"
            if t_clean.startswith(("cast ", "časť ")):
                return f"{ent_cap} je súčasťou {targets_str[5:].strip()}"
            return f"{ent_cap} je: {targets_str}"

        if rel_type == "vyraba_sa_z":
            return f"{ent_cap} sa vyrába z: {targets_str}"

        if rel_type == "stavia_sa_z":
            return f"{ent_cap} sa stavia z: {targets_str}"

        if rel_type == "je_sucastou":
            return f"{ent_cap} je súčasťou: {targets_str}"

        if rel_type == "je_na":
            return f"{ent_cap} sa nachádza na: {targets_str}"

        verb = self.RELATION_VERB_MAP.get(rel_type, rel_type)
        return f"{ent_cap} {verb}: {targets_str}"

    def _build_human_response(
        self,
        entity: str,
        outgoing: list,
        incoming: list = None,
        requested_rel: str = None,
        is_reverse: bool = False,
    ) -> str:
        incoming = incoming or []

        if incoming and (is_reverse or not outgoing):
            in_grouped = {}
            for r in incoming:
                rtype = r.get("relation", "patri_k")
                src = r.get("source")
                if src:
                    in_grouped.setdefault(rtype, []).append(src)

            if requested_rel and requested_rel in in_grouped:
                srcs = ", ".join(dict.fromkeys(in_grouped[requested_rel]))
                if requested_rel == "je_sucastou":
                    return f"SIRIUS: Súčasťou '{entity}' je: {srcs}."
                return f"SIRIUS: {entity.capitalize()} -[{requested_rel}]<- {srcs}."

            if in_grouped:
                lines = []
                for rtype, srcs in in_grouped.items():
                    srcs_str = ", ".join(dict.fromkeys(srcs))
                    if rtype == "je_sucastou":
                        lines.append(f"Súčasťou '{entity}' je: {srcs_str}")
                    else:
                        lines.append(f"{entity.capitalize()} -[{rtype}]<- {srcs_str}")
                return "SIRIUS: " + "; ".join(lines) + "."

        if not outgoing:
            entity_obj = self.kg.get_entity(entity) if hasattr(self.kg, "get_entity") else {}
            if isinstance(entity_obj, dict):
                attrs = entity_obj.get("attributes", {})
                if attrs.get("zhrnutie"):
                    return f"SIRIUS: {attrs['zhrnutie']}"
            return f"SIRIUS: Pre pojem '{entity}' neevidujem žiadne priame väzby."

        grouped = {}
        for r in outgoing:
            rel_type = r.get("relation", "patri_k")
            target = r.get("target")
            if target:
                grouped.setdefault(rel_type, []).append(target)

        if requested_rel and requested_rel in grouped:
            phrase = self._format_relation_phrase(entity, requested_rel, grouped[requested_rel])
            return f"SIRIUS: {phrase}."

        if requested_rel == "pouziva":
            entity_obj = self.kg.get_entity(entity) if hasattr(self.kg, "get_entity") else {}
            if isinstance(entity_obj, dict):
                attrs = entity_obj.get("attributes", {})
                if attrs.get("ucel"):
                    return f"SIRIUS: {entity.capitalize()} sa používa na {attrs['ucel']}."
                if attrs.get("zhrnutie"):
                    return f"SIRIUS: {attrs['zhrnutie']}"

        if requested_rel == "vyraba_sa_z":
            for alt in ("vyrobene_z", "material"):
                if alt in grouped:
                    return f"SIRIUS: {entity.capitalize()} sa vyrába z: {', '.join(dict.fromkeys(grouped[alt]))}."

        if requested_rel == "stavia_sa_z":
            for alt in ("material", "vyrobene_z"):
                if alt in grouped:
                    return f"SIRIUS: {entity.capitalize()} sa stavia z: {', '.join(dict.fromkeys(grouped[alt]))}."

        lines = []
        for rel_type, targets in grouped.items():
            lines.append(self._format_relation_phrase(entity, rel_type, targets))

        return "SIRIUS: " + "; ".join(lines) + "."

    def execute(self, reasoning_output):
        raw_entity = (reasoning_output.get("entity") or "").strip()
        requested_rel = (
            reasoning_output.get("relation")
            or reasoning_output.get("attribute")
            or reasoning_output.get("args", {}).get("relation")
        )
        is_reverse = bool(
            reasoning_output.get("reverse")
            or reasoning_output.get("args", {}).get("reverse", False)
        )
        
        # Dynamická detekcia jazyka (SK vs EN)
        is_en = (str(reasoning_output.get("language", getattr(self.runtime, "language", "SK"))).upper() == "EN")

        entity = self._normalize(raw_entity)

        log5(f"[KG_RELATIONS] Resolving relations for: {raw_entity} → {entity} (requested_rel='{requested_rel}', is_en={is_en})")

        if not entity:
            if is_en:
                return {
                    "status": "error",
                    "action": "KG_RELATIONS",
                    "message": "No entity provided.",
                    "response": "SIRIUS: No entity provided."
                }
            return {
                "status": "error",
                "action": "KG_RELATIONS",
                "message": "No entity provided.",
                "response": "SIRIUS: Nebola zadaná žiadna entita."
            }

        matched_entity = self._resolve_kg_entity_key(entity)

        if not matched_entity:
            log5(f"[KG_RELATIONS] Entity '{entity}' missing in KG. Prompting Envoy fallback.")
            
            if is_en:
                envoy_prompt = f"SIRIUS: Fact about entity '{entity.capitalize()}' is not verified. Do you want to verify it via Envoy? [YES/NO]"
            else:
                if requested_rel in {"vyraba_sa_z", "stavia_sa_z"}:
                    envoy_prompt = f"SIRIUS: Fakt, z čoho sa '{entity.capitalize()}' vyrába, nemám overený. Chceš to overiť cez Envoy? [ÁNO/NIE]"
                elif requested_rel == "pouziva":
                    envoy_prompt = f"SIRIUS: Fakt, na čo sa používa '{entity.capitalize()}', nemám overený. Chceš to overiť cez Envoy? [ÁNO/NIE]"
                else:
                    envoy_prompt = f"SIRIUS: Fakt o pojme '{entity.capitalize()}' nemám overený. Chceš to overiť cez Envoy? [ÁNO/NIE]"

            if hasattr(self.runtime, "_awaiting_envoy_confirmation"):
                self.runtime.last_queried_entity = self._strip_accents(entity)
                self.runtime.last_queried_attribute = requested_rel or "vyraba_sa_z"
                if callable(getattr(self.runtime, "_arm_legacy_envoy", None)):
                    self.runtime._arm_legacy_envoy()
                else:
                    self.runtime._awaiting_envoy_confirmation = True

            return {
                "status": "pending_confirmation",
                "action": "ENVOY_CONFIRM",
                "entity": entity,
                "target": entity,
                "relation": requested_rel or "vyraba_sa_z",
                "outgoing_relations": [],
                "incoming_relations": [],
                "message": envoy_prompt,
                "response": envoy_prompt,
                "human_response": envoy_prompt
            }

        outgoing = []
        incoming = []
        entity_norm_match = self._strip_accents(matched_entity).lower()

        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        for rel in all_relations:
            src = str(rel.get("source", "")).strip().lower()
            tgt = str(rel.get("target", "")).strip().lower()
            src_norm = self._strip_accents(src)
            tgt_norm = self._strip_accents(tgt)

            if src_norm == entity_norm_match and tgt_norm != entity_norm_match:
                outgoing.append(rel)

            if tgt_norm == entity_norm_match and src_norm != entity_norm_match:
                incoming.append(rel)

        log5(
            f"[KG_RELATIONS] Entity '{matched_entity}' → "
            f"{len(outgoing)} outgoing, {len(incoming)} incoming relations."
        )

        human_text = self._build_human_response(
            matched_entity,
            outgoing,
            incoming=incoming,
            requested_rel=requested_rel,
            is_reverse=is_reverse,
        )

        return {
            "status": "ok",
            "action": "KG_RELATIONS",
            "entity": matched_entity,
            "outgoing_relations": outgoing,
            "incoming_relations": incoming,
            "outgoing_count": len(outgoing),
            "incoming_count": len(incoming),
            "human_response": human_text,
            "response": human_text,
            "message": human_text
        }