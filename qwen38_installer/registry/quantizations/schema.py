"""qwen38_installer.registry.quantizations.schema — QuantizationDescriptor
(ÉTAPE 4.2 §7).

PLACEHOLDER ARCHITECTURAL — `gpu_architecture_required`
=========================================================
ÉTAPE 4.2 §7 type ce champ `Optional[GpuArchitectureFamily]`, une classe
définie dans `hardware/profile.py` (§5). Ce fichier n'existe pas encore et
ÉTAPE 5.2 §32 interdit explicitement de le créer prématurément
(« Ne pas créer hardware/profile.py ... simplement pour résoudre le
problème DeploymentPlan »). Même principe appliqué ici : le champ reste
`Any` (comme les 4 placeholders de `core/deployment_plan.py`, cf.
ARCHITECTURE_DECISION_5.1A.md) jusqu'à ce que `hardware/profile.py` soit
réellement implémenté (ÉTAPE 5.3+). Ce n'est PAS une nouvelle décision
architecturale : c'est une application directe du principe déjà tranché en
5.1A (« core »/schémas peuvent référencer des schémas d'un domaine dès que
ce domaine existe ; pas avant).

Dépendances : uniquement `core.types` (`SchemaVersioned`, `Confidence`) —
aucun autre sous-package métier (ÉTAPE 5.2 §21).
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from qwen38_installer.core.types import Confidence, SchemaVersioned


class QualityTier(str, Enum):
    """Palier de qualité déclaratif d'une quantization (ÉTAPE 4.2 §7).

    Purement informatif — le Registry ne calcule ni ne juge la qualité, il
    la porte telle que déclarée par la source (§7 du brief 5.2).
    """

    REFERENCE = "reference"
    HIGH = "high"
    GOOD = "good"
    DEGRADED = "degraded"


class SizeInfo(BaseModel):
    """Taille déclarative d'une quantization, avec sa provenance (ÉTAPE 4.2 §7)."""

    value_bytes: int | None = Field(
        description="Requis mais nullable (pas de défaut implicite, ÉTAPE 4.2 §7)."
    )
    confidence: Confidence
    source: str | None = None


class QuantizationDescriptor(SchemaVersioned):
    """Description déclarative d'un format de quantization (ÉTAPE 4.2 §7).

    AUCUN CHAMP PRIX — vérifié structurellement par un test golden
    (G-price-absent, ÉTAPE 4.2 §7) : le Registry ne porte jamais
    d'information tarifaire.
    """

    id: str = Field(description='ex. "Q4_K_M"')
    format: str = Field(description="gguf | safetensors-fp8 | safetensors-nvfp4 | safetensors-bf16")
    source_repository: str
    source_revision: str = Field(description='jamais "main"')
    conversion_date: str | None = Field(
        default=None, description="requis pour la règle GGUF post-fc0fe40 (ÉTAPE 4.2 §8 Security)"
    )
    size: SizeInfo
    backend_compatible: list[str]
    gpu_architecture_required: Any = Field(
        default=None,
        description=(
            "PLACEHOLDER — sera GpuArchitectureFamily (hardware/profile.py) "
            "dès que ce module existera (ÉTAPE 5.3+). Non retypé en ÉTAPE 5.2 "
            "(même principe que les 4 Any de core/deployment_plan.py, voir "
            "ARCHITECTURE_DECISION_5.1A.md)."
        ),
    )
    quality_tier: QualityTier
    known_issues: list[str] = Field(default_factory=list)
