# runtime5/workflow_step_registry_5.py
# Central registry for workflow steps in Runtime 5.x / 6.x

from runtime5.logging_5 import log5

# Core steps
from runtime5.workflow_steps_5 import WorkflowStepContinue5, EnvoyStepLevel1

# Compare
from runtime5.workflow_step_compare_5 import WorkflowCompareStep5

# KG Light
from runtime5.workflow_step_kg_light_5 import WorkflowStepKGLight5

# KG Add
from runtime5.workflow_step_kg_add_5 import WorkflowStepKGAdd5

# KG Remove
from runtime5.workflow_step_kg_remove_5 import WorkflowStepKGRemove5

# KG Relate
from runtime5.workflow_step_kg_relate_5 import WorkflowStepKGRelate5

# KG Relations
from runtime5.workflow_step_kg_relations_5 import WorkflowStepKGRelations5

# KG View
from runtime5.workflow_step_kg_view_5 import WorkflowStepKGView5

# KG Path
from runtime5.workflow_step_kg_path_5 import WorkflowStepKGPath5

# KG Query
from runtime5.workflow_step_kg_query_5 import WorkflowStepKGQuery5

# KG Export
from runtime5.workflow_step_kg_export_5 import WorkflowStepKGExport5

# KG Import
from runtime5.workflow_step_kg_import_5 import WorkflowStepKGImport5

# KG Backup
from runtime5.workflow_step_kg_backup_5 import WorkflowStepKGBackup5

# KG Restore
from runtime5.workflow_step_kg_restore_5 import WorkflowStepKGRestore5

# KG Set
from runtime5.workflow_step_kg_set_5 import WorkflowStepKGSet5

# ⭐⭐⭐ KG COMFORT COMMANDS ⭐⭐⭐
from runtime5.workflow_steps.kg_comfort.KG_GET_5 import WorkflowStepKGGet5
from runtime5.workflow_steps.kg_comfort.KG_UNSET_5 import WorkflowStepKGUnset5
from runtime5.workflow_steps.kg_comfort.KG_LIST_5 import WorkflowStepKGList5
from runtime5.workflow_steps.kg_comfort.KG_SEARCH_5 import WorkflowStepKGSearch5
from runtime5.workflow_steps.kg_comfort.KG_RENAME_5 import WorkflowStepKGRename5
from runtime5.workflow_steps.kg_comfort.KG_EXISTS_5 import WorkflowStepKGExists5
from runtime5.workflow_steps.kg_comfort.KG_STATS_5 import WorkflowStepKGStats5
from runtime5.workflow_steps.kg_comfort.KG_DELETE_5 import WorkflowStepKGDelete5
from runtime5.workflow_steps.kg_comfort.KG_MERGE_5 import WorkflowStepKGMerge5

# KG Attributes
from runtime5.workflow_step_kg_attributes_5 import WorkflowStepKGAttributes5

# REASON ORBITS
from runtime5.workflow_step_reason_orbits_5 import WorkflowStepReasonOrbits5

# REASON INFER
from runtime5.workflow_step_reason_infer_5 import WorkflowStepReasonInfer5

# ⭐⭐⭐ KG INFER ⭐⭐⭐
from runtime5.workflow_steps.workflow_step_kg_infer_5 import WorkflowStepKGInfer5

# KG EXPLAIN
from runtime5.workflow_steps.kg_explain_5 import WorkflowStepKGExplain5

# KG EXPLAIN_DEEP
from runtime5.workflow_steps.kg_explain_deep_5 import WorkflowStepKGExplainDeep5

# KG REMOVE_RELATION (bezpečný import s podporou oboch konvencií)
try:
    from runtime5.workflow_step_kg_remove_relation_5 import WorkflowStepKGRemoveRelation5 as StepKGRemoveRelation
except ImportError:
    from runtime5.workflow_step_kg_remove_relation_5 import KG_REMOVE_RELATION as StepKGRemoveRelation

# KG EXPLORE
from runtime5.workflow_step_kg_explore_5 import WorkflowStepKGExplore5

# REASON WHY
from runtime5.workflow_steps.workflow_step_reason_why_5 import WorkflowStepReasonWhy5

# SYSTEM ACTION (Doplnené pre riadenie módov Safe/Stranger/School)
try:
    from runtime5.workflow_step_system_action_5 import WorkflowStepSystemAction5
