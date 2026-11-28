from runtime5.workflow_step_kg_set_5 import WorkflowStepKGSet5
from runtime5.workflow_step_kg_add_5 import WorkflowStepKGAdd5
from runtime5.workflow_step_kg_view_5 import WorkflowStepKGView5
from runtime5.workflow_step_kg_path_5 import WorkflowStepKGPath5
from runtime5.workflow_step_kg_query_5 import WorkflowStepKGQuery5
from runtime5.workflow_step_kg_remove_5 import WorkflowStepKGRemove5
from runtime5.workflow_step_kg_relate_5 import WorkflowStepKGRelate5
from runtime5.workflow_step_kg_relations_5 import WorkflowStepKGRelations5
from runtime5.workflow_step_kg_export_5 import WorkflowStepKGExport5
from runtime5.workflow_step_kg_import_5 import WorkflowStepKGImport5
from runtime5.workflow_step_kg_backup_5 import WorkflowStepKGBackup5
from runtime5.workflow_step_kg_restore_5 import WorkflowStepKGRestore5

# ⭐ NOVÉ KOMFORTNÉ PRÍKAZY
from runtime5.workflow_step_kg_unset_5 import WorkflowStepKGUnset5
from runtime5.workflow_step_kg_rename_5 import WorkflowStepKGRename5
from runtime5.workflow_step_kg_exists_5 import WorkflowStepKGExists5
from runtime5.workflow_step_kg_stats_5 import WorkflowStepKGStats5
from runtime5.workflow_step_kg_delete_5 import WorkflowStepKGDelete5

# ⭐ NOVÝ INFERENČNÝ KROK
from runtime5.workflow_steps.workflow_step_kg_infer_5 import WorkflowStepKGInfer5


class WorkflowRegistry5:
    def __init__(self, runtime):
        self.runtime = runtime

        self.steps = {
            # ⭐ CORE KG COMMANDS
            "KG_SET": WorkflowStepKGSet5,
            "KG_ADD": WorkflowStepKGAdd5,
            "KG_VIEW": WorkflowStepKGView5,
            "KG_PATH": WorkflowStepKGPath5,
            "KG_QUERY": WorkflowStepKGQuery5,
            "KG_REMOVE": WorkflowStepKGRemove5,
            "KG_RELATE": WorkflowStepKGRelate5,
            "KG_RELATIONS": WorkflowStepKGRelations5,
            "KG_EXPORT": WorkflowStepKGExport5,
            "KG_IMPORT": WorkflowStepKGImport5,
            "KG_BACKUP": WorkflowStepKGBackup5,
            "KG_RESTORE": WorkflowStepKGRestore5,

            # ⭐ KOMFORTNÉ PRÍKAZY
            "KG_UNSET": WorkflowStepKGUnset5,
            "KG_RENAME": WorkflowStepKGRename5,
            "KG_EXISTS": WorkflowStepKGExists5,
            "KG_STATS": WorkflowStepKGStats5,
            "KG_DELETE": WorkflowStepKGDelete5,

            # ⭐ NOVÝ INFER KROK
            "KG_INFER": WorkflowStepKGInfer5,
        }

    def get_step(self, action):
        return self.steps.get(action)
