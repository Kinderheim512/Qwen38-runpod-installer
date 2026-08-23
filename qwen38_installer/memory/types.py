"""qwen38_installer.memory.types — types du Memory Engine.

Contrat de référence : ÉTAPE 4.2 §10 (« Memory Engine »), pour
`ComponentEstimate`/`MemoryEstimate`, **amendé par ÉTAPE 4.3 §1** pour
`UnknownComponentPolicy`/`UnknownPolicyStatus` (la version originale de
`UnknownComponentPolicy` en §10 ÉTAPE 4.2, avec `effective_required_mib: int`
non nullable, est **obsolète** — remplacée intégralement par la version
ÉTAPE 4.3 §1 reprise ici, qui distingue `CALIBRATED`/`UNKNOWN_POLICY_UNRESOLVED`
via `UnknownPolicyStatus`).

------------------------------------------------------------------------
Module de schémas purs — AUCUNE dépendance vers un moteur métier
------------------------------------------------------------------------
Ce module ne définit QUE des contrats de données (Pydantic v2). Il n'importe
que `qwen38_installer.core.types` — aucune dépendance vers `registry.*`,
`hardware.*`, `decision`, `compatibility`, `download`, `runtime_manager`,
`benchmark`, `diagnostics` (même principe que `compatibility/types.py`,
ÉTAPE 5.4.1 — ARCHITECTURE_DECISION_5.1A.md : les schémas purs sont autorisés
comme dépendances, jamais les moteurs métier).

`memory/engine.py` (le futur *moteur*, ÉTAPE 5.5.2B, hors périmètre de ce
module) pourra importer ce module librement. Ce module lui-même ne doit
jamais importer en retour `memory.engine` (pas de cycle).

------------------------------------------------------------------------
Périmètre STRICT (ÉTAPE 5.5.1, HANDOFF_5.5.0.md §16)
------------------------------------------------------------------------
Cette étape se limite aux TYPES. Aucun calcul mémoire, aucune formule
tensor-parallel, aucun comportement RAM, aucune fonction
`hardware_usable_vram()`, aucune logique de décision finale ou de sélection
de candidat n'est introduit ici — ces responsabilités appartiennent à
`memory/engine.py` (5.5.2B, calcul des composants) et `decision/engine.py`
(5.6, comparaison à la VRAM disponible, rejet), jamais à ce module.

Sept décisions restent explicitement **non tranchées** par ce module
(HANDOFF_5.5.0.md §14, R-5.5-1 à R-5.5-7) : usage réel de `HardwareProfile`
par le moteur, emplacement de `hardware_usable_vram()`, formule de
répartition tensor-parallel, usage exact de `MemoryEngineError`, cohérence
croisée `model.capabilities` vs paramètres `vision`/`mtp`, périmètre RAM.
Aucune de ces décisions n'affecte la forme des types ci-dessous, qui
reprennent le contrat littéral sans rien y ajouter.

------------------------------------------------------------------------
`UnknownComponentPolicy` : type défini ici, exécuté par `decision/` (ÉTAPE 4.3 §1)
------------------------------------------------------------------------
`UnknownComponentPolicy`/`UnknownPolicyStatus` sont **définis** dans le
domaine Memory (ce module) mais **construits et utilisés exclusivement par
`decision/engine.py`** (ÉTAPE 4.3 §1, littéral : « Le Decision Engine
construit désormais la politique via `.build(...)` »). `.build()` et
`.is_eligible()` sont repris ici tels que spécifiés par le contrat
ÉTAPE 4.3 §1 lui-même — ce sont des opérations structurelles pures sur des
valeurs déjà fournies par l'appelant (aucun accès à `HardwareProfile`, à la
configuration, ou à un registre : `vram_available_mib` est un paramètre
d'appel, jamais lu ni calculé ici). Même patron que `CompatibilityVerdict`
défini dans `compatibility/types.py` mais interprété par
`compatibility/engine.py` (ÉTAPE 5.4).

------------------------------------------------------------------------
`MemoryEngine` ne décide jamais d'un rejet (ADR-004, ÉTAPE 4.2 §10)
------------------------------------------------------------------------
Le Memory Engine (hors périmètre de ce module) ne fait que rapporter
l'incertitude (`total_confidence=UNKNOWN`) — il ne construit ni n'applique
lui-même `UnknownComponentPolicy`. Ce module ne fait que porter le contrat
de données ; aucune logique d'orchestration n'y est ajoutée.

------------------------------------------------------------------------
Pas de deuxième système de confiance
------------------------------------------------------------------------
`ComponentEstimate.confidence`/`MemoryEstimate.total_confidence` réutilisent
directement `core.types.Confidence` — même principe que
`compatibility.types.CompatibilityEvidence.evidence_level`, qui réutilise
`core.types.EvidenceLevel` plutôt que de créer un système parallèle.

------------------------------------------------------------------------
RAM système hors périmètre (R-5.5-7, HANDOFF_5.5.0.md §14)
------------------------------------------------------------------------
`MemoryEstimate` ne porte aucun champ lié à la RAM (CPU) — le contrat §10
ne liste que des composants VRAM (`weights`, `kv_cache`, `gdn_state`,
`vision_tower`, `mtp_head`, `runtime_overhead`, `activations`). Absence
délibérée, pas un TBD à combler (R-5.5-7 : « RESOLVED BY EXISTING
CONTRACT »).
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel

from qwen38_installer.core.types import Confidence


class ComponentEstimate(BaseModel):
    """Estimation VRAM d'un composant unique (ÉTAPE 4.2 §10).

    `value_mib` est `None` lorsque le composant est `Confidence.UNKNOWN`
    (ex. `gdn_state`, toujours construit ainsi tant que Gated DeltaNet n'est
    pas calibré — ÉTAPE 4.2 §10, littéral) — mais ce module ne valide pas
    structurellement cette cohérence : le contrat §10 ne prescrit aucune
    règle de validation croisée pour ce type précis (contrairement à
    `core.types.ValueWithConfidence`, qui porte sa propre règle explicite),
    et rien n'est inventé ici au-delà du contrat littéral.

    `source`/`formula_used`/`reason` sont optionnels, sans contrainte de
    valeurs (ÉTAPE 4.2 §10 : `formula_used` sert de point d'extension pour
    une mesure réelle via `BenchmarkDatabase.get_calibrated`, hors périmètre
    de ce module).
    """

    value_mib: int | None
    confidence: Confidence
    source: str | None = None
    formula_used: str | None = None
    reason: str | None = None


class MemoryEstimate(BaseModel):
    """Estimation mémoire complète, décomposée par composant (ÉTAPE 4.2 §10).

    `components` est un dictionnaire libre `dict[str, ComponentEstimate]` —
    le contrat §10 nomme sept clés attendues en pratique (`weights`,
    `kv_cache`, `gdn_state`, `vision_tower`, `mtp_head`, `runtime_overhead`,
    `activations`) mais ne les fige pas comme un schéma Pydantic à champs
    fixes ; ce module ne contraint donc pas les clés (aucune énumération de
    clés obligatoires n'est ajoutée, pour ne pas inventer une contrainte
    absente du contrat).

    `total_value_mib`/`total_confidence` : l'agrégation elle-même
    (`total_value_mib = None` si un composant requis est `UNKNOWN`,
    `total_confidence = MIN(confidence des composants)`) est une
    RESPONSABILITÉ DE `memory/engine.py` (5.5.2B) — ce type ne fait que
    porter le résultat déjà agrégé, il ne calcule rien lui-même.

    `safety_margin_applied_mib` : marge appliquée par le moteur, lue depuis
    `HardwareDefaultsConfig` (jamais un littéral) — valeur déjà calculée par
    l'appelant, portée telle quelle ici.
    """

    components: dict[str, ComponentEstimate]
    total_value_mib: int | None
    total_confidence: Confidence
    safety_margin_applied_mib: int
    unknown_components: list[str]
    assumptions: list[str]


class UnknownPolicyStatus(str, Enum):
    """Statut de calibration d'une `UnknownComponentPolicy` (ÉTAPE 4.3 §1).

    Remplace explicitement la version ÉTAPE 4.2 §10 originale de
    `UnknownComponentPolicy`, qui ne distinguait pas ces deux états et
    laissait `effective_required_mib: int` requis même quand
    `unknown_widening_multiplier is None` (bug confirmé par ÉTAPE 4.3 §1 :
    un appel à `is_eligible()` dans cet état aurait fait planter ou halluciné
    un calcul `1 + margin * None`).
    """

    CALIBRATED = "CALIBRATED"
    UNKNOWN_POLICY_UNRESOLVED = "UNKNOWN_POLICY_UNRESOLVED"


class UnknownComponentPolicy(BaseModel):
    """Politique explicite de traitement d'un `MemoryEstimate` dont
    `total_confidence == UNKNOWN` (ÉTAPE 4.3 §1, remplace intégralement la
    version ÉTAPE 4.2 §10).

    Ne produit jamais un chiffre pour le composant inconnu — seulement une
    règle d'éligibilité sur les composants CONNUS. `effective_required_mib`
    n'est calculé QUE si `unknown_widening_multiplier` est calibré ; sinon
    `status=UNKNOWN_POLICY_UNRESOLVED` et `effective_required_mib=None`
    (jamais `0`, jamais une valeur par défaut implicite).

    Construite exclusivement via `.build()` (jamais le constructeur Pydantic
    direct) par `decision/engine.py` — ce module ne l'instancie ni ne
    l'applique lui-même (ÉTAPE 4.3 §1, littéral : « Le Decision Engine
    construit désormais la politique via `.build(...)` »).
    """

    known_components_sum_mib: int
    base_safety_margin_percent: float
    unknown_widening_multiplier: float | None
    status: UnknownPolicyStatus
    effective_required_mib: int | None

    @classmethod
    def build(
        cls,
        known_components_sum_mib: int,
        base_safety_margin_percent: float,
        unknown_widening_multiplier: float | None,
    ) -> UnknownComponentPolicy:
        """Constructeur explicite (ÉTAPE 4.3 §1) — seul point d'entrée
        autorisé pour instancier cette classe, afin d'empêcher
        structurellement un `effective_required_mib` non défini ou inventé.
        """
        if unknown_widening_multiplier is None:
            return cls(
                known_components_sum_mib=known_components_sum_mib,
                base_safety_margin_percent=base_safety_margin_percent,
                unknown_widening_multiplier=None,
                status=UnknownPolicyStatus.UNKNOWN_POLICY_UNRESOLVED,
                effective_required_mib=None,
            )
        effective = int(
            known_components_sum_mib
            * (1 + (base_safety_margin_percent / 100) * unknown_widening_multiplier)
        )
        return cls(
            known_components_sum_mib=known_components_sum_mib,
            base_safety_margin_percent=base_safety_margin_percent,
            unknown_widening_multiplier=unknown_widening_multiplier,
            status=UnknownPolicyStatus.CALIBRATED,
            effective_required_mib=effective,
        )

    def is_eligible(self, vram_available_mib: int) -> bool:
        """`vram_available_mib` est un paramètre d'appel fourni par
        l'appelant (`decision/engine.py`, via `hardware_usable_vram()`,
        hors périmètre de ce module — R-5.5-3) — jamais lu depuis
        `HardwareProfile` ni calculé ici (ÉTAPE 4.3 §1, littéral).
        """
        if (
            self.status == UnknownPolicyStatus.UNKNOWN_POLICY_UNRESOLVED
            or self.effective_required_mib is None
        ):
            # ne jamais présumer une configuration sûre faute de calibration ;
            # la seconde condition est redondante avec la première par
            # construction (.build()), ajoutée uniquement pour la précision
            # de type statique (mypy) sans modifier le comportement du contrat.
            return False
        return vram_available_mib >= self.effective_required_mib
