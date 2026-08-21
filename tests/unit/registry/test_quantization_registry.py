"""Tests unitaires — qwen38_installer.registry.quantizations (ÉTAPE 5.2 §12)."""

from __future__ import annotations

from pathlib import Path

import pytest
from qwen38_installer.core.errors import RegistryError
from qwen38_installer.hardware.profile import GpuArchitectureFamily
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


def test_gpu_architecture_required_defaults_to_none_when_absent_from_yaml(
    quantizations_dir: Path,
) -> None:
    """Absence d'information ≠ valeur arbitraire (ÉTAPE 5.3 §8) : le champ
    reste `None` quand la donnée YAML source ne le déclare pas, retypé
    `GpuArchitectureFamily | None` depuis l'ÉTAPE 5.3 (hardware/profile.py)."""
    registry = QuantizationRegistry.load(quantizations_dir)
    quant = registry.get_quantization("EXAMPLE_Q4")
    assert quant.gpu_architecture_required is None


def test_gpu_architecture_required_accepts_real_enum_value() -> None:
    """Vérifie le retypage réel (ÉTAPE 5.3 §23) : le champ accepte une vraie
    valeur `GpuArchitectureFamily`, plus seulement `Any`."""
    descriptor = QuantizationDescriptor(
        schema_version="1.0.0",
        id="EXAMPLE_Q4_AMPERE",
        format="gguf",
        source_repository="example/repo",
        source_revision="abcdef1",
        size={"value_bytes": 1_000_000, "confidence": "ESTIMATED"},
        backend_compatible=["example-runtime"],
        gpu_architecture_required=GpuArchitectureFamily.AMPERE,
        quality_tier=QualityTier.GOOD,
    )
    assert descriptor.gpu_architecture_required == GpuArchitectureFamily.AMPERE


def test_get_quantization_unknown_id_raises_registry_error(quantizations_dir: Path) -> None:
    registry = QuantizationRegistry.load(quantizations_dir)
    with pytest.raises(RegistryError) as exc_info:
        registry.get_quantization("DOES_NOT_EXIST")
    assert exc_info.value.code == "REGISTRY_NOT_FOUND"
