from .logging_5 import log5
from .health_monitor_5 import HealthMonitor5
from .workflow_engine_5 import WorkflowEngine5
from .reasoning_engine_5 import ReasoningEngine5
from .system_hooks_5 import SystemHooks5
from .kg_core import KnowledgeGraph

from .input_parser_5 import InputParser5

from .kg_query import KGQuery
from .kg_reasoner import KGReasoner
from .kg_router import KGRouter

from .system_agent_5 import SystemAgent5
from .envoy_quarantine_5 import EnvoyQuarantine5
from .envoy_permission_layer_5 import PermissionLayer5
from .envoy_execution_layer_5 import EnvoyExecutionLayer5
from .envoy_normalizer_5 import EnvoyNormalizer5
from .envoy_client_5 import EnvoyClient5

from .self_repair_5 import SelfRepair5

from .security.security_family_5_x import SecurityFamily5_x as SecurityFamily5
from .behavior_filter_5 import BehaviorFilter5
from .security.family_safety_rules_5_x import FamilySafetyRules5_x

from .security.identity_engine_3_1 import IdentityEngine3_1

from .contextual_behavior_engine_5 import ContextualBehaviorEngine5
from .kg_light_5 import KGLight5

from .query_normalizer_5 import QueryNormalizer5
from .anchor_resolver_5 import AnchorResolver5

from .reasoning_rules_engine_5 import ReasoningRulesEngine5


