"""Tests de core/state_machine.py — DeploymentState et transitions
(ÉTAPE 4.2 §13, corrigé par ÉTAPE 4.3 §4).
"""

import pytest
from qwen38_installer.core.errors import IllegalTransitionError
from qwen38_installer.core.state_machine import (
    TERMINAL_STATES,
    TRANSITIONS,
    DeploymentState,
    StateMachine,
)


def test_deployment_state_has_19_states() -> None:
    """18 états ÉTAPE 4.2 §13 + DOWNLOAD_RETRYING ajouté par ÉTAPE 4.3 §4 = 19.

    Corrige le décompte erroné « 18 états, incluant DOWNLOAD_RETRYING » hérité
    de HANDOFF_5.0.md/PROJECT_STATE.md (voir docs/handoffs/HANDOFF_5.1.md)."""
    assert len(list(DeploymentState)) == 19


def test_download_retrying_state_is_present() -> None:
    assert DeploymentState.DOWNLOAD_RETRYING in DeploymentState


def test_all_states_have_a_transitions_entry() -> None:
    for state in DeploymentState:
        assert state in TRANSITIONS


# --- A. happy path ------------------------------------------------------------


def test_happy_path_init_to_success() -> None:
    sm = StateMachine()
    happy_path = [
        DeploymentState.HARDWARE_DETECTION,
        DeploymentState.COMPATIBILITY_CHECK,
        DeploymentState.DECISION,
        DeploymentState.PLAN_CREATED,
        DeploymentState.STORAGE_CHECK,
        DeploymentState.DOWNLOADING,
        DeploymentState.DOWNLOADED,
        DeploymentState.RUNTIME_INSTALLING,
        DeploymentState.RUNTIME_INSTALLED,
        DeploymentState.CONFIGURING,
        DeploymentState.STARTING,
        DeploymentState.VALIDATING,
        DeploymentState.SUCCESS,
    ]
    for target in happy_path:
        sm.transition(target)
    assert sm.current_state == DeploymentState.SUCCESS
    assert sm.is_terminal()


def test_happy_path_via_benchmarking() -> None:
    sm = StateMachine(initial_state=DeploymentState.VALIDATING)
    sm.transition(DeploymentState.BENCHMARKING)
    sm.transition(DeploymentState.SUCCESS)
    assert sm.current_state == DeploymentState.SUCCESS


# --- B. download retry (réseau) ------------------------------------------------


def test_download_retry_loop() -> None:
    sm = StateMachine(initial_state=DeploymentState.DOWNLOADING)
    sm.transition(DeploymentState.DOWNLOAD_RETRYING)
    sm.transition(DeploymentState.DOWNLOADING)
    assert sm.current_state == DeploymentState.DOWNLOADING
    assert DeploymentState.DOWNLOAD_RETRYING in sm.history


def test_download_retrying_can_only_return_to_downloading() -> None:
    assert TRANSITIONS[DeploymentState.DOWNLOAD_RETRYING] == [DeploymentState.DOWNLOADING]


# --- C. checksum failure : même mécanisme que le retry réseau (ÉTAPE 4.3 §4) ---


def test_checksum_failure_uses_download_retrying_not_fallback() -> None:
    """CHECKSUM_FAILURE est géré comme un DOWNLOAD_RETRYING interne — jamais
    par un FALLBACK (ÉTAPE 4.3 §4). DOWNLOADING ne doit plus jamais pouvoir
    transiter vers FALLBACK."""
    assert DeploymentState.FALLBACK not in TRANSITIONS[DeploymentState.DOWNLOADING]
    assert DeploymentState.DOWNLOAD_RETRYING in TRANSITIONS[DeploymentState.DOWNLOADING]
    assert DeploymentState.FAILED in TRANSITIONS[DeploymentState.DOWNLOADING]


