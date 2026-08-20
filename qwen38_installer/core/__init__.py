"""qwen38_installer.core — socle de types et contrats du projet (ÉTAPE 5.1).

API publique exposée par ce package : les types/erreurs/événements/state
machine/DeploymentPlan implémentés en ÉTAPE 5.1. Rien d'autre n'est
réexporté automatiquement (ÉTAPE 5.1 §34).
"""

from qwen38_installer.core.deployment_plan import (
    DecisionField,
    DeploymentPlan,
    FallbackAttempt,
    PlanDecision,
)
from qwen38_installer.core.errors import (
    BenchmarkError,
    CompatibilityError,
    ConfigurationError,
    DecisionError,
    DownloadError,
    HardwareError,
    IllegalTransitionError,
    InstallerError,
    MemoryEngineError,
    ReplayError,
    RuntimeInstallError,
    SecurityError,
    StorageError,
    ValidationError,
)
from qwen38_installer.core.events import Event, EventBus, EventHandler
from qwen38_installer.core.state_machine import (
    TERMINAL_STATES,
    TRANSITIONS,
    DeploymentState,
    StateMachine,
)
from qwen38_installer.core.types import (
    Confidence,
    EvidenceLevel,
    SchemaVersioned,
    ValueWithConfidence,
)

__all__ = [
    # types
    "Confidence",
    "EvidenceLevel",
    "SchemaVersioned",
    "ValueWithConfidence",
    # errors
    "InstallerError",
    "HardwareError",
    "CompatibilityError",
    "DecisionError",
    "MemoryEngineError",
    "DownloadError",
    "StorageError",
    "RuntimeInstallError",
    "ConfigurationError",
    "ValidationError",
    "BenchmarkError",
    "SecurityError",
    "ReplayError",
    "IllegalTransitionError",
    # events
    "Event",
    "EventBus",
    "EventHandler",
    # state machine
    "DeploymentState",
    "TRANSITIONS",
    "TERMINAL_STATES",
    "StateMachine",
    # deployment plan
    "DecisionField",
    "PlanDecision",
    "FallbackAttempt",
    "DeploymentPlan",
]
