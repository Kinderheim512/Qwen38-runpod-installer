"""qwen38_installer.registry.quantizations — Quantization Registry (ÉTAPE 4.2 §7, ÉTAPE 5.2 §12)."""

from __future__ import annotations

from qwen38_installer.registry.quantizations.registry import QuantizationRegistry
from qwen38_installer.registry.quantizations.schema import (
    QualityTier,
    QuantizationDescriptor,
    SizeInfo,
)

__all__ = [
    "QualityTier",
    "QuantizationDescriptor",
    "QuantizationRegistry",
    "SizeInfo",
]
