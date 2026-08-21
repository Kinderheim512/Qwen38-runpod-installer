"""qwen38_installer.hardware — détection matérielle (ÉTAPE 4.2 §5, ÉTAPE 5.3).

Répond uniquement à « quel hardware est présent ? » (ÉTAPE 5.3 §45) — ne
choisit ni modèle, ni quantization, ni runtime, ni VRAM nécessaire, ni
configuration optimale (appartient aux étapes futures : 5.4 Compatibility,
5.5 Memory, 5.6 Decision).

Dépendances autorisées : `core.errors`, `pydantic`, bibliothèque standard
(`subprocess`, encapsulé dans `probes.py`). Aucune dépendance vers
`registry`, `compatibility`, `memory`, `decision`, `fallback`, `download`,
`storage`, `runtime_manager` (ÉTAPE 5.3 §24).
"""

from __future__ import annotations

from qwen38_installer.hardware.detector import HardwareDetector
from qwen38_installer.hardware.profile import (
    GpuArchitectureFamily,
    GpuRaw,
    HardwareInterpreted,
    HardwareProfile,
    HardwareRaw,
    StorageMount,
    VramSafetyClass,
)

__all__ = [
    "GpuArchitectureFamily",
    "GpuRaw",
    "HardwareDetector",
    "HardwareInterpreted",
    "HardwareProfile",
    "HardwareRaw",
    "StorageMount",
    "VramSafetyClass",
]
