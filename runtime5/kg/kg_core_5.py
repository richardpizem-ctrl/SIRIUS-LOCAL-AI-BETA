import logging
from typing import Dict, List, Any
import json
import os

logger = logging.getLogger("KnowledgeGraph5")


class KnowledgeGraph5:
    """
    Stabilný Knowledge Graph pre Runtime 5.x

    ŠTRUKTÚRA:
        entities: {
            "pes": {
                "farba": "hneda",
                "vek": "5"
            }
        }

        relations: [
            {"subject": "pes", "relation": "je", "object": "zviera"}
        ]
    """

    def __init__(self):
        # Každá entita má DIKT atribútov
        self.entities: Dict[str, Dict[str, Any]] = {}

        # Relácie sú zoznam dictov
        self.relations: List[Dict[str, str]] = []

        # STOP-SLOVÁ — nesmú byť entity
        self.stop_words = {"co", "čo", "kto", "kde", "ako", "preco", "prečo"}

        logger.info("[KnowledgeGraph5] Initialized")

        # AUTOLOAD pri štarte
        self._autoload()

    # ---------------------------------------------------------
    # AUTOSAVE / AUTOLOAD
    # ---------------------------------------------------------
    def _get_autosave_path(self) -> str:
        """
        Vráti cestu k autosave súboru.
        Môžeš si to upraviť na absolútnu cestu, ak chceš.
        """
        return os.path.join(os.getcwd(), "autosave_kg.json")

    def _autoload(self):
        """
        Načíta KG z autosave_kg.json, ak existuje.
        """
        path = self._get_autosave_path()
        if not os.path.exists(path):
            logger.info("[KnowledgeGraph5] No autosave file found")
            return

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.entities = data.get("entities", {})
                self.relations = data.get("relations", [])
            logger.info("[KnowledgeGraph5] Autoload OK")
        except Exception as e:
            logger.error(f"[KnowledgeGraph5] Autoload error: {e}")

    def _autosave(self):
        """
        Uloží aktuálny KG do autosave_kg.json.
        Volá sa po každej zmene.
        """
        path = self._get_autosave_path()
        try:
            data = {
                "entities": self.entities,
                "relations": self.relations
            }
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            logger.info("[KnowledgeGraph5] Autosave OK")
        except Exception as e:
            logger.error(f"[KnowledgeGraph5] Autosave error: {e}")

    # ---------------------------------------------------------
    # ENTITY MANAGEMENT
    # ---------------------------------------------------------
    def add_entity(self, name: str):
        """Vytvorí entitu, ak neexistuje."""
        if name.lower() in self.stop_words:
            logger.warning(f"[KnowledgeGraph5] Ignored stop-word entity: {name}")
            return

        if name not in self.entities:
            self.entities[name] = {}
            logger.info(f"[KnowledgeGraph5] Added entity: {name}")
            self._autosave()

    def has_entity(self, name: str) -> bool:
        """Overí, či entita existuje."""
        return name in self.entities

    # ---------------------------------------------------------
    # FACTS (ATTRIBUTES)
    # ---------------------------------------------------------
    def add_fact(self, subject: str, fact: str, value: Any):
        """
        Uloží atribút:
            pes.farba = hneda
        """
        self.add_entity(subject)
        logger.info(f"[KnowledgeGraph5] add_fact {subject}.{fact} = {value}")
        self.entities[subject][fact] = value
        self._autosave()

    def get_facts(self, subject: str) -> Dict[str, Any]:
        """Vráti všetky atribúty entity."""
        return self.entities.get(subject, {})

    # ---------------------------------------------------------
    # RELATIONS
    # ---------------------------------------------------------
    def add_relation(self, subject: str, relation: str, obj: str):
        """
        Pridá reláciu medzi dvoma entitami.
        OPRAVA:
        - odstránené self-loop chyby typu cicavec -> cicavec
        - stabilné ukladanie relácií
        """
        self.add_entity(subject)
        self.add_entity(obj)

        # Ochrana proti self-loop chybám
        if subject == obj:
            logger.warning(f"[KnowledgeGraph5] Ignored invalid self-loop relation: {subject} -[{relation}]-> {obj}")
            return

        logger.info(f"[KnowledgeGraph5] add_relation {subject} -[{relation}]-> {obj}")

        self.relations.append({
            "subject": subject,
            "relation": relation,
            "object": obj
        })
        self._autosave()

    def get_relations_from(self, subject: str) -> List[Dict[str, str]]:
        return [r for r in self.relations if r["subject"] == subject]

    def get_relations_between(self, subject: str, obj: str) -> List[Dict[str, str]]:
        return [
            r for r in self.relations
            if r["subject"] == subject and r["object"] == obj
        ]

    def get_relations(self, subject: str = None) -> List[Dict[str, str]]:
        """Vráti všetky relácie alebo len pre subjekt."""
        if subject is None:
            return self.relations
        return [r for r in self.relations if r["subject"] == subject]

    # ⭐⭐⭐ NOVÁ METÓDA — NUTNÁ PRE KG_EXPLAIN_DEEP ⭐⭐⭐
    def get_relations_for_entity(self, entity: str) -> List[Dict[str, str]]:
        """
        Vráti všetky relácie, kde entita vystupuje ako subject alebo object.
        Toto je presne to, čo KG_EXPLAIN_DEEP potrebuje.
        """
        if not entity:
            return []

        entity = entity.strip().lower()
        results = []

        for r in self.relations:
            s = r.get("subject", "").strip().lower()
            t = r.get("object", "").strip().lower()

            if s == entity or t == entity:
                results.append(r)

        return results

    # ---------------------------------------------------------
    # SIMPLE REASONING HELPERS
    # ---------------------------------------------------------
    def paths_between(self, a: str, b: str, max_depth: int = 3) -> List[List[Dict[str, str]]]:
        """Nájde jednoduché cesty medzi entitami."""
        paths: List[List[Dict[str, str]]] = []

        def dfs(current: str, target: str, depth: int, path: List[Dict[str, str]]):
            if depth > max_depth:
                return
            for r in self.relations:
                if r["subject"] == current:
                    new_path = path + [r]
                    if r["object"] == target:
                        paths.append(new_path)
                    else:
                        dfs(r["object"], target, depth + 1, new_path)

        dfs(a, b, 0, [])
        return paths

    # ---------------------------------------------------------
    # ⭐⭐⭐ KROK 5 — KONFLIKTY ⭐⭐⭐
    # ---------------------------------------------------------
    def detect_conflicts(self, entity: str) -> Dict[str, Any]:
        conflicts = []

        # 1. Stop-word entity
        if entity.lower() in self.stop_words:
            conflicts.append(f"Entity '{entity}' je stop-slovo a nemá byť v KG.")

        # 2. Entity neexistuje
        if entity not in self.entities:
            conflicts.append(f"Entita '{entity}' neexistuje v KG.")

        # 3. Self-loop relácie
        conflicts.extend(self._detect_self_loops(entity))

        # 4. Dedičnosť slučky
        conflicts.extend(self._detect_inheritance_loops(entity))

        # 5. Orbit konflikty
        conflicts.extend(self._detect_orbit_conflicts(entity))

        # 6. Type konflikty
        conflicts.extend(self._detect_type_conflicts(entity))

        # 7. Duplicitné relácie
        conflicts.extend(self._detect_duplicate_relations(entity))

        return {
            "entity": entity,
            "conflicts": conflicts,
            "status": "ok"
        }

    # ---------------------------------------------------------
    # SELF-LOOP DETECTION
    # ---------------------------------------------------------
    def _detect_self_loops(self, entity: str) -> List[str]:
        out = []
        for r in self.relations:
            if r["subject"] == entity and r["object"] == entity:
                out.append(f"Self-loop: {entity} -[{r['relation']}]-> {entity}")
        return out

    # ---------------------------------------------------------
    # INHERITANCE LOOP DETECTION
    # ---------------------------------------------------------
    def _detect_inheritance_loops(self, entity: str) -> List[str]:
        out = []
        visited = set()
        current = entity

        while True:
            if current in visited:
                out.append(f"Dedičnosť vytvára slučku: {current}")
                break

            visited.add(current)

            rels = [
                r for r in self.relations
                if r["subject"] == current and r["relation"] == "dedicnost"
            ]

            if not rels:
                break

            current = rels[0]["object"]

        return out

    # ---------------------------------------------------------
    # ORBIT CONFLICT DETECTION
    # ---------------------------------------------------------
    def _detect_orbit_conflicts(self, entity: str) -> List[str]:
        out = []
        facts = self.get_facts(entity)

        # moon.orbits_star = True + moon -> earth
        if facts.get("orbits_star") is True:
            rels = self.get_relations_from(entity)
            for r in rels:
                if r["relation"] == "orbits" and r["object"] != "sun":
                    out.append(
                        f"Orbit conflict: {entity} má orbits_star=True ale obieha {r['object']}."
                    )

        return out

    # ---------------------------------------------------------
    # TYPE CONFLICT DETECTION
    # ---------------------------------------------------------
    def _detect_type_conflicts(self, entity: str) -> List[str]:
        out = []
        facts = self.get_facts(entity)

        if facts.get("type") == "planet" and facts.get("inferred_type") == "planet_orbiting_star":
            out.append(f"Type conflict: {entity} má type=planet ale inferred_type=planet_orbiting_star.")

        return out

    # ---------------------------------------------------------
    # DUPLICATE RELATIONS
    # ---------------------------------------------------------
    def _detect_duplicate_relations(self, entity: str) -> List[str]:
        out = []
        seen = set()

        for r in self.relations:
            if r["subject"] == entity:
                key = (r["subject"], r["relation"], r["object"])
                if key in seen:
                    out.append(f"Duplicita relácie: {entity} -[{r['relation']}]-> {r['object']}")
                seen.add(key)

        return out
