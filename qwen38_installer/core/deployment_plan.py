"""qwen38_installer.core.deployment_plan — DeploymentPlan et types associés.

Contrat de référence : ÉTAPE 4.2 §12.

------------------------------------------------------------------------
Règle de dépendance clarifiée (ARCHITECTURE_DECISION_5.1A, OPTION C)
------------------------------------------------------------------------
Le contrat ÉTAPE 4.2 §12 exige que `DeploymentPlan`/`PlanDecision`
référencent directement `HardwareProfile` (hardware/), `MemoryEstimate`
(memory/), `CompatibilityVerdict` (compatibility/) et `ExplanationTrace`
(diagnostics/). La tension initiale avec la règle d'indépendance de `core`
(ÉTAPE 5.1 §32) a été tranchée par `ARCHITECTURE_DECISION_5.1A.md` (OPTION C) :

    `core` PEUT dépendre des SCHÉMAS de données purs des domaines métier
    (classes Pydantic sans logique, ex. `hardware/profile.py`). `core` NE
    DOIT JAMAIS dépendre d'un MOTEUR métier (`*/engine.py`, `*/detector.py`,
    `*/probes.py`, `*/manager.py`).

Retypage réalisé à l'ÉTAPE 5.3 (Hardware Detection), premier des quatre
modules bloquants à être implémenté : `hardware_snapshot` passe de `Any` à
`HardwareProfile`, en important exclusivement
`qwen38_installer.hardware.profile` (schéma pur) — jamais
`hardware.detector` ni `hardware.probes` (moteur, toujours interdit depuis
`core/`).

Deuxième retypage réalisé à l'ÉTAPE 5.4.3 (Décision 10,
`docs/handoffs/DECISIONS_5.4.2A.md` §14) : `PlanDecision.backend_verdict`
passe de `Any` à `CompatibilityVerdict`, en important exclusivement
`qwen38_installer.compatibility.types` (schéma pur) — jamais
`compatibility.engine` (moteur, toujours interdit depuis `core/`).
`DeploymentPlan`/`PlanDecision` ne construisent ni n'appellent
`CompatibilityEngine` : ce champ reçoit une valeur déjà calculée par
l'appelant (futur Decision Engine, ÉTAPE 5.6, hors périmètre ici).

Les deux autres champs PLACEHOLDER (`memory_estimate`, `explanation`)
restent `Any` jusqu'à l'implémentation de leurs modules respectifs (5.5
Memory, 5.12 Diagnostics) — voir ARCHITECTURE_DECISION_5.1A.md §13 (plan
de migration) pour l'ordre prévu.

Conséquence inchangée : les méthodes opérationnelles de `DeploymentPlan`
définies par ÉTAPE 4.2 §12 (`from_candidate`, `save`, `load`, `compare`,
`export`) NE SONT PAS implémentées ici — elles dépendent de
`StorageManager`, du résultat du Decision Engine (`scored`) et de
`Diagnostics`, tous hors périmètre de l'ÉTAPE 5.3 (règle absolue §45 du
brief 5.3 : ne pas sauter les couches). Seule la structure de données
(contrats Pydantic) est implémentée à ce stade, conformément à l'objectif
« contrats avant logique » (ÉTAPE 4.2 §37).
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

from qwen38_installer.compatibility.types import CompatibilityVerdict
from qwen38_installer.core.types import SchemaVersioned
from qwen38_installer.hardware.profile import HardwareProfile

T = TypeVar("T")


class DecisionField(BaseModel, Generic[T]):
    """Une valeur décidée, avec sa provenance (ÉTAPE 4.2 §12)."""

    value: T
    # "profile" | "auto" | "expert_override" (ÉTAPE 4.2 §12 — valeurs non
    # contraintes ici, cf. §23 du brief : ne pas ajouter de contrainte métier
    # non prévue).
    source: str


class PlanDecision(BaseModel):
    """Décision de configuration retenue pour un déploiement (ÉTAPE 4.2 §12).

    `backend_verdict` : `CompatibilityVerdict` (compatibility/), retypé
    ÉTAPE 5.4.3 (Décision 10). Voir avertissement en tête de module.
    """

    backend: DecisionField[str]
    backend_version_or_commit: DecisionField[str]
    # Retypé ÉTAPE 5.4.3 (Décision 10, DECISIONS_5.4.2A.md §14) : porte la
    # décision retenue (verdict final), pas la trace complète — voir
    # docstring de module pour la justification. Import
    # `compatibility.types` autorisé pour `core` : c'est un SCHÉMA pur
    # (ARCHITECTURE_DECISION_5.1A.md, OPTION C), jamais
    # `compatibility.engine` (moteur, toujours interdit depuis `core/`).
    backend_verdict: CompatibilityVerdict
    model_id: str
    model_revision: str | None = None
    quantization_id: DecisionField[str]
    context: DecisionField[int]
    kv_cache_dtype: DecisionField[str]
    mtp_enabled: DecisionField[bool]
    vision_enabled: DecisionField[bool]
    tensor_parallel: DecisionField[bool]
    gpu_indices: list[int]


class FallbackAttempt(BaseModel):
    """Une tentative de configuration ayant échoué, conservée dans l'historique (ÉTAPE 4.2 §12)."""

    attempted_plan_summary: str
    failure_reason: str
    timestamp: str


