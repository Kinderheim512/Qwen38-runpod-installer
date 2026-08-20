"""qwen38_installer.registry — source de vérité déclarative et versionnée.

Contrat de référence : ÉTAPE 4.2 §2 (arborescence), §6/§7/§8 (schémas),
§10 (hardware_defaults.yaml) ; ÉTAPE 5.2 (implémentation).

Le Registry DÉCRIT, il ne DÉCIDE jamais (§7 du brief 5.2) : aucune détection
hardware, aucun calcul de compatibilité/mémoire, aucune sélection
automatique, aucun téléchargement, aucune installation de runtime.

Dépendances autorisées (§21) : `core.types`, `core.errors`, Pydantic,
PyYAML. Dépendances interdites : `hardware.detector`, `compatibility.engine`,
`memory.engine`, `decision.engine`, `fallback`, `download`, `runtime_manager`.
"""

from __future__ import annotations

from qwen38_installer.registry.hardware_defaults import (
    DEFAULT_HARDWARE_DEFAULTS_PATH,
    HardwareDefaultsConfig,
    load_hardware_defaults,
)
from qwen38_installer.registry.loader import (
    load_and_validate_entry,
    load_registry_directory,
    load_yaml_file,
)
from qwen38_installer.registry.models import ModelDescriptor, ModelRegistry
from qwen38_installer.registry.quantizations import QuantizationDescriptor, QuantizationRegistry
from qwen38_installer.registry.runtimes import RuntimeDescriptor, RuntimeRegistry

__all__ = [
    "DEFAULT_HARDWARE_DEFAULTS_PATH",
    "HardwareDefaultsConfig",
    "ModelDescriptor",
    "ModelRegistry",
    "QuantizationDescriptor",
    "QuantizationRegistry",
    "RuntimeDescriptor",
    "RuntimeRegistry",
    "load_and_validate_entry",
    "load_hardware_defaults",
    "load_registry_directory",
    "load_yaml_file",
]
