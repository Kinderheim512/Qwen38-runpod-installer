"""qwen38_installer.core.state_machine — DeploymentState et transitions.

Contrat de référence : ÉTAPE 4.2 §13, corrigé par ÉTAPE 4.3 §4 (ajout de
`DOWNLOAD_RETRYING`, transitions de `DOWNLOADING` modifiées : `FALLBACK`
retiré, `FAILED` et `DOWNLOAD_RETRYING` ajoutés).

IMPORTANT — correction d'un décompte erroné hérité de l'ÉTAPE 5.0 : le
HANDOFF_5.0.md et le PROJECT_STATE.md antérieurs indiquaient « 18 états,
incluant DOWNLOAD_RETRYING ». En reproduisant fidèlement le contrat ÉTAPE 4.2
§13 (18 états) + l'ajout ÉTAPE 4.3 §4 (`DOWNLOAD_RETRYING`), le total exact
est **19 états**. Ce module implémente les 19 états réels du contrat ; la
correction du décompte est répercutée dans `docs/PROJECT_STATE.md` et documentée
dans `docs/handoffs/HANDOFF_5.1.md` (aucune valeur n'a été inventée : c'est
une correction arithmétique d'un total déjà annoncé, pas une nouvelle
décision architecturale).

Cette State Machine décrit uniquement les transitions autorisées. Elle ne
réalise AUCUNE opération métier (téléchargement, décision, etc. — ÉTAPE 5.1
§16) : ces responsabilités appartiennent aux modules futurs (`download/`,
`decision/`, `fallback/`, ...).

`core` reste la couche la plus basse (ÉTAPE 5.1 §32) : ce module ne dépend
que de `core.errors` (même package).
"""

from __future__ import annotations

from enum import Enum

from qwen38_installer.core.errors import IllegalTransitionError


class DeploymentState(str, Enum):
    """19 états du cycle de vie d'un déploiement (ÉTAPE 4.2 §13 + ÉTAPE 4.3 §4)."""

    INIT = "INIT"
    HARDWARE_DETECTION = "HARDWARE_DETECTION"
    COMPATIBILITY_CHECK = "COMPATIBILITY_CHECK"
    DECISION = "DECISION"
    PLAN_CREATED = "PLAN_CREATED"
    STORAGE_CHECK = "STORAGE_CHECK"
    DOWNLOADING = "DOWNLOADING"
    # ÉTAPE 4.3 §4 — boucle interne bornée, jamais un FALLBACK.
    DOWNLOAD_RETRYING = "DOWNLOAD_RETRYING"
    DOWNLOADED = "DOWNLOADED"
    RUNTIME_INSTALLING = "RUNTIME_INSTALLING"
    RUNTIME_INSTALLED = "RUNTIME_INSTALLED"
    CONFIGURING = "CONFIGURING"
    STARTING = "STARTING"
    VALIDATING = "VALIDATING"
    BENCHMARKING = "BENCHMARKING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    FALLBACK = "FALLBACK"
    ABORTED = "ABORTED"


