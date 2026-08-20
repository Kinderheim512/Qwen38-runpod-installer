"""Fixtures partagées pour les tests unitaires du Registry (ÉTAPE 5.2).

Toutes les données ci-dessous sont des données synthétiques de test
(§23/§31 du brief ÉTAPE 5.2) : identifiants `example-*`, jamais des données
réelles de production (pas de Qwen3.8-27B, pas de llama.cpp/vllm/sglang, pas
d'URL Hugging Face). Aucun accès réseau.
"""

from __future__ import annotations

from pathlib import Path

import pytest

VALID_MODEL_YAML = """\
schema_version: "1.0.0"
model_id: "example-org/example-model"
revision: null
architecture: "example_arch"
parameter_count: 1000000
is_dense: true
layers:
  total: 10
  full_attention_interval: 2
context:
  native: 4096
capabilities:
  vision: false
  video: false
  mtp: false
  tool_calling: true
  reasoning: false
vocab_size: 32000
formats_available: ["safetensors"]
file_groups:
  weights:
    required_for: ["base"]
    files: ["*.safetensors"]
dependencies:
  transformers_min: "4.0.0"
"""

VALID_RUNTIME_YAML = """\
schema_version: "1.0.0"
name: "example-runtime"
stable_versions: []
min_known_good_commit: null
min_version: "1.0.0"
known_broken_ranges: []
supported_architectures: ["example_arch"]
supported_features:
  vision:
    value: null
    confidence: "UNKNOWN"
  mtp:
    value: null
    confidence: "UNKNOWN"
  kv_cache_quant: ["bf16"]
  tensor_parallel:
    value: true
    confidence: "CONFIRMED"
  flash_attention:
    value: true
    confidence: "CONFIRMED"
cuda_requirements: {}
installation_method: "pip_stable"
health_check_method: "validation.health_check.example"
benchmark_method: "benchmark.example"
"""

VALID_QUANTIZATION_YAML = """\
schema_version: "1.0.0"
id: "EXAMPLE_Q4"
format: "gguf"
source_repository: "example/repo"
source_revision: "abcdef1"
size:
  value_bytes: 1000000
  confidence: "ESTIMATED"
backend_compatible: ["example-runtime"]
quality_tier: "good"
"""


@pytest.fixture
def models_dir(tmp_path: Path) -> Path:
    d = tmp_path / "models" / "data"
    d.mkdir(parents=True)
    (d / "example-model.yaml").write_text(VALID_MODEL_YAML, encoding="utf-8")
    return d


@pytest.fixture
def runtimes_dir(tmp_path: Path) -> Path:
    d = tmp_path / "runtimes" / "data"
    d.mkdir(parents=True)
    (d / "example-runtime.yaml").write_text(VALID_RUNTIME_YAML, encoding="utf-8")
    return d


@pytest.fixture
def quantizations_dir(tmp_path: Path) -> Path:
    d = tmp_path / "quantizations" / "data"
    d.mkdir(parents=True)
    (d / "example-q4.yaml").write_text(VALID_QUANTIZATION_YAML, encoding="utf-8")
    return d