class DeploymentPlan(SchemaVersioned):
    """Plan de déploiement complet (ÉTAPE 4.2 §12).

    Champs PLACEHOLDER restants (`Any`) — voir avertissement en tête de
    module :

    - `memory_estimate` : sera `MemoryEstimate` (memory/, ÉTAPE 5.5).
    - `explanation` : sera `ExplanationTrace` (diagnostics/, ÉTAPE 5.12) —
      déjà noté comme référence différée dans le pseudo-code ÉTAPE 4.2 §12
      lui-même (`explanation: "ExplanationTrace"`, en forward reference).

    `hardware_snapshot` est retypé `HardwareProfile` (hardware/profile.py)
    depuis l'ÉTAPE 5.3 — voir avertissement en tête de module.

    Immutabilité : le contrat ÉTAPE 4.2 §12 ne déclare pas explicitement ce
    modèle `frozen`. L'ÉTAPE 5.1 §21 demande de ne pas inventer de stratégie
    différente de celle du brief (« le Fallback Engine doit créer un nouveau
    plan plutôt que modifier silencieusement l'historique ») : il s'agit d'une
    politique comportementale respectée par les futurs appelants
    (`FallbackEngine`, via `from_candidate`), pas d'une contrainte Pydantic
    `frozen=True` imposée ici — car aucun document ne la spécifie. Point
    laissé TBD, documenté dans `docs/PROJECT_STATE.md`.
    """

    plan_id: str
    created_at: str
    installer_version: str
    hardware_snapshot: HardwareProfile
    decision: PlanDecision
    memory_estimate: Any = Field(
        description="PLACEHOLDER — sera MemoryEstimate (memory/) à partir de l'ÉTAPE 5.2+."
    )
    explanation: Any = Field(
        description="PLACEHOLDER — sera ExplanationTrace (diagnostics/) à partir de l'ÉTAPE 5.2+."
    )
    ports: dict[str, list[int]]
    storage_paths: dict[str, str]
    # Jamais de secret — vérifié par Security avant save() (ÉTAPE 4.2 §12), hors périmètre 5.1
    environment_variables: dict[str, str]
    validation_plan: list[str]  # niveaux 0-7 à exécuter (ÉTAPE 4.2 §19)
    benchmark_plan: dict[str, Any] | None = None
    fallback_history: list[FallbackAttempt] = Field(default_factory=list)

    # Les opérations `from_candidate`, `save`, `load`, `compare`, `export`
    # (ÉTAPE 4.2 §12) NE SONT PAS implémentées ici — voir avertissement en
    # tête de module. `inspect()`/`replay()` restent, comme prévu par ÉTAPE
    # 4.2 §12, des opérations orchestrées par `cli/`, jamais des méthodes de
    # cette classe.