except ImportError:
    WorkflowStepSystemAction5 = None


class WorkflowStepRegistry5:
    """
    Central registry for workflow steps in Runtime 5.x
    """

    def __init__(self):
        self.steps = {}

    def register(self, name: str, step):
        if name in self.steps:
            return
        self.steps[name] = step
        log5(f"[WorkflowStepRegistry5] Registered step: {name}")

    def get_step(self, name: str):
        return self.steps.get(name)

    def init_defaults(self, runtime=None):
        """
        Register core workflow steps with runtime injection.
        """

        # Default fallback
        self.register("WORKFLOW_CONTINUE", WorkflowStepContinue5())

        # Envoy L1 (odovzdanie runtime pre priamy prístup ku grafu)
        self.register("ENVOY_LEVEL1", EnvoyStepLevel1())

        # Compare
        self.register("COMPARE", WorkflowCompareStep5(runtime))

        # KG Light
        self.register("KG_LIGHT", WorkflowStepKGLight5(runtime))

        # KG Add
        self.register("KG_ADD", WorkflowStepKGAdd5(runtime))

        # KG Remove
        self.register("KG_REMOVE", WorkflowStepKGRemove5(runtime))

        # KG Relate
        self.register("KG_RELATE", WorkflowStepKGRelate5(runtime))

        # KG Relations
        self.register("KG_RELATIONS", WorkflowStepKGRelations5(runtime))

        # KG View
        self.register("KG_VIEW", WorkflowStepKGView5(runtime))

        # KG Path
        self.register("KG_PATH", WorkflowStepKGPath5(runtime))

        # KG Query
        self.register("KG_QUERY", WorkflowStepKGQuery5(runtime))

        # KG Export
        self.register("KG_EXPORT", WorkflowStepKGExport5(runtime))

        # KG Import
        self.register("KG_IMPORT", WorkflowStepKGImport5(runtime))

        # KG Backup
        self.register("KG_BACKUP", WorkflowStepKGBackup5(runtime))

        # KG Restore
        self.register("KG_RESTORE", WorkflowStepKGRestore5(runtime))

        # KG Set
        self.register("KG_SET", WorkflowStepKGSet5(runtime))

        # ⭐⭐⭐ KG COMFORT COMMANDS ⭐⭐⭐
        self.register("KG_GET", WorkflowStepKGGet5(runtime))
        self.register("KG_UNSET", WorkflowStepKGUnset5(runtime))
        self.register("KG_LIST", WorkflowStepKGList5(runtime))
        self.register("KG_SEARCH", WorkflowStepKGSearch5(runtime))
        self.register("KG_RENAME", WorkflowStepKGRename5(runtime))
        self.register("KG_EXISTS", WorkflowStepKGExists5(runtime))
        self.register("KG_STATS", WorkflowStepKGStats5(runtime))
        self.register("KG_DELETE", WorkflowStepKGDelete5(runtime))
        self.register("KG_MERGE", WorkflowStepKGMerge5(runtime))

        # KG Attributes
        self.register("KG_ATTRIBUTES", WorkflowStepKGAttributes5(runtime))

        # REASON ORBITS
        self.register("REASON_ORBITS", WorkflowStepReasonOrbits5(runtime))

        # REASON INFER
        self.register("REASON_INFER", WorkflowStepReasonInfer5(runtime))

        # ⭐⭐⭐ KG INFER ⭐⭐⭐
        self.register("KG_INFER", WorkflowStepKGInfer5(runtime))

        # KG EXPLAIN
        self.register("KG_EXPLAIN", WorkflowStepKGExplain5(runtime))

        # KG EXPLAIN_DEEP
        self.register("KG_EXPLAIN_DEEP", WorkflowStepKGExplainDeep5(runtime))

        # KG REMOVE_RELATION
        self.register("KG_REMOVE_RELATION", StepKGRemoveRelation(runtime))

        # KG EXPLORE
        self.register("KG_EXPLORE", WorkflowStepKGExplore5(runtime))

        # REASON WHY
        self.register("REASON_WHY", WorkflowStepReasonWhy5(runtime))

        # SYSTEM ACTION (Ak je dostupný)
        if WorkflowStepSystemAction5:
            self.register("SYSTEM_ACTION", WorkflowStepSystemAction5(runtime))

        log5("[WorkflowStepRegistry5] Default steps initialized")