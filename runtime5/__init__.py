# runtime5/__init__.py

# Core runtime – používame iba RuntimeCore 5.x
from .runtime_core_5 import RuntimeCore

# Knowledge Graph subsystem
from .kg_core import KnowledgeGraph
from .kg_loader import KGLoader
from .kg_query import KGQuery
from .kg_reasoner import KGReasoner
from .kg_router import KGRouter
from .kg_store import KGStore

# Reasoning + Workflow
from .reasoning_engine_5 import ReasoningEngine5
from .re_chain_executor_5 import REChainExecutor5
from .workflow_engine_5 import WorkflowEngine5

# Workflow registry
from .workflow_step_registry_5 import WorkflowStepRegistry5

# System layer
from .system_agent_5 import SystemAgent5
from .system_hooks_5 import SystemHooks5

# Diagnostics
from .health_monitor_5 import HealthMonitor5
from .error_handler_5 import ErrorHandler5
from .logging_5 import log5


__all__ = [
    # Core
    "RuntimeCore",

    # KG subsystem
    "KnowledgeGraph",
    "KGLoader",
    "KGQuery",
    "KGReasoner",
    "KGRouter",
    "KGStore",

    # Reasoning + Workflow
    "ReasoningEngine5",
    "REChainExecutor5",
    "WorkflowEngine5",

    # Workflow registry
    "WorkflowStepRegistry5",

    # System layer
    "SystemAgent5",
    "SystemHooks5",

    # Diagnostics
    "HealthMonitor5",
    "ErrorHandler5",
    "log5",
]