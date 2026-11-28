# runtime5/kg_loader.py
# SIRIUS LOCAL AI — KG Loader 5.x (FULLY FIXED & COMPATIBLE)

import json
import os

from runtime5.kg_core import KnowledgeGraph
from runtime5.kg_integrity import KGIntegrity
from runtime5.logging_5 import log5
from runtime5.error_handler_5 import ErrorHandler5
from runtime5.health_monitor_5 import HealthMonitor5
from runtime5.system_hooks_5 import SystemHooks5


class KGLoader:
    """
    Knowledge Pack Loader for Runtime 5.x.
    FIXED VERSION:
    - no trimming or rewriting entity names
    - no normalization
    - safe JSON loading
    - compatible with KGExportImport5
    - compatible with KnowledgeGraph5
    - compatible with KGEntity
    """

    def __init__(self, base_path="knowledge_packs"):
        self.base_path = base_path
        log5(f"[KGLoader] Initialized loader at: {base_path}")

    # --------------------------------------------------------
    # LOAD SINGLE PACK (FIXED)
    # --------------------------------------------------------
    def load_pack(self, filename: str) -> KnowledgeGraph:
        """
        Loads a single knowledge pack JSON file into a KnowledgeGraph.
        FIXES:
        - entity attributes loaded correctly
        - relations loaded correctly
        - no name rewriting
        - no normalization
        """

        def _exec():
            path = os.path.join(self.base_path, filename)

            if not os.path.exists(path):
                raise FileNotFoundError(f"Knowledge pack not found: {path}")

            log5(f"[KGLoader] Loading pack: {path}")

            # Load JSON safely
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception as exc:
                raise ValueError(f"Invalid JSON in pack '{filename}': {exc}")

            kg = KnowledgeGraph()

            # --------------------------------------------------------
            # ENTITIES (FIXED)
            # --------------------------------------------------------
            for name, ent in data.get("entities", {}).items():
                attributes = ent.get("attributes", {})

                # Create entity
                kg.add_entity(name)

                # Add attributes as facts
                for key, value in attributes.items():
                    try:
                        kg.add_fact(name, key, value)
                    except Exception as exc:
                        log5(f"[KGLoader] Could not add fact {key}={value} for {name}: {exc}")

            # --------------------------------------------------------
            # RELATIONS (FIXED)
            # --------------------------------------------------------
            for rel in data.get("relations", []):
                try:
                    src = rel.get("subject")
                    relation = rel.get("relation")
                    tgt = rel.get("object")
                    kg.add_relation(src, relation, tgt)
                except Exception as exc:
                    log5(f"[KGLoader] Invalid relation skipped: {exc}")

            # --------------------------------------------------------
            # INTEGRITY CHECK
            # --------------------------------------------------------
            integrity = KGIntegrity(kg).validate()

            if integrity.get("missing_entities") or integrity.get("cycles"):
                log5(f"[KGLoader] Integrity issues detected in pack '{filename}'")
                SystemHooks5.on_error("KG integrity validation failed.")

            log5(f"[KGLoader] Pack '{filename}' loaded successfully.")
            return kg

        return ErrorHandler5.safe_execute(
            _exec,
            context={"filename": filename},
            fallback=KnowledgeGraph()
        )

    # --------------------------------------------------------
    # LOAD ALL PACKS IN DIRECTORY (UNCHANGED)
    # --------------------------------------------------------
    def load_all(self):
        """
        Loads all JSON packs in the base directory.
        Returns dict: { filename: KnowledgeGraph }
        """

        def _exec():
            packs = {}

            if not os.path.exists(self.base_path):
                raise FileNotFoundError(f"Knowledge pack directory missing: {self.base_path}")

            for file in os.listdir(self.base_path):
                if file.endswith(".json"):
                    packs[file] = self.load_pack(file)

            log5(f"[KGLoader] Loaded {len(packs)} packs.")
            return packs

        return ErrorHandler5.safe_execute(
            _exec,
            context={"path": self.base_path},
            fallback={}
        )