def test_download_retries_exhausted_goes_to_failed_not_fallback() -> None:
    sm = StateMachine(initial_state=DeploymentState.DOWNLOADING)
    sm.transition(DeploymentState.FAILED)
    assert sm.current_state == DeploymentState.FAILED
    assert sm.is_terminal()


# --- D. fallback ---------------------------------------------------------------


def test_fallback_from_runtime_installing_returns_to_decision() -> None:
    sm = StateMachine(initial_state=DeploymentState.RUNTIME_INSTALLING)
    sm.transition(DeploymentState.FALLBACK)
    sm.transition(DeploymentState.DECISION)
    assert sm.current_state == DeploymentState.DECISION


def test_fallback_can_lead_to_aborted() -> None:
    sm = StateMachine(initial_state=DeploymentState.VALIDATING)
    sm.transition(DeploymentState.FALLBACK)
    sm.transition(DeploymentState.ABORTED)
    assert sm.current_state == DeploymentState.ABORTED
    assert sm.is_terminal()


# --- E. abort --------------------------------------------------------------------


def test_decision_no_viable_configuration_aborts() -> None:
    sm = StateMachine(initial_state=DeploymentState.DECISION)
    sm.transition(DeploymentState.ABORTED)
    assert sm.current_state == DeploymentState.ABORTED


def test_storage_check_disk_full_aborts_directly_not_fallback() -> None:
    """Disque plein = ABORT direct, jamais FALLBACK (ÉTAPE 4.2 §13)."""
    assert DeploymentState.FALLBACK not in TRANSITIONS[DeploymentState.STORAGE_CHECK]
    assert DeploymentState.ABORTED in TRANSITIONS[DeploymentState.STORAGE_CHECK]


# --- F. invalid transition ---------------------------------------------------------


def test_invalid_transition_raises_illegal_transition_error() -> None:
    sm = StateMachine()  # INIT
    with pytest.raises(IllegalTransitionError) as exc_info:
        sm.transition(DeploymentState.SUCCESS)
    assert exc_info.value.current_state == "INIT"
    assert exc_info.value.target_state == "SUCCESS"
    assert sm.current_state == DeploymentState.INIT  # état inchangé après refus


def test_can_transition_returns_false_for_invalid_target() -> None:
    sm = StateMachine()
    assert sm.can_transition(DeploymentState.SUCCESS) is False
    assert sm.can_transition(DeploymentState.HARDWARE_DETECTION) is True


# --- Terminal states -----------------------------------------------------------


@pytest.mark.parametrize("terminal_state", sorted(TERMINAL_STATES, key=lambda s: s.value))
def test_terminal_states_have_no_outgoing_transitions(terminal_state: DeploymentState) -> None:
    assert TRANSITIONS[terminal_state] == []


@pytest.mark.parametrize("terminal_state", sorted(TERMINAL_STATES, key=lambda s: s.value))
def test_terminal_state_rejects_any_further_transition(terminal_state: DeploymentState) -> None:
    sm = StateMachine(initial_state=terminal_state)
    assert sm.is_terminal()
    with pytest.raises(IllegalTransitionError):
        sm.transition(DeploymentState.INIT)


def test_exactly_three_terminal_states() -> None:
    assert (
        frozenset({DeploymentState.SUCCESS, DeploymentState.ABORTED, DeploymentState.FAILED})
        == TERMINAL_STATES
    )


def test_history_is_recorded_in_order() -> None:
    sm = StateMachine()
    sm.transition(DeploymentState.HARDWARE_DETECTION)
    sm.transition(DeploymentState.COMPATIBILITY_CHECK)
    assert sm.history == [
        DeploymentState.INIT,
        DeploymentState.HARDWARE_DETECTION,
        DeploymentState.COMPATIBILITY_CHECK,
    ]


def test_history_is_a_copy_not_a_live_reference() -> None:
    sm = StateMachine()
    history = sm.history
    history.append(DeploymentState.SUCCESS)  # ne doit pas affecter l'état interne
    assert sm.history == [DeploymentState.INIT]
