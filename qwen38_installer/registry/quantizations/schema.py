"""qwen38_installer.registry.quantizations.schema — QuantizationDescriptor
(ÉTAPE 4.2 §7).

RETYPAGE `gpu_architecture_required` (ÉTAPE 5.3)
=========================================================
ÉTAPE 4.2 §7 type ce champ `Optional[GpuArchitectureFamily]`, une classe
définie dans `hardware/profile.py` (§5). Ce fichier a été implémenté à
l'ÉTAPE 5.3 (schéma pur, sans dépendance vers un moteur) : le champ est donc
retypé de `Any` vers `GpuArchitectureFamily`, en n'important QUE le schéma
`qwen38_installer.hardware.profile.GpuArchitectureFamily` — jamais
`hardware.detector` ni `hardware.probes` (ÉTAPE 5.3 §23), conformément au
principe tranché par `ARCHITECTURE_DECISION_5.1A.md` (schémas de données
purs autorisés, moteurs métier toujours interdits).

Dépendances : `core.types` (`SchemaVersioned`, `Confidence`) et
`hardware.profile` (schéma pur uniquement) — aucun autre sous-package
métier (ÉTAPE 5.2 §21, étendu par ÉTAPE 5.3 §23/§24).
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from qwen38_installer.core.types import Confidence, SchemaVersioned
from qwen38_installer.hardware.profile import GpuArchitectureFamily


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
    gpu_architecture_required: GpuArchitectureFamily | None = Field(
        default=None,
        description=(
            "Famille architecturale GPU requise (hardware/profile.py, ÉTAPE 4.2 §7). "
            "None = aucune contrainte d'architecture déclarée (pas 'toute architecture "
            "acceptée' de façon implicite — absence d'information, ÉTAPE 5.3 §8)."
        ),
    )
    quality_tier: QualityTier
    known_issues: list[str] = Field(default_factory=list)