class RuntimeCore5:
    """
    Central orchestrator for Runtime 5.x (SAFE MODE – FÁZA 3).
    """

    def __init__(self, kg: KnowledgeGraph = None):
        log5("[RuntimeCore5] Initializing Runtime 5.x")

        self.permission_layer = PermissionLayer5()
        self.kg = kg if kg is not None else KnowledgeGraph()

        # AUTOLOAD KG SNAPSHOT
        try:
            from .kg_export_import_5 import KGExportImport5
            loader = KGExportImport5(self.kg)
            result = loader.import_from_file("autosave_kg.json")

            if result.get("status") == "ok":
                log5(
                    f"[RuntimeCore5] AUTOLOAD completed → autosave_kg.json "
                    f"(entities={result.get('loaded_entities')}, "
                    f"relations={result.get('loaded_relations')})"
                )
            else:
                log5(
                    f"[RuntimeCore5] AUTOLOAD skipped/failed: "
                    f"{result.get('error', 'unknown error')}"
                )
        except Exception as e:
            log5(f"[RuntimeCore5] AUTOLOAD skipped/failed: {e}")

        # KG modules
        self.kg_query = KGQuery(self.kg)
        self.rre = ReasoningRulesEngine5(self)
        self.kg_reasoner = KGReasoner(self.kg, self.kg_query, self.rre)
        self.kg_router = KGRouter(self.kg, self.kg_reasoner)
        self.kg_light = KGLight5(self.kg)

        # ENVOY
        self.quarantine = EnvoyQuarantine5()
        self.envoy_client = EnvoyClient5()
        self.envoy_normalizer = EnvoyNormalizer5()
        self.envoy_execution_layer = EnvoyExecutionLayer5(self)

        # SYSTEM
        self.health = HealthMonitor5()
        self.workflow = WorkflowEngine5(self)
        self.self_repair = SelfRepair5()

        self.system_agent = SystemAgent5(
            kg=self.kg,
            quarantine=self.quarantine
        )
        self.system_agent.runtime = self

        # ReasoningEngine5
        self.reasoner = ReasoningEngine5(
            kg=self.kg,
            reasoner=self.kg_reasoner
        )

        # INPUT
        self.parser = InputParser5()
        self.security = SecurityFamily5("config/security_identity.json")
        self.identity_engine = IdentityEngine3_1("config/security_identity.json")
        self.behavior_filter = BehaviorFilter5()
        self.family_safety = FamilySafetyRules5_x()
        self.context_engine = ContextualBehaviorEngine5()

        self.query_normalizer = QueryNormalizer5()
        self.anchor_resolver = AnchorResolver5(self.kg)

        # aby CLI mohlo používať self.runtime.runtime.kg
        self.runtime = self

        log5("[RuntimeCore5] Initialization complete")

    # ---------------------------------------------------------
    # MAIN EXECUTION ENTRY
    # ---------------------------------------------------------
    def process(self, data: dict):
        raw_input = data.get("input", "")
        log5(f"[RuntimeCore5] Processing input: {data}")

        parsed = self.parser.parse(raw_input)

        if raw_input.lower().startswith("kg"):
            normalized = raw_input
            log5(f"[RuntimeCore5] Normalized input (KG-safe): {normalized}")
        else:
            normalized = self.query_normalizer.normalize(raw_input)
            log5(f"[RuntimeCore5] Normalized input: {normalized}")

        if normalized.lower().startswith("kg set "):
            anchor = {"source": None, "relation": None, "target": None}
            log5("[RuntimeCore5] AnchorResolver skipped for KG SET")
        else:
            anchor = self.anchor_resolver.resolve(normalized)

        intent = parsed.get("intent")
        entity = parsed.get("entity")
        args = parsed.get("args") or {}

        # fallback sa spustí aj pri intent == "UNKNOWN"
        if not intent or intent == "UNKNOWN":
            lower = raw_input.strip().lower()

            if lower == "kg_list":
                intent = "kg.list"
            elif lower.startswith("kg_get"):
                intent = "kg.get"
            elif lower.startswith("kg_set"):
                intent = "kg.set"
            elif lower.startswith("kg_search"):
                intent = "kg.search"
            elif lower.startswith("kg_attributes"):
                intent = "kg.attributes"
            elif lower.startswith("kg_relations"):
                intent = "kg.relations"
            elif lower.startswith("kg_path"):
                intent = "kg.path"
            elif lower.startswith("kg_query"):
                intent = "kg.query"
            elif lower.startswith("kg_export"):
                intent = "kg.export"
            elif lower.startswith("kg_import"):
                intent = "kg.import"
            elif lower.startswith("kg_backup"):
                intent = "kg.backup"
            elif lower.startswith("kg_restore"):
                intent = "kg.restore"
            elif lower.startswith("kg_unset"):
                intent = "kg.unset"
            elif lower.startswith("kg_rename"):
                intent = "kg.rename"
            elif lower.startswith("kg_exists"):
                intent = "kg.exists"
            elif lower.startswith("kg_stats"):
                intent = "kg.stats"
            elif lower.startswith("kg_delete"):
                intent = "kg.delete"
            elif lower.startswith("kg_explain_deep"):
                intent = "kg.explain_deep"
            elif lower.startswith("kg_explain"):
                intent = "kg.explain"
            elif lower.startswith("kg_remove_relation"):
                intent = "kg.remove_relation"
            elif lower.startswith("kg_explore"):
                intent = "kg.explore"
            elif lower.startswith("kg_infer"):
                intent = "kg.infer"

        if intent == "kg.set":
            attr = args.get("attribute")
            value = args.get("value")
            args["key"] = attr
            args["value"] = value

        args["raw_input"] = raw_input
        args["anchor"] = anchor

        # KG príkazy nejdú cez ReasoningEngine5
        if intent and intent.startswith("kg."):
            reasoning_output = {
                "intent": intent,
                "entity": entity,
                "args": args,
                "route": "DEFAULT",
                "mode": "developer",
                "notes": "KG direct route (ReasoningEngine5 bypass).",
                "degraded": False,
            }
        else:
            reasoning_output = self.reasoner.reason(
                intent=intent,
                entity=entity,
                args=args
            )

        try:
            identity = self.identity_engine.get_identity({"input": raw_input})
            log5(f"[RuntimeCore5] COLNIK identity={identity}")

            try:
                policy_result = self.permission_layer.policy_engine.evaluate(intent)
            except Exception as e:
                log5(f"[RuntimeCore5] PolicyEngine error: {e}")
                policy_result = "ALLOW"

            if policy_result == "DENY":
                return {
                    "status": "DENY",
                    "reason": "policy",
                    "message": f"Operation '{intent}' denied by PolicyEngine."
                }

            try:
                bf = self.behavior_filter.check(
                    text=raw_input,
                    context_score=100,
                    identity=identity
                )
                if not bf.allowed:
                    return {
                        "status": "DENY",
                        "reason": "behavior",
                        "message": f"BehaviorFilter blocked operation '{intent}'.",
                        "rule": bf.rule_id
                    }
            except Exception as e:
                log5(f"[RuntimeCore5] BehaviorFilter error: {e}")

        except Exception as e:
            log5(f"[RuntimeCore5] COLNIK error: {e}")

        workflow_input = {
            "intent": intent,
            "entity": entity,
            "args": args,
            "reasoning_output": reasoning_output
        }

        result = self.workflow.execute(workflow_input)
        return result

    def handle_input(self, text: str):
        return self.process({"input": text})

    def autosave_kg(self, filename: str = "autosave_kg.json"):
        try:
            from .kg_export_import_5 import KGExportImport5
            saver = KGExportImport5(self.kg)
            result = saver.export_to_file(filename)
            log5(
                f"[RuntimeCore5] AUTOSAVE completed → {filename} "
                f"(entities={result.get('entities')}, relations={result.get('relations')})"
            )
        except Exception as e:
            log5(f"[RuntimeCore5] AUTOSAVE ERROR: {e}")

    def shutdown(self):
        self.autosave_kg()
        SystemHooks5.on_shutdown(self)
        log5("[RuntimeCore5] Shutdown complete.")
