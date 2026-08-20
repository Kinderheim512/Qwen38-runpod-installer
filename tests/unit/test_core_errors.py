"""Tests de core/errors.py — hiérarchie InstallerError (ÉTAPE 4.2 §31).

Inclut aussi RegistryError, ajoutée en ÉTAPE 5.2 §20.
"""

import pytest
from qwen38_installer.core.errors import (
    BenchmarkError,
    CompatibilityError,
    ConfigurationError,
    DecisionError,
    DownloadError,
    HardwareError,
    IllegalTransitionError,
    InstallerError,
    MemoryEngineError,
    RegistryError,
    ReplayError,
    RuntimeInstallError,
    SecurityError,
    StorageError,
    ValidationError,
)

ALL_CATEGORIES = [
    HardwareError,
    RegistryError,
    CompatibilityError,
    DecisionError,
    MemoryEngineError,
    DownloadError,
    StorageError,
    RuntimeInstallError,
    ConfigurationError,
    ValidationError,
    BenchmarkError,
    SecurityError,
    ReplayError,
    IllegalTransitionError,
]


def test_all_categories_inherit_installer_error() -> None:
    for category in ALL_CATEGORIES:
        assert issubclass(category, InstallerError)


def test_installer_error_carries_the_five_fields() -> None:
    cause = ValueError("détail technique")
    err = InstallerError(
        "message humain",
        code="SOME_CODE",
        cause=cause,
        context={"key": "value"},
        recommended_action="faire X",
    )
    assert err.message == "message humain"
    assert err.code == "SOME_CODE"
    assert err.cause is cause
    assert err.context == {"key": "value"}
    assert err.recommended_action == "faire X"


def test_installer_error_defaults_context_to_empty_dict() -> None:
    err = InstallerError("m", code="C")
    assert err.context == {}
    assert err.cause is None
    assert err.recommended_action == ""


def test_installer_error_is_a_real_exception() -> None:
    with pytest.raises(HardwareError):
        raise HardwareError("GPU introuvable", code="NO_GPU")


def test_installer_error_str_uses_message() -> None:
    err = InstallerError("mon message", code="C")
    assert str(err) == "mon message"


def test_memory_engine_error_does_not_shadow_builtin_memory_error() -> None:
    """Vérifie explicitement le renommage justifié par ÉTAPE 4.2 §31."""
    assert MemoryEngineError is not MemoryError
    assert not issubclass(MemoryEngineError, MemoryError)


def test_runtime_install_error_does_not_shadow_builtin_runtime_error() -> None:
    assert RuntimeInstallError is not RuntimeError
    assert not issubclass(RuntimeInstallError, RuntimeError)


def test_categories_are_distinguishable_by_except() -> None:
    try:
        raise DownloadError("échec réseau", code="NETWORK")
    except HardwareError:
        pytest.fail("DownloadError ne doit pas être capturée comme HardwareError")
    except DownloadError as e:
        assert e.code == "NETWORK"


def test_to_dict_contains_expected_keys() -> None:
    err = StorageError("disque plein", code="DISK_FULL", context={"free_gb": 0})
    d = err.to_dict()
    assert d["error_type"] == "StorageError"
    assert d["code"] == "DISK_FULL"
    assert d["message"] == "disque plein"
    assert d["context"] == {"free_gb": 0}
    assert d["cause"] is None


def test_to_dict_represents_cause() -> None:
    cause = ValueError("bas niveau")
    err = InstallerError("m", code="C", cause=cause)
    assert "bas niveau" in err.to_dict()["cause"]


def test_illegal_transition_error_has_deterministic_code() -> None:
    err = IllegalTransitionError("transition refusée", current_state="INIT", target_state="SUCCESS")
    assert err.code == "ILLEGAL_TRANSITION"
    assert err.current_state == "INIT"
    assert err.target_state == "SUCCESS"
    assert err.context["current_state"] == "INIT"
    assert err.context["target_state"] == "SUCCESS"


def test_error_code_is_independent_of_message_text() -> None:
    """Le code ne doit jamais être dérivé du message humain (ÉTAPE 5.1 §13)."""
    err1 = ConfigurationError("Une erreur très verbeuse et détaillée.", code="CFG_INVALID")
    err2 = ConfigurationError("Un tout autre message.", code="CFG_INVALID")
    assert err1.code == err2.code == "CFG_INVALID"


def test_registry_error_integrates_into_installer_error_hierarchy() -> None:
    """RegistryError (ÉTAPE 5.2 §20) suit exactement les mêmes conventions que
    les 13 catégories de ÉTAPE 4.2 §31 : pas de deuxième hiérarchie."""
    assert issubclass(RegistryError, InstallerError)
    err = RegistryError("modèle introuvable", code="REGISTRY_NOT_FOUND", context={"id": "x"})
    assert err.code == "REGISTRY_NOT_FOUND"
    assert err.context == {"id": "x"}
    assert isinstance(err, InstallerError)
