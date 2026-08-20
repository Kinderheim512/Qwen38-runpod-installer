"""qwen38_installer.registry.runtimes — Runtime Registry (ÉTAPE 4.2 §8, ÉTAPE 5.2 §11)."""

from __future__ import annotations

from qwen38_installer.registry.runtimes.registry import RuntimeRegistry
from qwen38_installer.registry.runtimes.schema import (
    BrokenRange,
    InstallationMethod,
    RuntimeDescriptor,
    SupportedFeatures,
)

__all__ = [
    "BrokenRange",
    "InstallationMethod",
    "RuntimeDescriptor",
    "RuntimeRegistry",
    "SupportedFeatures",
]
