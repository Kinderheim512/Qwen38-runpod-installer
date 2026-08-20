"""qwen38_installer.registry.runtimes.schema — RuntimeDescriptor (ÉTAPE 4.2 §8).

Aucune donnée réelle de production (llama.cpp/vllm/sglang) n'est instanciée
ici (§10/§23 du brief ÉTAPE 5.2 : le Registry reste générique).

Dépendances : uniquement `core.types` (`SchemaVersioned`, `ValueWithConfidence`)
— aucun autre sous-package métier (ÉTAPE 5.2 §21).
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from qwen38_installer.core.types import SchemaVersioned, ValueWithConfidence


class BrokenRange(BaseModel):
    """Plage de commits connue comme défectueuse pour un runtime (ÉTAPE 4.2 §8)."""

    start_commit: str
    end_commit: str
    reason: str
    source: str


class SupportedFeatures(BaseModel):
    """Fonctionnalités supportées par un runtime, chacune avec sa preuve (ÉTAPE 4.2 §8).

    Chaque capacité booléenne porte sa `Confidence` via `ValueWithConfidence`
    plutôt qu'un simple `bool` — cohérent avec le patron transversal de
    `core.types` (ÉTAPE 4.2 §4) : le Registry ne prétend jamais à une
    certitude qu'il ne peut pas justifier.
    """

    vision: ValueWithConfidence[bool]
    mtp: ValueWithConfidence[bool]
    kv_cache_quant: list[str] = Field(description='dtypes supportés, ex. ["bf16","fp8","q4_0"]')
    tensor_parallel: ValueWithConfidence[bool]
    flash_attention: ValueWithConfidence[bool]


class InstallationMethod(str, Enum):
    """Méthode d'installation d'un runtime (ÉTAPE 4.2 §8).

    Purement descriptif — le Registry ne déclenche jamais l'installation
    lui-même (§11 du brief 5.2 : « Le Registry ne doit PAS installer le
    runtime »).
    """

    PIP_STABLE = "pip_stable"
    COMPILE_FROM_COMMIT = "compile_from_commit"
    PREBUILT_BINARY = "prebuilt_binary"


class RuntimeDescriptor(SchemaVersioned):
    """Description déclarative d'un runtime d'inférence (ÉTAPE 4.2 §8)."""

    name: str = Field(description="llama.cpp | vllm | sglang")
    stable_versions: list[dict] = Field(description="[{version, release_date, url}]")
    min_known_good_commit: str | None = Field(
        description='Requis mais nullable. ex. llama.cpp : "fc0fe40" [CONFIRMÉ].'
    )
    min_version: str | None = Field(
        description='Requis mais nullable. ex. vllm : "0.27.1" [CONFIRMÉ, sous réserve §8 ÉTAPE 2].'
    )
    known_broken_ranges: list[BrokenRange]
    supported_architectures: list[str]
    supported_features: SupportedFeatures
    cuda_requirements: dict[str, str]
    installation_method: InstallationMethod
    health_check_method: str = Field(
        description="référence symbolique vers validation/health_check.py"
    )
    benchmark_method: str
