"""qwen38_installer.core.types — types partagés du projet.

Contrat de référence : ÉTAPE 4.2 §4 (« Core Types »), non modifié par ÉTAPE 4.3.

Ce module ne dépend d'aucun autre sous-package du projet (règle absolue ÉTAPE
5.1 §32 : `core` est la couche la plus basse).
"""

from __future__ import annotations

import re
from enum import Enum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")

_SCHEMA_VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")


class Confidence(str, Enum):
    """Niveau de connaissance/preuve associé à une valeur.

    Représente EXCLUSIVEMENT le niveau de preuve d'une donnée. Ne représente
    PAS une marge VRAM, une proximité mémoire, une qualité ou un risque — ces
    concepts sont représentés par des types distincts (ex. `MarginProximity`,
    hors périmètre de l'ÉTAPE 5.1 — voir ÉTAPE 4.2, changelog correction #3).
    """

    CONFIRMED = "CONFIRMED"  # dérivé d'une source officielle (config.json, doc officielle)
    ESTIMATED = "ESTIMATED"  # calcul théorique, non mesuré
    MEASURED = "MEASURED"  # issu d'un BenchmarkRecord réel unique
    VALIDATED = "VALIDATED"  # issu de la Calibration (≥N runs, promu)
    UNKNOWN = "UNKNOWN"  # aucune donnée exploitable


class EvidenceLevel(str, Enum):
    """Niveau de preuve d'une mesure de performance/benchmark (ÉTAPE 4.2 §4)."""

    THEORETICAL = "THEORETICAL"
    DOCUMENTED = "DOCUMENTED"
    COMMUNITY = "COMMUNITY"
    SINGLE_RUN = "SINGLE_RUN"
    MULTIPLE_RUNS = "MULTIPLE_RUNS"
    VALIDATED = "VALIDATED"


class ValueWithConfidence(BaseModel, Generic[T]):
    """Associe une valeur à son niveau de confiance et à sa provenance.

    Patron transversal répété dans `MemoryEstimate`, `CompatibilityResult`,
    `DeploymentPlan.decision.*` (ÉTAPE 4.2 §4) : chaque décision porte sa
    preuve.

    Règle absolue, appliquée par `model_post_init` (comme prescrit par le
    HANDOFF_5.0.md et l'ÉTAPE 4.2 §4) : si `confidence == Confidence.UNKNOWN`,
    alors `value` DOIT être `None`. Réciproquement, si `value is not None`,
    `confidence` ne peut jamais valoir `Confidence.UNKNOWN`. Aucune valeur par
    défaut implicite n'est substituée dans ce cas — une `ValueError` est levée.
    """

    value: T | None = None
    confidence: Confidence
    source: str | None = None
    reason: str | None = None

    def model_post_init(self, __context: Any) -> None:
        if self.confidence == Confidence.UNKNOWN and self.value is not None:
            raise ValueError(
                "Confidence.UNKNOWN impose value=None (règle absolue ÉTAPE 4.2 §4 : "
                "aucune incohérence silencieuse entre value et confidence n'est autorisée)"
            )


class SchemaVersioned(BaseModel):
    """Contrat de base pour tout modèle Pydantic persistant versionné (ÉTAPE 4.2 §4/§30).

    `schema_version` doit être un semver explicite ("MAJOR.MINOR.PATCH"), par
    exemple "1.0.0". Aucune migration, aucune vérification de compatibilité
    entre versions n'est implémentée ici (§11 du brief ÉTAPE 5.1 : ces
    fonctions appartiennent aux étapes futures — Replay/`check_plan_schema`,
    ÉTAPE 4.2 §28/§30).
    """

    schema_version: str = Field(
        pattern=_SCHEMA_VERSION_PATTERN.pattern,
        description='Version de schéma semver explicite, ex. "1.0.0".',
    )
