"""Test golden — état actuel réel de `MemoryEngine.estimate()` (ÉTAPE 5.5.2B).

`docs/handoffs/DECISIONS_5.5.2A.md` R-5.5-11, « Conséquences sur les
tests » (résolution explicite de l'opérateur, prévaut sur la lecture
initiale de la Synthèse §4 qui semblait suggérer une exception) : « Test
golden explicite : vérifie qu'un appel à `estimate()` avec des données
réelles (via les registres/fixtures standard) produit toujours
`total_confidence=UNKNOWN` aujourd'hui (spec exécutable de l'état actuel) ».

Ce test est une SPEC EXÉCUTABLE, pas un test de comportement transitoire à
supprimer sans réflexion : il doit continuer à échouer volontairement si un
jour `_weights`/`_kv_cache`/`gdn_state` cessent de retourner
`Confidence.UNKNOWN` sans qu'une décision explicite en ait changé le
contrat (R-5.5-8/9, calibration ÉTAPE 2 du Gated DeltaNet).
"""

from __future__ import annotations

from qwen38_installer.core.types import Confidence
from qwen38_installer.memory.engine import MemoryEngine
from qwen38_installer.registry.hardware_defaults import HardwareDefaultsConfig
from qwen38_installer.registry.models.schema import (
    ContextSpec,
    LayerLayout,
    ModelCapabilities,
    ModelDescriptor,
)
from qwen38_installer.registry.quantizations.schema import (
    QualityTier,
    QuantizationDescriptor,
    SizeInfo,
)


def _standard_model() -> ModelDescriptor:
    """Fixture standard — pas les données réelles Qwen3.8-27B (le Registry
    de données concrètes n'appartient pas à cette étape, ÉTAPE 5.2 §10)."""
    return ModelDescriptor(
        schema_version="1.0.0",
        model_id="qwen38-27b-golden-fixture",
        revision=None,
        architecture="qwen3_5",
        parameter_count=27_000_000_000,
        is_dense=False,
        layers=LayerLayout(total=48, full_attention_interval=4),
        context=ContextSpec(native=262_144, extended_max=None),
        capabilities=ModelCapabilities(
            vision=False, video=False, mtp=False, tool_calling=True, reasoning=True
        ),
        vocab_size=151936,
        formats_available=["safetensors-bf16"],
        file_groups={},
        dependencies={},
        architecture_details=None,
    )


def _standard_quant() -> QuantizationDescriptor:
    return QuantizationDescriptor(
        schema_version="1.0.0",
        id="Q4_K_M",
        format="gguf",
        source_repository="golden/fixture",
        source_revision="0000000",
        conversion_date=None,
        size=SizeInfo(value_bytes=27_000_000_000, confidence=Confidence.ESTIMATED),
        backend_compatible=["llama.cpp"],
        gpu_architecture_required=None,
        quality_tier=QualityTier.GOOD,
        known_issues=[],
    )


def _standard_config() -> HardwareDefaultsConfig:
    return HardwareDefaultsConfig(
        schema_version="1.0.1",
        runtime_overhead_mib=1024,
        activations_mib=2048,
        safety_margin_percent=20,
        unknown_widening_multiplier=None,
        download_space_margin=1.2,
        max_fallback_attempts=3,
        download_max_retries=None,
        download_retry_backoff_base_s=None,
    )


def test_nominal_estimate_with_standard_fixtures_produces_unknown_total_today() -> None:
    """Appel réel, nominal, texte seul, tensor_parallel_degree=1 : produit
    aujourd'hui un `MemoryEstimate` valide avec `total_confidence=UNKNOWN`
    et `total_value_mib=None` — jamais une exception (R-5.5-11)."""
    engine = MemoryEngine(_standard_config())

    result = engine.estimate(
        model=_standard_model(),
        quant=_standard_quant(),
        context_tokens=8192,
        kv_dtype="fp16",
        mtp=False,
        vision=False,
        tensor_parallel_degree=1,
    )

    assert result.total_value_mib is None
    assert result.total_confidence == Confidence.UNKNOWN
    assert "gdn_state" in result.unknown_components
    assert "weights" in result.unknown_components
    assert "kv_cache" in result.unknown_components
