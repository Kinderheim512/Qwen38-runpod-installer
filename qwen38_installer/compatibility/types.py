"""qwen38_installer.compatibility.types — types du Compatibility Engine.

Contrat de référence : ÉTAPE 4.2 §9 (« Compatibility Engine »), non modifié
par ÉTAPE 4.3 (aucune occurrence de `CompatibilityVerdict`/`CompatibilityResult`
dans le changelog 4.3 — vérifié par recherche exhaustive dans
etape4_3-correction-coherence.md, cf. `docs/handoffs/PREP_5.4.md` §2/§5).

------------------------------------------------------------------------
Module de schémas purs — AUCUNE dépendance vers un moteur métier
------------------------------------------------------------------------
Ce module ne définit QUE des contrats de données (Pydantic v2). Il n'importe
que `qwen38_installer.core.types` — aucune dépendance vers `registry.*`,
`hardware.*`, `decision`, `memory`, `download`, `runtime_manager`,
`benchmark`, `diagnostics` (ÉTAPE 5.4.1, même principe que
`hardware/profile.py` — ARCHITECTURE_DECISION_5.1A.md : les schémas purs
sont autorisés comme dépendances, jamais les moteurs métier).

`compatibility/engine.py` (le futur *moteur*, ÉTAPE 5.4.2) pourra importer
ce module librement. Ce module lui-même ne doit jamais importer en retour
`compatibility.engine` (pas de cycle).

------------------------------------------------------------------------
Périmètre STRICT (ÉTAPE 4.2 §9, PREP_5.4.md §5/§15 PREP-5.4-01)
------------------------------------------------------------------------
`CompatibilityEngine.check()` (ÉTAPE 5.4.2, hors périmètre de ce module)
vérifie EXCLUSIVEMENT la compatibilité runtime ↔ version/commit ↔ features
demandées, à partir de `RuntimeDescriptor` (registry) + `ModelDescriptor` +
une liste de features requises. Conformément à ce périmètre, AUCUN champ
lié à `HardwareProfile`, VRAM, architecture GPU, nombre de GPU, CPU, RAM,
CUDA (détection matérielle), `QuantizationDescriptor`, sélection de
backend, `MemoryEstimate` ou `DeploymentPlan` n'est introduit ici — ces
responsabilités appartiennent aux étapes futures (5.5 Memory, 5.6
Decision), pas à Compatibility (ÉTAPE 5.4.0 §5, PREP_5.4.md §5/§12).

------------------------------------------------------------------------
UNKNOWN est un verdict valide, pas une dégradation (ÉTAPE 4.2 §9)
------------------------------------------------------------------------
`CompatibilityVerdict` porte exactement 4 valeurs — il n'existe PAS de
5e valeur `INSUFFICIENT_EVIDENCE` distincte : `UNKNOWN` en tient lieu
(PREP_5.4.md §6). Ce module ne transforme rien : il ne fait que définir le
type ; c'est `compatibility/engine.py` (5.4.2, hors périmètre) qui décidera
quand produire `UNKNOWN` plutôt que `SUPPORTED`/`UNSUPPORTED`.

------------------------------------------------------------------------
Pas de deuxième système de confiance (ÉTAPE 5.4.1)
------------------------------------------------------------------------
`CompatibilityEvidence.evidence_level` réutilise directement
`core.types.EvidenceLevel` (6 valeurs déjà définies) — aucun
`CompatibilityConfidence`/`CompatibilityEvidenceLevel`/`CompatibilityUnknown`
n'est créé ici.

------------------------------------------------------------------------
ExplanationTrace : non formalisée ici (ÉTAPE 5.4.1, PREP_5.4.md §8)
------------------------------------------------------------------------
`ExplanationTrace` n'est un contrat formalisé nulle part dans ÉTAPE 4.2/4.3
(liste des points P11-P17 « recommandés mais non bloquants, non résolus »).
`CompatibilityResult.reasons` + `.evidence` suffisent au contrat §9 tel
qu'écrit — aucune trace d'explication supplémentaire n'est introduite ici.

------------------------------------------------------------------------
Aucun champ prix/coût (même principe que QuantizationDescriptor, ÉTAPE 4.2 §7)
------------------------------------------------------------------------
Comme pour `QuantizationDescriptor` (« AUCUN CHAMP PRIX »), aucun des types
ci-dessous ne porte de champ de coût/prix — vérifié structurellement par
`tests/golden/test_compatibility_non_responsibility.py`.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel

from qwen38_installer.core.types import EvidenceLevel


class CompatibilityVerdict(str, Enum):
    """Verdict de compatibilité runtime/version/features (ÉTAPE 4.2 §9).

    Exactement 4 valeurs — pas de 5e valeur `INSUFFICIENT_EVIDENCE` : c'est
    `UNKNOWN` qui représente ce cas (ÉTAPE 5.4.1, voir docstring de module).
    `UNKNOWN` n'est jamais transformé automatiquement en `UNSUPPORTED` ni en
    `SUPPORTED` par ce module — cette politique appartient au moteur
    (`compatibility/engine.py`, ÉTAPE 5.4.2, hors périmètre de ce fichier).
    """

    SUPPORTED = "SUPPORTED"
    SUPPORTED_UNVERIFIED = "SUPPORTED_UNVERIFIED"
    UNSUPPORTED = "UNSUPPORTED"
    UNKNOWN = "UNKNOWN"


class CompatibilityReason(BaseModel):
    """Une raison individuelle motivant un verdict (ÉTAPE 4.2 §9).

    `pass_name` identifie la passe de vérification à l'origine de cette
    raison — ex. `"version_min"` | `"broken_range"` | `"feature"` (valeurs
    d'exemple du pseudo-code §9, pas une énumération figée par le contrat :
    `pass_name` reste `str` libre, conformément au contrat exact).
    """

    pass_name: str
    detail: str


class CompatibilityEvidence(BaseModel):
    """Preuve associée à un `CompatibilityResult` (ÉTAPE 4.2 §9).

    Réutilise `core.types.EvidenceLevel` — aucun système de preuve
    parallèle n'est introduit ici (ÉTAPE 5.4.1, voir docstring de module).
    `missing` liste ce qui manquerait pour monter d'un niveau de preuve
    (ex. `["benchmark_reel"]`) — vide par défaut, jamais `None`.
    """

    evidence_level: EvidenceLevel
    source: str | None = None
    missing: list[str] = []


class CompatibilityResult(BaseModel):
    """Résultat complet d'une vérification de compatibilité (ÉTAPE 4.2 §9).

    `checked_at` est une chaîne ISO 8601 (horodatage de la vérification,
    produit par l'appelant — `compatibility/engine.py`, ÉTAPE 5.4.2, hors
    périmètre de ce module qui ne fait que porter le champ).
    """

    verdict: CompatibilityVerdict
    reasons: list[CompatibilityReason]
    evidence: CompatibilityEvidence
    checked_at: str
