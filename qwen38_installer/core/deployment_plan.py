"""qwen38_installer.core.deployment_plan — DeploymentPlan et types associés.

Contrat de référence : ÉTAPE 4.2 §12.

------------------------------------------------------------------------
AVERTISSEMENT — résolution documentée d'une tension architecturale réelle
------------------------------------------------------------------------
Le contrat ÉTAPE 4.2 §12 exige que `DeploymentPlan`/`PlanDecision`
référencent directement `HardwareProfile` (hardware/), `MemoryEstimate`
(memory/), `CompatibilityVerdict` (compatibility/) et `ExplanationTrace`
(diagnostics/). Or l'ÉTAPE 5.1 (celle-ci) interdit explicitement d'implémenter
ces modules, ET interdit `core` de dépendre d'eux (§32 : « C'EST CRITIQUE »).
ÉTAPE 4.2 §37 confirme que ces schémas étaient en réalité prévus pour être
codés dans LA MÊME vague que `DeploymentPlan » (item 2 « Schemas »), ce qui
n'entre en tension qu'à cause du découpage 5.0/5.1/5.2 introduit après coup.

Cette tension est documentée intégralement dans
`docs/handoffs/ARCHITECTURE_ISSUE_5.1.md` (problème, options, recommandation).
Résolution retenue pour ne pas bloquer 5.1 (décision de tooling, PAS une
décision architecturale sur la forme finale de ces types) : les 4 champs
concernés sont typés `Any` avec un commentaire `# PLACEHOLDER` explicite,
plutôt que d'importer les vraies classes (interdit) ou d'inventer des
schémas de substitution qui préempteraient les modules futurs (également
interdit — ÉTAPE 5.1 §31). **Ces champs devront être retypés vers les
véritables classes dès que hardware/, memory/, compatibility/, diagnostics/
existeront (ÉTAPE 5.2+)** — voir ARCHITECTURE_ISSUE_5.1.md pour la todo
précise.

Conséquence : les méthodes opérationnelles de `DeploymentPlan` définies par
ÉTAPE 4.2 §12 (`from_candidate`, `save`, `load`, `compare`, `export`) NE SONT
PAS implémentées ici — elles dépendent de `StorageManager`, du résultat du
Decision Engine (`scored`) et de `Diagnostics`, tous hors périmètre de
l'ÉTAPE 5.1 (règle absolue §3/§45). Seule la structure de données (contrats
Pydantic) est implémentée à ce stade, conformément à l'objectif « contrats
avant logique » (ÉTAPE 4.2 §37).

`core` reste la couche la plus basse (ÉTAPE 5.1 §32) : ce module ne dépend
que de `core.types` (même package) et de la bibliothèque standard/Pydantic.
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

from qwen38_installer.core.types import SchemaVersioned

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

    `backend_verdict` : PLACEHOLDER `Any` — devrait être `CompatibilityVerdict`
    (compatibility/), non implémentable en ÉTAPE 5.1. Voir avertissement en
    tête de module et `docs/handoffs/ARCHITECTURE_ISSUE_5.1.md`.
    """

    backend: DecisionField[str]
    backend_version_or_commit: DecisionField[str]
    # noqa E501 — texte du PLACEHOLDER conservé tel quel (ÉTAPE 5.1), ne pas
    # modifier pendant l'ÉTAPE 5.2 (§33 du brief 5.2 : ne pas toucher aux 4
    # champs `Any`). Voir ARCHITECTURE_DECISION_5.1A.md pour le retypage futur.
    backend_verdict: Any = Field(
        description="PLACEHOLDER — sera CompatibilityVerdict (compatibility/) à partir de l'ÉTAPE 5.2+."  # noqa: E501
    )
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

    Champs PLACEHOLDER (`Any`) — voir avertissement en tête de module :

    - `hardware_snapshot` : sera `HardwareProfile` (hardware/).
    - `memory_estimate` : sera `MemoryEstimate` (memory/).
    - `explanation` : sera `ExplanationTrace` (diagnostics/) — déjà noté comme
      référence différée dans le pseudo-code ÉTAPE 4.2 §12 lui-même
      (`explanation: "ExplanationTrace"`, en forward reference).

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
    hardware_snapshot: Any = Field(
        description="PLACEHOLDER — sera HardwareProfile (hardware/) à partir de l'ÉTAPE 5.2+."
    )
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
