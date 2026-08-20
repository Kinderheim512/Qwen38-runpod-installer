"""Tests unitaires — qwen38_installer.registry.hardware_defaults (ÉTAPE 5.2 §13, §28)."""

from __future__ import annotations

from pathlib import Path

import pytest
from qwen38_installer.core.errors import RegistryError
from qwen38_installer.registry.hardware_defaults import (
    DEFAULT_HARDWARE_DEFAULTS_PATH,
    HardwareDefaultsConfig,
    load_hardware_defaults,
)


def test_default_path_points_to_the_real_file_shipped_since_5_0() -> None:
    assert DEFAULT_HARDWARE_DEFAULTS_PATH.name == "hardware_defaults.yaml"
    assert DEFAULT_HARDWARE_DEFAULTS_PATH.is_file()


def test_load_hardware_defaults_from_default_path() -> None:
    config = load_hardware_defaults()
    assert isinstance(config, HardwareDefaultsConfig)
    assert config.schema_version == "1.0.1"


def test_load_hardware_defaults_known_values_unchanged() -> None:
    """Valeurs reprises telles quelles d'ÉTAPE 4.2 §10 / ÉTAPE 4.3 §4 — le
    Registry ne les modifie jamais."""
    config = load_hardware_defaults()
    assert config.runtime_overhead_mib == 1024
    assert config.activations_mib == 2048
    assert config.safety_margin_percent == 10
    assert config.download_space_margin == 1.10
    assert config.max_fallback_attempts == 5


def test_load_hardware_defaults_tbd_fields_stay_none_not_zero_or_false() -> None:
    """§13/§28 — ne jamais transformer `null` en `0` ou `false`."""
    config = load_hardware_defaults()
    assert config.unknown_widening_multiplier is None
    assert config.download_max_retries is None
    assert config.download_retry_backoff_base_s is None
    # Explicitement PAS falsy-mais-typé (0, 0.0, False) — vraiment `None`.
    for value in (
        config.unknown_widening_multiplier,
        config.download_max_retries,
        config.download_retry_backoff_base_s,
    ):
        assert value is None
        assert value != 0
        assert value is not False


def test_load_hardware_defaults_missing_file_raises_registry_error(tmp_path: Path) -> None:
    with pytest.raises(RegistryError) as exc_info:
        load_hardware_defaults(tmp_path / "absent.yaml")
    assert exc_info.value.code == "REGISTRY_NOT_FOUND"


def test_load_hardware_defaults_rejects_unknown_extra_field(tmp_path: Path) -> None:
    """Une valeur mal formée (champ requis manquant) doit produire une erreur
    explicite, jamais être acceptée silencieusement (§8 du brief 5.2)."""
    p = tmp_path / "incomplete.yaml"
    p.write_text('schema_version: "1.0.0"\nruntime_overhead_mib: 1024\n', encoding="utf-8")
    with pytest.raises(RegistryError) as exc_info:
        load_hardware_defaults(p)
    assert exc_info.value.code == "REGISTRY_SCHEMA_ERROR"