#: Transitions autorisées, telles que définies par ÉTAPE 4.2 §13 et corrigées
#: par ÉTAPE 4.3 §4. Aucune transition implicite : toute cible absente de
#: cette liste pour l'état courant est refusée par `StateMachine.transition`.
TRANSITIONS: dict[DeploymentState, list[DeploymentState]] = {
    DeploymentState.INIT: [DeploymentState.HARDWARE_DETECTION],
    DeploymentState.HARDWARE_DETECTION: [
        DeploymentState.COMPATIBILITY_CHECK,
        DeploymentState.FAILED,
    ],
    DeploymentState.COMPATIBILITY_CHECK: [DeploymentState.DECISION, DeploymentState.FAILED],
    # NO_VIABLE_CONFIGURATION → ABORTED (ÉTAPE 4.2 §13)
    DeploymentState.DECISION: [DeploymentState.PLAN_CREATED, DeploymentState.ABORTED],
    # --dry-run s'arrête ici (aucune transition suivante appelée) — ÉTAPE 4.2 §13
    DeploymentState.PLAN_CREATED: [DeploymentState.STORAGE_CHECK],
    # disque plein ou verrou déjà détenu = ABORT direct, pas FALLBACK (ÉTAPE 4.2 §13 / ÉTAPE 4.3 §3)
    DeploymentState.STORAGE_CHECK: [DeploymentState.DOWNLOADING, DeploymentState.ABORTED],
    # ÉTAPE 4.3 §4 : FALLBACK retiré, DOWNLOAD_RETRYING + FAILED ajoutés
    DeploymentState.DOWNLOADING: [
        DeploymentState.DOWNLOADED,
        DeploymentState.DOWNLOAD_RETRYING,
        DeploymentState.FAILED,
    ],
    # reprise après backoff, jamais depuis zéro (byte-range resume) — ÉTAPE 4.3 §4
    DeploymentState.DOWNLOAD_RETRYING: [DeploymentState.DOWNLOADING],
    DeploymentState.DOWNLOADED: [DeploymentState.RUNTIME_INSTALLING],
    DeploymentState.RUNTIME_INSTALLING: [
        DeploymentState.RUNTIME_INSTALLED,
        DeploymentState.FALLBACK,
    ],
    DeploymentState.RUNTIME_INSTALLED: [DeploymentState.CONFIGURING],
    DeploymentState.CONFIGURING: [DeploymentState.STARTING],
    DeploymentState.STARTING: [DeploymentState.VALIDATING, DeploymentState.FALLBACK],
    DeploymentState.VALIDATING: [
        DeploymentState.BENCHMARKING,
        DeploymentState.FALLBACK,
        DeploymentState.SUCCESS,
    ],
    DeploymentState.BENCHMARKING: [DeploymentState.SUCCESS],
    # re-décision bornée par max_fallback_attempts (hardware_defaults.yaml) — ÉTAPE 4.2 §13
    DeploymentState.FALLBACK: [DeploymentState.DECISION, DeploymentState.ABORTED],
    DeploymentState.SUCCESS: [],
    DeploymentState.ABORTED: [],
    DeploymentState.FAILED: [],
}

#: États terminaux : aucune transition n'est possible une fois atteints (ÉTAPE 4.2 §13).
TERMINAL_STATES: frozenset[DeploymentState] = frozenset(
    {DeploymentState.SUCCESS, DeploymentState.ABORTED, DeploymentState.FAILED}
)


class StateMachine:
    """Machine à états d'un déploiement. Décrit les transitions, ne les exécute pas."""

    def __init__(self, initial_state: DeploymentState = DeploymentState.INIT) -> None:
        self._current_state = initial_state
        self._history: list[DeploymentState] = [initial_state]

    @property
    def current_state(self) -> DeploymentState:
        return self._current_state

    @property
    def history(self) -> list[DeploymentState]:
        """Copie de l'historique des états traversés, dans l'ordre chronologique."""
        return list(self._history)

    def is_terminal(self, state: DeploymentState | None = None) -> bool:
        """`state` (ou l'état courant si omis) est-il un état terminal ?"""
        return (state if state is not None else self._current_state) in TERMINAL_STATES

    def can_transition(self, target: DeploymentState) -> bool:
        """La transition vers `target` est-elle autorisée depuis l'état courant ?"""
        return target in TRANSITIONS.get(self._current_state, [])

    def transition(self, target: DeploymentState) -> DeploymentState:
        """Transite vers `target` si autorisé, sinon lève `IllegalTransitionError`.

        Un état terminal ne peut jamais être quitté (ÉTAPE 5.1 §18)."""
        if self.is_terminal():
            raise IllegalTransitionError(
                f"état terminal atteint ({self._current_state.value}) : aucune transition possible",
                current_state=self._current_state.value,
                target_state=target.value,
            )
        if not self.can_transition(target):
            allowed = [s.value for s in TRANSITIONS.get(self._current_state, [])]
            raise IllegalTransitionError(
                f"transition refusée : {self._current_state.value} -> {target.value}",
                current_state=self._current_state.value,
                target_state=target.value,
                recommended_action=(
                    f"transitions autorisées depuis {self._current_state.value} : {allowed}"
                ),
            )
        self._current_state = target
        self._history.append(target)
        return self._current_state
