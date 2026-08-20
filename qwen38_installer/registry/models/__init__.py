"""qwen38_installer.registry.models — Model Registry (ÉTAPE 4.2 §6, ÉTAPE 5.2 §9)."""

from __future__ import annotations

from qwen38_installer.registry.models.registry import ModelRegistry
from qwen38_installer.registry.models.schema import (
    ContextSpec,
    FileGroup,
    LayerLayout,
    ModelCapabilities,
    ModelDescriptor,
)

__all__ = [
    "ContextSpec",
    "FileGroup",
    "LayerLayout",
    "ModelCapabilities",
    "ModelDescriptor",
    "ModelRegistry",
]
