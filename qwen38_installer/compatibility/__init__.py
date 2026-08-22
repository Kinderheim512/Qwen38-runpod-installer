"""qwen38_installer.compatibility — Compatibility Engine (ÉTAPE 4.2 §9, ÉTAPE 5.4).

Répond uniquement à « ce runtime, dans cette version/ce commit, supporte-t-il
les features requises par ce modèle ? » — ne juge jamais du hardware (GPU,
VRAM, CPU, RAM), de la quantization, ni du choix final de configuration
(appartiennent aux étapes futures : 5.5 Memory, 5.6 Decision — ÉTAPE 5.4.0
§5/§12, `docs/handoffs/PREP_5.4.md` §5/§12).

Dépendances autorisées : `core.types`, `pydantic`. Aucune dépendance vers
`registry`, `hardware`, `memory`, `decision`, `fallback`, `download`,
`runtime_manager`, `benchmark`, `diagnostics` (ÉTAPE 5.4.1).

Cette étape (5.4.1) n'expose que les schémas purs de
`compatibility/types.py` — `CompatibilityEngine` (le moteur) sera implémenté
et exposé ici en ÉTAPE 5.4.2.
"""

from __future__ import annotations

from qwen38_installer.compatibility.types import (
    CompatibilityEvidence,
    CompatibilityReason,
    CompatibilityResult,
    CompatibilityVerdict,
)

__all__ = [
    "CompatibilityEvidence",
    "CompatibilityReason",
    "CompatibilityResult",
    "CompatibilityVerdict",
]
