# runtime5/kg_query.py
# SIRIUS LOCAL AI — KG Query Module 5.x (Unified Schema)
from __future__ import annotations

import unicodedata
from collections import deque
from typing import Any, Dict, List, Optional, Set, Tuple

from runtime5.error_handler_5 import ErrorHandler5
from runtime5.logging_5 import log5


class KGQuery:
    """
    Unified KG Query Engine for Runtime 5.x.
    Works with dict-based KnowledgeGraph:
        entities = { name: { "name":..., "attributes":{...} } }
        relations = [ { "source":..., "relation":..., "target":... } ]
    """

    def __init__(self, kg):
        self.kg = kg
        log5("[KGQuery] Initialized query engine (Unified Schema).")

    def _strip_accents(self, text: str) -> str:
        if not isinstance(text, str):
            return ""
        return "".join(
            c for c in unicodedata.normalize("NFD", text)
            if unicodedata.category(c) != "Mn"
        ).lower().strip()

    # --------------------------------------------------------
    # ALIAS RESOLUTION HELPER (Accent-Insensitive)
    # --------------------------------------------------------
    def _resolve_canonical_key(self, key: str) -> str:
        """Presmeruje aliasy na skutočnú kanonickú entitu."""
        if not key:
            return key
        visited = set()
        curr = key.strip().lower()
        curr_no_acc = self._strip_accents(curr)

        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        while curr not in visited:
            visited.add(curr)
            alias_target = None

            for r in (all_relations or []):
                src = str(r.get("source", "")).strip().lower()
                rel = self._strip_accents(str(r.get("relation", "")))
                tgt = str(r.get("target", "")).strip().lower()

                if (src == curr or self._strip_accents(src) == curr_no_acc) and rel == "alias":
                    alias_target = tgt
                    break

            if alias_target and alias_target != curr:
                curr = alias_target
                curr_no_acc = self._strip_accents(curr)
            else:
                break
        return curr

    # --------------------------------------------------------
    # RELATION / PROPERTY SEARCH HELPER (Accent-Insensitive)
    # --------------------------------------------------------
    def _search_relations_for_attribute(self, entity_key: str, attribute: str) -> Optional[str]:
        """Vyhľadá cieľové entity cez relácie bez ohľadu na diakritiku v source/target."""
        if not entity_key or not attribute:
            return None

        attr_clean = self._strip_accents(attribute)
        ent_norm = self._strip_accents(entity_key)

        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        out_rels = [
            r for r in all_relations
            if self._strip_accents(str(r.get("source", ""))) == ent_norm
        ]
        in_rels = [
            r for r in all_relations
            if self._strip_accents(str(r.get("target", ""))) == ent_norm
        ]

        ent_display = entity_key.capitalize()
        all_entities = getattr(self.kg, "entities", {})
        if isinstance(all_entities, dict):
            for k, v in all_entities.items():
                if self._strip_accents(k) == ent_norm:
                    ent_display = v.get("attributes", {}).get("nazov", ent_display)
                    break

        # 1. Otázka na nástroje ("nástroj", "pouziva")
        if attr_clean in ("nastroj", "nastroje", "pouziva"):
            found_tools = []
            for r in out_rels:
                rel_type = self._strip_accents(str(r.get("relation", "")))
                if rel_type == "pouziva":
                    tgt = str(r.get("target", ""))
                    tgt_name = tgt.capitalize()
                    tgt_obj = all_entities.get(tgt, {}) if isinstance(all_entities, dict) else {}
                    if isinstance(tgt_obj, dict) and "attributes" in tgt_obj:
                        tgt_name = tgt_obj["attributes"].get("nazov", tgt_name)
                    found_tools.append(tgt_name)

            if not found_tools:
                for r in out_rels:
                    tgt = str(r.get("target", ""))
                    tgt_out = [
                        tr for tr in all_relations
                        if self._strip_accents(str(tr.get("source", ""))) == self._strip_accents(tgt)
                    ]
                    for tr in tgt_out:
                        if (
                            self._strip_accents(str(tr.get("relation", ""))) == "je"
                            and self._strip_accents(str(tr.get("target", ""))) == "nastroj"
                        ):
                            found_tools.append(tgt.capitalize())

            if found_tools:
                tools_str = ", ".join(dict.fromkeys(found_tools))
                return f"SIRIUS: {ent_display} používa tieto nástroje: {tools_str}."

        # 2. Otázka na materiál ("material", "vyrobene_z", "z coho")
        if attr_clean in ("material", "materialy", "vyrobene_z", "pracuje_s"):
            found_mats = []
            for r in out_rels:
                rel_type = self._strip_accents(str(r.get("relation", "")))
                if rel_type in ("vyrobene_z", "pracuje_s"):
                    tgt = str(r.get("target", ""))
                    tgt_name = tgt.capitalize()
                    tgt_obj = all_entities.get(tgt, {}) if isinstance(all_entities, dict) else {}
                    if isinstance(tgt_obj, dict) and "attributes" in tgt_obj:
                        tgt_name = tgt_obj["attributes"].get("nazov", tgt_name)
                    found_mats.append(tgt_name)

            if found_mats:
                mats_str = ", ".join(dict.fromkeys(found_mats))
                return f"SIRIUS: {ent_display} – materiál / surovina: {mats_str}."

        # 3. Otázka na výrobky / čo vyrába ("vyraba", "vyroba")
        if attr_clean in ("vyraba", "vyroba", "produkty"):
            found_products = []
            for r in out_rels:
                rel_type = self._strip_accents(str(r.get("relation", "")))
                if rel_type == "vyraba":
                    tgt = str(r.get("target", ""))
                    tgt_name = tgt.capitalize()
                    tgt_obj = all_entities.get(tgt, {}) if isinstance(all_entities, dict) else {}
                    if isinstance(tgt_obj, dict) and "attributes" in tgt_obj:
                        tgt_name = tgt_obj["attributes"].get("nazov", tgt_name)
                    found_products.append(tgt_name)

            if found_products:
                prod_str = ", ".join(dict.fromkeys(found_products))
                return f"SIRIUS: {ent_display} vyrába: {prod_str}."

        # 4. Otázka na predmet výskumu / čo skúma ("skuma", "zaobera_sa")
        if attr_clean in ("skuma", "zaobera_sa", "predmet_vyskumu"):
            found_topics = []
            for r in out_rels:
                rel_type = self._strip_accents(str(r.get("relation", "")))
                if rel_type in ("skuma", "zaobera_sa"):
                    tgt = str(r.get("target", ""))
                    tgt_name = tgt.capitalize()
                    tgt_obj = all_entities.get(tgt, {}) if isinstance(all_entities, dict) else {}
                    if isinstance(tgt_obj, dict) and "attributes" in tgt_obj:
                        tgt_name = tgt_obj["attributes"].get("nazov", tgt_name)
                    found_topics.append(tgt_name)

            if found_topics:
                topics_str = ", ".join(dict.fromkeys(found_topics))
                return f"SIRIUS: {ent_display} skúma: {topics_str}."

        # 5. Generické vyhľadanie podľa typu relácie
        direct_matches = []
        for r in out_rels:
            if self._strip_accents(str(r.get("relation", ""))) == attr_clean:
                tgt = str(r.get("target", ""))
                direct_matches.append(tgt.capitalize())

        if direct_matches:
            match_str = ", ".join(dict.fromkeys(direct_matches))
            return f"SIRIUS: {ent_display} – {attribute}: {match_str}."

        # 6. Kto vyrába X / kto skúma X (inbound)
        rev_matches = []
        for r in in_rels:
            rel_type = self._strip_accents(str(r.get("relation", "")))
            if rel_type in (attr_clean, "vyraba", "skuma", "pouziva"):
                src = str(r.get("source", ""))
                rev_matches.append(src.capitalize())

        if rev_matches:
            rev_str = ", ".join(dict.fromkeys(rev_matches))
            return f"SIRIUS: Pre '{ent_display}' evidujem väzbu cez: {rev_str}."

        return None

    # --------------------------------------------------------
    # REVERSE HABITAT SEARCH
    # --------------------------------------------------------
    def _search_reverse_habitat(self, parent_key: str, location_query: str) -> Optional[str]:
        if not parent_key or not location_query:
            return None

        loc_clean = self._strip_accents(location_query)
        subtypes = []

        all_relations = getattr(self.kg, "relations", [])
        if not all_relations and hasattr(self.kg, "get_all_relations"):
            all_relations = self.kg.get_all_relations()

        for r in (all_relations or []):
            rel_type = self._strip_accents(str(r.get("relation", "")))
            tgt = self._strip_accents(str(r.get("target", "")))
            if tgt == self._strip_accents(parent_key) and rel_type in ("poddruh", "je"):
                src = r.get("source")
                if src and self._strip_accents(src) != self._strip_accents(parent_key):
                    subtypes.append(src)

        candidates = [parent_key] + subtypes
        matches = []

        all_entities = getattr(self.kg, "entities", {})
        for cand in candidates:
            cand_no_acc = self._strip_accents(cand)
            for k, ent_data in all_entities.items():
                if self._strip_accents(k) == cand_no_acc:
                    attrs = ent_data.get("attributes", {}) if isinstance(ent_data, dict) else {}
                    habitat = None
                    for ak, av in attrs.items():
                        if any(h in self._strip_accents(ak) for h in ["vyskyt", "lokalita", "habitat"]):
                            habitat = str(av)
                            break

                    if habitat and loc_clean in self._strip_accents(habitat):
                        formal_name = attrs.get("nazov") or k.capitalize()
                        matches.append(f"{formal_name} (výskyt: {habitat})")

        if matches:
            capitalized_loc = location_query.capitalize()
            return f"SIRIUS: V lokalite '{capitalized_loc}' evidujem tieto taxóny / druhy:\n- " + "\n- ".join(matches)

        return None

    # --------------------------------------------------------
    # ENTITY & ATTRIBUTE COMPLETENESS CHECK
    # --------------------------------------------------------
    def check_entity_completeness(self, entity: str, attribute: str = None, location_query: str = None):
        def _exec():
            if not entity:
                return {"status": "missing", "entity": entity}

            raw_key = entity.strip().lower()
            key = self._resolve_canonical_key(raw_key)
            key_no_acc = self._strip_accents(key)
            raw_no_acc = self._strip_accents(raw_key)

            found_key = None
            all_entities = getattr(self.kg, "entities", {})

            for e_name in all_entities.keys():
                if e_name.strip().lower() == key:
                    found_key = e_name
                    break

            if not found_key:
                for e_name in all_entities.keys():
                    if e_name.strip().lower() == raw_key:
                        found_key = e_name
                        break

            if not found_key:
                for e_name in all_entities.keys():
                    e_no_acc = self._strip_accents(e_name)
                    if e_no_acc in (key_no_acc, raw_no_acc):
                        found_key = e_name
                        break

            if not found_key:
                log5(f"[KGQuery] Entity '{entity}' not found in graph.")
                return {"status": "missing", "entity": entity}

            if location_query or (attribute and any(g in attribute.lower() for g in ["slovensko", "galapagy", "afrika", "azia"])):
                target_loc = location_query or attribute
                rev_res = self._search_reverse_habitat(found_key, target_loc)
                if rev_res:
                    return {
                        "status": "complete",
                        "entity": found_key,
                        "attributes": all_entities.get(found_key, {}).get("attributes", {}),
                        "message": rev_res,
                    }

            entity_data = all_entities.get(found_key, {})
            attributes = entity_data.get("attributes", {})

            if attribute:
                attr_key = attribute.strip().lower()

                rel_answer = self._search_relations_for_attribute(found_key, attr_key)
                if rel_answer:
                    return {
                        "status": "complete",
                        "entity": found_key,
                        "attributes": attributes,
                        "message": rel_answer,
                    }

                found_attr_val = None
                for k, v in attributes.items():
                    if attr_key in k.lower() or k.lower() in attr_key:
                        found_attr_val = v
                        break

                if found_attr_val:
                    cap_ent = found_key.capitalize()
                    return {
                        "status": "complete",
                        "entity": found_key,
                        "attributes": attributes,
                        "message": f"SIRIUS: {cap_ent} – {attr_key}: {found_attr_val}.",
                    }

                is_geo_req = any(g in attr_key for g in ["vyskyt", "lokalita", "habitat", "kde"])
                if is_geo_req:
                    rev_res = self._search_reverse_habitat(found_key, "slovensko")
                    if rev_res:
                        return {
                            "status": "complete",
                            "entity": found_key,
                            "attributes": attributes,
                            "message": rev_res,
                        }

                log5(f"[KGQuery] Entity '{found_key}' found, but requested attribute/relation '{attribute}' not resolved.")
                return {
                    "status": "missing_attribute",
                    "entity": found_key,
                    "attribute": attribute,
                    "message": f"SIRIUS: Entitu '{found_key}' poznám, ale informáciu o '{attribute}' nemám v pamäti.",
                }

            relations_out = self.kg.get_relations_outbound(found_key) if hasattr(self.kg, "get_relations_outbound") else []
            relations_in = self.kg.get_relations_inbound(found_key) if hasattr(self.kg, "get_relations_inbound") else []

            # DYNAMICKÉ SESTAVENIE SPRÁVY: Zhrnutie + Všetky ostatné atribúty (napr. strava, vaha atď.)
            summary_val = attributes.get("zhrnutie")
            if summary_val:
                formatted_message = f"SIRIUS: {summary_val}"
                # Pridáme doplňujúce atribúty, ak existujú (okrem samotného zhrnutia a názvu/stavu)
                extra_attrs = []
                for attr_name, attr_val in attributes.items():
                    if attr_name not in ("zhrnutie", "nazov", "stav", "zdroj", "detail"):
                        extra_attrs.append(f"{attr_name.capitalize()}: {attr_val}")
                if extra_attrs:
                    formatted_message += "\n" + " | ".join(extra_attrs)
            else:
                formatted_message = f"SIRIUS: Dáta pre entitu '{found_key.upper()}':\n"
                for attr_name, attr_val in attributes.items():
                    formatted_message += f"- {attr_name}: {attr_val}\n"
                formatted_message = formatted_message.strip()

            return {
                "status": "complete",
                "entity": found_key,
                "relations_out": relations_out,
                "relations_in": relations_in,
                "attributes": attributes,
                "message": formatted_message,
            }

        return ErrorHandler5.safe_execute(
            _exec,
            context={"entity": entity, "attribute": attribute, "location_query": location_query},
            fallback={"status": "error", "entity": entity},
        )

    def get_related_entities(self, entity: str) -> List[Dict[str, Any]]:
        def _exec():
            if not entity:
                return []
            key = self._resolve_canonical_key(entity.strip().lower())
            all_entities = getattr(self.kg, "entities", {})
            if key not in all_entities:
                return []
            results = []
            if hasattr(self.kg, "get_relations_outbound"):
                for r in self.kg.get_relations_outbound(key):
                    results.append({
                        "direction": "out",
                        "relation": r["relation"],
                        "entity": r["target"],
                        "source": r["source"],
                        "target": r["target"],
                    })
            if hasattr(self.kg, "get_relations_inbound"):
                for r in self.kg.get_relations_inbound(key):
                    results.append({
                        "direction": "in",
                        "relation": r["relation"],
                        "entity": r["source"],
                        "source": r["source"],
                        "target": r["target"],
                    })
            results = [dict(t) for t in {tuple(d.items()) for d in results}]
            return results
        return ErrorHandler5.safe_execute(_exec, context=entity, fallback=[])

    def get_incoming_relations(self, entity: str) -> List[Dict[str, Any]]:
        def _exec():
            if not entity:
                return []
            key = self._resolve_canonical_key(entity.strip().lower())
            all_entities = getattr(self.kg, "entities", {})
            if key not in all_entities:
                return []
            incoming = []
            if hasattr(self.kg, "get_relations_inbound"):
                for r in self.kg.get_relations_inbound(key):
                    incoming.append({
                        "source": r["source"],
                        "relation": r["relation"],
                        "target": r["target"],
                    })
            return incoming
        return ErrorHandler5.safe_execute(_exec, context=entity, fallback=[])

    def get_outgoing_relations(self, entity: str) -> List[Dict[str, Any]]:
        def _exec():
            key = self._resolve_canonical_key(entity.strip().lower())
            all_entities = getattr(self.kg, "entities", {})
            if key not in all_entities:
                return []
            outgoing = []
            if hasattr(self.kg, "get_relations_outbound"):
                for r in self.kg.get_relations_outbound(key):
                    outgoing.append({
                        "source": r["source"],
                        "relation": r["relation"],
                        "target": r["target"],
                    })
            return outgoing
        return ErrorHandler5.safe_execute(_exec, context=entity, fallback=[])

    def get_neighbors(self, entity: str) -> List[str]:
        def _exec():
            if not entity:
                return []
            key = self._resolve_canonical_key(entity.strip().lower())
            all_entities = getattr(self.kg, "entities", {})
            if key not in all_entities:
                return []
            if hasattr(self.kg, "get_neighbors"):
                return self.kg.get_neighbors(key)
            return []
        return ErrorHandler5.safe_execute(_exec, context=entity, fallback=[])

    def shortest_path(self, start: str, end: str) -> Optional[List[str]]:
        def _exec():
            if not start or not end:
                return None
            s = self._resolve_canonical_key(start.strip().lower())
            e = self._resolve_canonical_key(end.strip().lower())
            all_entities = getattr(self.kg, "entities", {})
            if s not in all_entities or e not in all_entities:
                return None

            queue = deque([(s, [s])])
            visited = set()

            while queue:
                current, path = queue.popleft()
                if current == e:
                    return path
                visited.add(current)
                for rel in self.get_related_entities(current):
                    neighbor = rel.get("entity", "").strip().lower()
                    if neighbor and neighbor not in visited:
                        visited.add(neighbor)
                        queue.append((neighbor, path + [neighbor]))
            return None

        return ErrorHandler5.safe_execute(
            _exec, context={"start": start, "end": end}, fallback=None
        )

    def traverse_multi_hop(self, start: str, max_depth: int = 3) -> Dict[str, Any]:
        def _exec():
            if not start:
                return {"start": None, "levels": []}
            s = self._resolve_canonical_key(start.strip().lower())
            all_entities = getattr(self.kg, "entities", {})
            if s not in all_entities:
                return {"start": start, "levels": []}

            levels = []
            visited = set([s])
            current_level = [s]
            depth = 0

            while current_level and depth < max_depth:
                next_level = []
                level_nodes = []
                level_edges = []

                for node in current_level:
                    neighbors = self.kg.get_neighbors(node) if hasattr(self.kg, "get_neighbors") else []
                    level_nodes.append(node)
                    for n in neighbors:
                        if n not in visited:
                            visited.add(n)
                            next_level.append(n)
                    rels = self.kg.get_relations(node) if hasattr(self.kg, "get_relations") else []
                    for r in rels:
                        level_edges.append({
                            "source": r["source"],
                            "relation": r["relation"],
                            "target": r["target"],
                        })

                levels.append({
                    "depth": depth,
                    "nodes": level_nodes,
                    "edges": level_edges,
                })
                current_level = next_level
                depth += 1

            return {"start": start, "levels": levels}

        return ErrorHandler5.safe_execute(
            _exec, context={"start": start, "max_depth": max_depth}, fallback={"start": start, "levels": []}
        )