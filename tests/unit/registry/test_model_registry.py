"""Tests unitaires — qwen38_installer.registry.models (ÉTAPE 5.2 §9)."""

from __future__ import annotations

from pathlib import Path

import pytest
from qwen38_installer.core.errors import RegistryError
from qwen38_installer.registry.models import ModelDescriptor, ModelRegistry


def test_model_registry_loads_valid_entries(models_dir: Path) -> None:
    registry = ModelRegistry.load(models_dir)
    assert len(registry) == 1
    assert "example-org/example-model" in registry


def test_get_model_returns_typed_descriptor(models_dir: Path) -> None:
    registry = ModelRegistry.load(models_dir)
    model = registry.get_model("example-org/example-model")
    assert isinstance(model, ModelDescriptor)
    assert model.architecture == "example_arch"
    assert model.capabilities.tool_calling is True
    assert model.revision is None  # requis mais nullable — préservé tel quel


def test_get_model_unknown_id_raises_registry_error_not_none(models_dir: Path) -> None:
    registry = ModelRegistry.load(models_dir)
    with pytest.raises(RegistryError) as exc_info:
        registry.get_model("does/not-exist")
    assert exc_info.value.code == "REGISTRY_NOT_FOUND"


def test_model_registry_empty_directory(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    registry = ModelRegistry.load(empty)
    assert len(registry) == 0


def test_model_registry_is_iterable(models_dir: Path) -> None:
    registry = ModelRegistry.load(models_dir)
    models = list(registry)
    assert len(models) == 1
    assert all(isinstance(m, ModelDescriptor) for m in models)


def test_model_registry_internal_dict_not_exposed(models_dir: Path) -> None:
    """§19 — pas d'API publique permettant de modifier les entrées après coup."""
    registry = ModelRegistry.load(models_dir)
    assert not hasattr(registry, "entries")
    assert not hasattr(registry, "models")
