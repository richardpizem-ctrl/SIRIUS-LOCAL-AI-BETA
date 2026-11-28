# runtime5/workflow_step_registry_5.py
from runtime5.logging_5 import log5
from runtime5.error_handler_5 import ErrorHandler5
from runtime5.envoy_step_fetch_5 import EnvoyStepFetch5
from runtime5.envoy_step_execute_5 import EnvoyStepExecute5


# --------------------------------------------------------
# WORKFLOW CONTINUE (default fallback)
# --------------------------------------------------------
class WorkflowStepContinue5:
    """
    Proper workflow continue step.
    Allows workflow engine to continue to the next step.
    """

    name = "WORKFLOW_CONTINUE"

    def execute(self, payload, runtime=None):
        log5("[WorkflowStepContinue5] Executing WORKFLOW_CONTINUE step")

        return {
            "status": "continue",
            "action": "NEXT_STEP",
            "payload": payload,
            "notes": "Workflow continues normally."
        }


# --------------------------------------------------------
# ENVOY LEVEL 1 → KG STORE
# --------------------------------------------------------
class EnvoyStepLevel1:
    """
    Stores Level 1 metadata into the Knowledge Graph.
    Triggered after ENVOY_EXECUTE.
    """

    name = "ENVOY_LEVEL1"

    def execute(self, payload, runtime=None):
        log5("[EnvoyStepLevel1] Executing ENVOY_LEVEL1 step")

        result = payload.get("result", {})
        level1 = result.get("level1")

        if not level1:
            log5("[EnvoyStepLevel1] No Level 1 metadata found.")
            return {
                "status": "no-level1",
                "notes": "No Level 1 metadata in reasoning output."
            }

        # Zápis výhradne do aktívneho KG v bežiacom runtime
        kg = getattr(runtime, "kg", None)
        if kg and hasattr(kg, "add_metadata"):
            kg.add_metadata(level1)
            if hasattr(runtime, "autosave_kg"):
                runtime.autosave_kg()
        else:
            log5("[EnvoyStepLevel1] Active runtime KG not accessible.")

        log5(f"[EnvoyStepLevel1] Stored Level 1 metadata for URL: {level1.get('url')}")

        return {
            "status": "stored",
            "entity": level1.get("url"),
            "notes": "Level 1 metadata stored in KG."
        }


# --------------------------------------------------------
# KG NEIGHBORS – workflow krok
# --------------------------------------------------------
class WorkflowStepKGNeighbors5:
    """
    Workflow krok pre KG neighbors operáciu.
    Využíva centrálny KGQuery modul z runtime.
    """

    name = "KG_NEIGHBORS"

    def __init__(self, kg_query=None):
        self.kg_query = kg_query
        log5("[WorkflowStepKGNeighbors5] Initialized")

    def execute(self, payload, runtime=None):
        # payload môže byť string alebo dict
        entity = payload if isinstance(payload, str) else payload.get("entity")

        log5(f"[WorkflowStepKGNeighbors5] Executing KG_NEIGHBORS for entity={entity}")

        if not entity:
            log5("[WorkflowStepKGNeighbors5] Missing entity")
            return {"status": "ERROR", "reason": "missing_entity"}

        # Priorita: kg_query z aktívneho runtime
        query_engine = getattr(runtime, "kg_query", None) or self.kg_query

        result = []
        if query_engine:
            if hasattr(query_engine, "get_neighbors"):
                result = query_engine.get_neighbors(entity)
            elif hasattr(query_engine, "neighbors"):
                result = query_engine.neighbors(entity)
        elif runtime and hasattr(runtime, "kg") and hasattr(runtime.kg, "get_neighbors"):
            result = runtime.kg.get_neighbors(entity)

        return {
            "status": "OK",
            "entity": entity,
            "neighbors": result
        }


# --------------------------------------------------------
# REGISTRY
# --------------------------------------------------------
class WorkflowStepRegistry5:
    """
    Registers all workflow steps for Runtime 5.x
    """

    def __init__(self):
        self.steps = {}

    def register(self, name: str, step):
        self.steps[name] = step
        log5(f"[WorkflowStepRegistry5] Registered step: {name}")

    def get_step(self, name: str):
        return self.steps.get(name)

    def init_defaults(self, runtime=None):
        # Default fallback
        self.register("WORKFLOW_CONTINUE", WorkflowStepContinue5())

        # ENVOY steps
        self.register("ENVOY_FETCH", EnvoyStepFetch5())
        self.register("ENVOY_EXECUTE", EnvoyStepExecute5())

        # Level 1 → KG
        self.register("ENVOY_LEVEL1", EnvoyStepLevel1())

        # ⭐ KG NEIGHBORS (prepojené na skutočné jadro runtime bez split-brainu)
        kg_query_instance = getattr(runtime, "kg_query", None)
        self.register("KG_NEIGHBORS", WorkflowStepKGNeighbors5(kg_query_instance))

        log5("[WorkflowStepRegistry5] Default steps initialized")