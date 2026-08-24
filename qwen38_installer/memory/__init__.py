"""qwen38_installer.memory — Memory Engine (ÉTAPE 4.2 §10, ÉTAPE 5.5).

Estime la VRAM requise pour un déploiement, décomposée par composant
(`weights`, `kv_cache`, `gdn_state`, `vision_tower`, `mtp_head`,
`runtime_overhead`, `activations`). Ne compare jamais à la VRAM
disponible, ne rejette jamais une configuration (ADR-004) — ces
responsabilités appartiennent à `decision/` (ÉTAPE 5.6).

Dépendances autorisées : `core.types`, `core.errors`, `registry.*`
(schémas purs), `pydantic`. Aucune dépendance vers `hardware.*`,
`decision`, `compatibility`, `fallback`, `download`, `runtime_manager`,
`benchmark`, `diagnostics` (`docs/handoffs/DECISIONS_5.5.2A.md`
R-5.5-1/2/3/14).

`MemoryEngine.estimate()` est structurellement complet mais
numériquement incomplet à ce stade (ÉTAPE 5.5.2B) : les formules de
`weights`/`kv_cache`/`vision_tower`(True)/`mtp_head`(True) restent
`BLOCKED` (aucune formule mémoire devinée) — voir
`qwen38_installer.memory.engine` pour le détail.
"""

from __future__ import annotations

from qwen38_installer.memory.engine import MemoryEngine
from qwen38_installer.memory.types import (
    ComponentEstimate,
    MemoryEstimate,
    UnknownComponentPolicy,
    UnknownPolicyStatus,
)

__all__ = [
    "ComponentEstimate",
    "MemoryEngine",
    "MemoryEstimate",
    "UnknownComponentPolicy",
    "UnknownPolicyStatus",
]
