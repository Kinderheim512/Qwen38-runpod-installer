"""Tests unitaires — qwen38_installer.registry.runtimes (ÉTAPE 5.2 §11)."""

from __future__ import annotations

from pathlib import Path

import pytest
from qwen38_installer.core.errors import RegistryError
from qwen38_installer.core.types import Confidence
from qwen38_installer.registry.runtimes import (
    InstallationMethod,
    RuntimeDescriptor,
    RuntimeRegistry,
)


def test_runtime_registry_loads_valid_entries(runtimes_dir: Path) -> None:
    registry = RuntimeRegistry.load(runtimes_dir)
    assert len(registry) == 1
    assert "example-runtime" in registry


def test_get_runtime_returns_typed_descriptor(runtimes_dir: Path) -> None:
    registry = RuntimeRegistry.load(runtimes_dir)
    runtime = registry.get_runtime("example-runtime")
    assert isinstance(runtime, RuntimeDescriptor)
    assert runtime.installation_method == InstallationMethod.PIP_STABLE
    assert runtime.min_known_good_commit is None  # requis mais nullable
    assert runtime.supported_features.vision.confidence == Confidence.UNKNOWN
    assert runtime.supported_features.vision.value is None


def test_get_runtime_unknown_name_raises_registry_error(runtimes_dir: Path) -> None:
    registry = RuntimeRegistry.load(runtimes_dir)
    with pytest.raises(RegistryError) as exc_info:
        registry.get_runtime("does-not-exist")
    assert exc_info.value.code == "REGISTRY_NOT_FOUND"


def test_runtime_registry_lookup_key_is_name_not_invented_runtime_id(
    runtimes_dir: Path,
) -> None:
    """ÉTAPE 4.2 §8 ne définit pas de champ `runtime_id` — seul `name` existe.
    Le lookup ne doit pas inventer un identifiant supplémentaire."""
    registry = RuntimeRegistry.load(runtimes_dir)
    runtime = registry.get_runtime("example-runtime")
    assert not hasattr(runtime, "runtime_id")
