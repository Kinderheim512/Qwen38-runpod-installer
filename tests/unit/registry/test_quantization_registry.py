"""Tests unitaires — qwen38_installer.registry.quantizations (ÉTAPE 5.2 §12)."""

from __future__ import annotations

from pathlib import Path

import pytest
from qwen38_installer.core.errors import RegistryError
from qwen38_installer.registry.quantizations import (
    QualityTier,
    QuantizationDescriptor,
    QuantizationRegistry,
)


def test_quantization_registry_loads_valid_entries(quantizations_dir: Path) -> None:
    registry = QuantizationRegistry.load(quantizations_dir)
    assert len(registry) == 1
    assert "EXAMPLE_Q4" in registry


def test_get_quantization_returns_typed_descriptor(quantizations_dir: Path) -> None:
    registry = QuantizationRegistry.load(quantizations_dir)
    quant = registry.get_quantization("EXAMPLE_Q4")
    assert isinstance(quant, QuantizationDescriptor)
    assert quant.quality_tier == QualityTier.GOOD
    assert quant.known_issues == []  # défaut explicite (liste vide), pas None


def test_gpu_architecture_required_is_placeholder_none_by_default(
    quantizations_dir: Path,
) -> None:
    """Champ PLACEHOLDER (Any) tant que hardware/profile.py n'existe pas
    (voir ARCHITECTURE_DECISION_5.1A.md) — non retypé en ÉTAPE 5.2 (§32)."""
    registry = QuantizationRegistry.load(quantizations_dir)
    quant = registry.get_quantization("EXAMPLE_Q4")
    assert quant.gpu_architecture_required is None


def test_get_quantization_unknown_id_raises_registry_error(quantizations_dir: Path) -> None:
    registry = QuantizationRegistry.load(quantizations_dir)
    with pytest.raises(RegistryError) as exc_info:
        registry.get_quantization("DOES_NOT_EXIST")
    assert exc_info.value.code == "REGISTRY_NOT_FOUND"
