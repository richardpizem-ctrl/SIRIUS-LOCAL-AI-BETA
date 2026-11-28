# workflow_engine_6.py
# SIRIUS LOCAL AI – Workflow Engine 6.x
# Čistý workflow engine pre KG príkazy verzie 6.x

# Import reálnych KG krokov z runtime6/kg_steps/
from kg_steps.KG_ADD_6 import execute as KG_ADD_6
from kg_steps.KG_SET_6 import execute as KG_SET_6
from kg_steps.KG_EXPORT_6 import execute as KG_EXPORT_6
from kg_steps.KG_RELATE_6 import execute as KG_RELATE_6   # ← NOVÝ IMPORT

# Import KnowledgeGraph6 backend
from knowledge_graph_6 import KnowledgeGraph6


class WorkflowEngine6:
    """
    Nový workflow engine pre SIRIUS 6.x.
    Prijíma štruktúru z KGCommandParser6 a vykonáva KG kroky.
    Úplne izolovaný od Runtime5.
    """

    def __init__(self, kg):
        # Registrácia workflow krokov (názov → funkcia)
        self.steps = {}
        self.kg = kg  # KnowledgeGraph6 backend

    def register_step(self, name, func):
        """
        Registruje workflow krok.
        Napr. register_step("KG_SET", KG_SET_6)
        """
        self.steps[name] = func

    def execute(self, parsed):
        """
        Vykoná workflow krok podľa parsera.
        parsed = {
            "intent": "kg.set",
            "workflow_step": "KG_SET",
            "entity": "tiger",
            "args": { "key": "farba", "value": "oranzova" }
        }
        """

        if parsed.get("status") == "error":
            return parsed  # parser error

        step_name = parsed.get("workflow_step")

        if step_name not in self.steps:
            return {
                "status": "error",
                "message": f"Workflow step '{step_name}' not implemented."
            }

        try:
            # Každý krok dostane parsed + KnowledgeGraph6 objekt
            return self.steps[step_name](parsed, self.kg)
        except Exception as e:
            return {
                "status": "error",
                "message": f"Workflow execution failed: {str(e)}"
            }


# ---------------------------------------------------------
# Registrácia krokov pri inicializácii WorkflowEngine6
# ---------------------------------------------------------

def create_workflow_engine_6():
    # vytvoríme KnowledgeGraph6 backend
    kg = KnowledgeGraph6()

    # vytvoríme WorkflowEngine6 s KG backendom
    engine = WorkflowEngine6(kg)

    # Reálne KG kroky z kg_steps/
    engine.register_step("KG_ADD", KG_ADD_6)
    engine.register_step("KG_SET", KG_SET_6)
    engine.register_step("KG_EXPORT", KG_EXPORT_6)
    engine.register_step("KG_RELATE", KG_RELATE_6)   # ← NOVÁ REGISTRÁCIA

    # ďalšie kroky doplníme neskôr
    return engine
