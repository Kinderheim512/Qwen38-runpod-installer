"""Tests unitaires — qwen38_installer.memory.engine (ÉTAPE 5.5.2B).

Tous les tests sont offline : aucune dépendance à un Registry réel, un
hardware réel, Internet, CUDA. Uniquement des instances Pydantic construites
en mémoire (même principe que `tests/unit/compatibility/test_engine.py`,
ÉTAPE 5.4.2B).

Couvre la matrice de la mission 5.5.2B §15 et les décisions LOCKED de
`docs/handoffs/DECISIONS_5.5.2A.md` (R-5.5-4/5/6/11/12/15). Les formules
BLOCKED (`_weights`, `_kv_cache`, `_vision(True)`, `_mtp(True)`) sont
testées pour leur comportement de stub : elles retournent
`ComponentEstimate(value_mib=None, confidence=Confidence.UNKNOWN)`, jamais
pour une valeur numérique concrète (R-5.5-8/9/10 : aucun test de valeur MiB
tant que ces formules restent BLOCKED) — résolution explicite de
l'opérateur : « formule numérique inconnue » != « estimate() impossible à
exécuter » pour le chemin nominal.
"""

from __future__ import annotations

import pytest
from qwen38_installer.core.errors import MemoryEngineError
from qwen38_installer.core.types import Confidence
from qwen38_installer.memory.engine import MemoryEngine
from qwen38_installer.memory.types import ComponentEstimate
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

# ---------------------------------------------------------------------------
# Fixtures / builders — aucune donnée réelle Qwen3.8-27B (le Registry reste
# générique, ÉTAPE 5.2 §10 ; ce module n'invente rien non plus).
# ---------------------------------------------------------------------------


def _model(*, vision: bool = False, mtp: bool = False) -> ModelDescriptor:
    return ModelDescriptor(
        schema_version="1.0.0",
        model_id="test/model",
        revision=None,
        architecture="qwen3_5",
        parameter_count=27_000_000_000,
        is_dense=False,
        layers=LayerLayout(total=48, full_attention_interval=4),
        context=ContextSpec(native=262_144, extended_max=None),
        capabilities=ModelCapabilities(
            vision=vision, video=False, mtp=mtp, tool_calling=True, reasoning=True
        ),
        vocab_size=151936,
        formats_available=["safetensors-bf16"],
        file_groups={},
        dependencies={},
        architecture_details=None,
    )


def _quant() -> QuantizationDescriptor:
    return QuantizationDescriptor(
        schema_version="1.0.0",
        id="Q4_K_M",
        format="gguf",
        source_repository="test/repo",
        source_revision="abc123",
        conversion_date=None,
        size=SizeInfo(value_bytes=27_000_000_000, confidence=Confidence.ESTIMATED),
        backend_compatible=["llama.cpp"],
        gpu_architecture_required=None,
        quality_tier=QualityTier.GOOD,
        known_issues=[],
    )


def _config() -> HardwareDefaultsConfig:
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


def _engine() -> MemoryEngine:
    return MemoryEngine(_config())


# ---------------------------------------------------------------------------
# Validation d'entrée (R-5.5-4/5/6/15, LOCKED)
# ---------------------------------------------------------------------------


def test_tensor_parallel_degree_not_1_raises_unsupported() -> None:
    with pytest.raises(MemoryEngineError) as exc_info:
        _engine().estimate(
            model=_model(),
            quant=_quant(),
            context_tokens=1024,
            kv_dtype="fp16",
            mtp=False,
            vision=False,
            tensor_parallel_degree=2,
        )
    assert exc_info.value.code == "MEMORY_TENSOR_PARALLEL_UNSUPPORTED"


def test_tensor_parallel_degree_0_raises_unsupported() -> None:
    with pytest.raises(MemoryEngineError) as exc_info:
        _engine().estimate(
            model=_model(),
            quant=_quant(),
            context_tokens=1024,
            kv_dtype="fp16",
            mtp=False,
            vision=False,
            tensor_parallel_degree=0,
        )
    assert exc_info.value.code == "MEMORY_TENSOR_PARALLEL_UNSUPPORTED"


def test_tensor_parallel_degree_negative_raises_unsupported() -> None:
    with pytest.raises(MemoryEngineError) as exc_info:
        _engine().estimate(
            model=_model(),
            quant=_quant(),
            context_tokens=1024,
            kv_dtype="fp16",
            mtp=False,
            vision=False,
            tensor_parallel_degree=-1,
        )
    assert exc_info.value.code == "MEMORY_TENSOR_PARALLEL_UNSUPPORTED"


def test_context_tokens_zero_raises_invalid_input() -> None:
    with pytest.raises(MemoryEngineError) as exc_info:
        _engine().estimate(
            model=_model(),
            quant=_quant(),
            context_tokens=0,
            kv_dtype="fp16",
            mtp=False,
            vision=False,
        )
    assert exc_info.value.code == "MEMORY_INVALID_INPUT"


def test_context_tokens_negative_raises_invalid_input() -> None:
    with pytest.raises(MemoryEngineError) as exc_info:
        _engine().estimate(
            model=_model(),
            quant=_quant(),
            context_tokens=-1,
            kv_dtype="fp16",
            mtp=False,
            vision=False,
        )
    assert exc_info.value.code == "MEMORY_INVALID_INPUT"


def test_kv_dtype_none_raises_invalid_input() -> None:
    with pytest.raises(MemoryEngineError) as exc_info:
        _engine().estimate(
            model=_model(),
            quant=_quant(),
            context_tokens=1024,
            kv_dtype=None,  # type: ignore[arg-type]
            mtp=False,
            vision=False,
        )
    assert exc_info.value.code == "MEMORY_INVALID_INPUT"


def test_kv_dtype_empty_string_raises_invalid_input() -> None:
    with pytest.raises(MemoryEngineError) as exc_info:
        _engine().estimate(
            model=_model(),
            quant=_quant(),
            context_tokens=1024,
            kv_dtype="",
            mtp=False,
            vision=False,
        )
    assert exc_info.value.code == "MEMORY_INVALID_INPUT"


def test_vision_true_capability_true_passes_validation_and_returns_unknown() -> None:
    # Passe la validation, puis produit un MemoryEstimate structurellement
    # valide avec vision_tower/weights/kv_cache/gdn_state UNKNOWN (formules
    # BLOCKED, R-5.5-8/9/10) — pas d'exception.
    result = _engine().estimate(
        model=_model(vision=True),
        quant=_quant(),
        context_tokens=1024,
        kv_dtype="fp16",
        mtp=False,
        vision=True,
    )
    assert result.total_confidence == Confidence.UNKNOWN
    assert result.total_value_mib is None
    assert "vision_tower" in result.unknown_components


def test_vision_true_capability_false_raises_capability_mismatch() -> None:
    with pytest.raises(MemoryEngineError) as exc_info:
        _engine().estimate(
            model=_model(vision=False),
            quant=_quant(),
            context_tokens=1024,
            kv_dtype="fp16",
            mtp=False,
            vision=True,
        )
    assert exc_info.value.code == "MEMORY_CAPABILITY_MISMATCH"


def test_vision_false_capability_true_passes_validation_and_returns_unknown() -> None:
    result = _engine().estimate(
        model=_model(vision=True),
        quant=_quant(),
        context_tokens=1024,
        kv_dtype="fp16",
        mtp=False,
        vision=False,
    )
    assert result.total_confidence == Confidence.UNKNOWN
    assert "vision_tower" not in result.unknown_components  # 0/CONFIRMED


def test_mtp_true_capability_true_passes_validation_and_returns_unknown() -> None:
    result = _engine().estimate(
        model=_model(mtp=True),
        quant=_quant(),
        context_tokens=1024,
        kv_dtype="fp16",
        mtp=True,
        vision=False,
    )
    assert result.total_confidence == Confidence.UNKNOWN
    assert "mtp_head" in result.unknown_components


def test_mtp_true_capability_false_raises_capability_mismatch() -> None:
    with pytest.raises(MemoryEngineError) as exc_info:
        _engine().estimate(
            model=_model(mtp=False),
            quant=_quant(),
            context_tokens=1024,
            kv_dtype="fp16",
            mtp=True,
            vision=False,
        )
    assert exc_info.value.code == "MEMORY_CAPABILITY_MISMATCH"


def test_mtp_false_capability_true_passes_validation_and_returns_unknown() -> None:
    result = _engine().estimate(
        model=_model(mtp=True),
        quant=_quant(),
        context_tokens=1024,
        kv_dtype="fp16",
        mtp=False,
        vision=False,
    )
    assert result.total_confidence == Confidence.UNKNOWN
    assert "mtp_head" not in result.unknown_components  # 0/CONFIRMED


def test_nominal_text_only_case_returns_valid_memory_estimate_with_unknown_total() -> None:
    """Cas nominal (mission 5.5.2B §15 cas 1) : la validation passe
    entièrement et `estimate()` retourne un `MemoryEstimate` structurellement
    valide. `total_confidence=UNKNOWN` car `gdn_state`/`weights`/`kv_cache`
    restent des formules BLOCKED aujourd'hui (R-5.5-8/9, gdn_state non
    calibré) — jamais une exception pour le chemin nominal (résolution
    opérateur, R-5.5-11 « Conséquences sur les tests »)."""
    result = _engine().estimate(
        model=_model(),
        quant=_quant(),
        context_tokens=4096,
        kv_dtype="fp16",
        mtp=False,
        vision=False,
        tensor_parallel_degree=1,
    )
    assert result.total_value_mib is None
    assert result.total_confidence == Confidence.UNKNOWN
    assert set(result.unknown_components) == {"gdn_state", "weights", "kv_cache"}
    assert result.safety_margin_applied_mib == 0
    # Composants entièrement spécifiés, toujours présents et corrects :
    assert result.components["vision_tower"].value_mib == 0
    assert result.components["vision_tower"].confidence == Confidence.CONFIRMED
    assert result.components["mtp_head"].value_mib == 0
    assert result.components["mtp_head"].confidence == Confidence.CONFIRMED
    assert result.components["runtime_overhead"].value_mib == 1024
    assert result.components["activations"].value_mib == 2048


# ---------------------------------------------------------------------------
# Composants entièrement spécifiés (isolés de estimate(), sans dépendre des
# formules BLOCKED)
# ---------------------------------------------------------------------------


def test_gdn_state_is_always_unknown() -> None:
    component = MemoryEngine._gdn_state()
    assert component.value_mib is None
    assert component.confidence == Confidence.UNKNOWN


def test_runtime_overhead_reads_from_config() -> None:
    engine = MemoryEngine(_config())
    component = engine._runtime_overhead()
    assert component.value_mib == 1024
    assert component.confidence == Confidence.ESTIMATED


def test_activations_reads_from_config() -> None:
    engine = MemoryEngine(_config())
    component = engine._activations()
    assert component.value_mib == 2048
    assert component.confidence == Confidence.ESTIMATED


def test_vision_tower_zero_confirmed_when_not_requested() -> None:
    engine = MemoryEngine(_config())
    component = engine._vision_component(_model(vision=True), requested=False)
    assert component == ComponentEstimate(
        value_mib=0, confidence=Confidence.CONFIRMED, reason=component.reason
    )
    assert component.value_mib == 0
    assert component.confidence == Confidence.CONFIRMED


def test_mtp_head_zero_confirmed_when_not_requested() -> None:
    engine = MemoryEngine(_config())
    component = engine._mtp_component(_model(mtp=True), requested=False)
    assert component.value_mib == 0
    assert component.confidence == Confidence.CONFIRMED


def test_vision_tower_unknown_when_requested() -> None:
    engine = MemoryEngine(_config())
    component = engine._vision_component(_model(vision=True), requested=True)
    assert component.value_mib is None
    assert component.confidence == Confidence.UNKNOWN


def test_mtp_head_unknown_when_requested() -> None:
    engine = MemoryEngine(_config())
    component = engine._mtp_component(_model(mtp=True), requested=True)
    assert component.value_mib is None
    assert component.confidence == Confidence.UNKNOWN


# ---------------------------------------------------------------------------
# Formules BLOCKED (R-5.5-8/9/10) — comportement de stub uniquement (UNKNOWN),
# aucune valeur numérique testée.
# ---------------------------------------------------------------------------


def test_weights_is_unknown() -> None:
    component = MemoryEngine._weights(_quant())
    assert component.value_mib is None
    assert component.confidence == Confidence.UNKNOWN


def test_kv_cache_is_unknown() -> None:
    component = MemoryEngine._kv_cache(_model(), 4096, "fp16")
    assert component.value_mib is None
    assert component.confidence == Confidence.UNKNOWN


def test_vision_is_unknown() -> None:
    component = MemoryEngine._vision(_model(vision=True))
    assert component.value_mib is None
    assert component.confidence == Confidence.UNKNOWN


def test_mtp_is_unknown() -> None:
    component = MemoryEngine._mtp(_model(mtp=True))
    assert component.value_mib is None
    assert component.confidence == Confidence.UNKNOWN


# ---------------------------------------------------------------------------
# safety_margin_applied_mib — rôle informatif (R-5.5-12), placeholder
# documenté.
# ---------------------------------------------------------------------------


def test_safety_margin_placeholder_is_zero() -> None:
    assert MemoryEngine._safety_margin() == 0


# ---------------------------------------------------------------------------
# Agrégation (R-5.5-11)
# ---------------------------------------------------------------------------


def test_aggregate_with_unknown_component_produces_unknown_total() -> None:
    engine = MemoryEngine(_config())
    components = {
        "gdn_state": MemoryEngine._gdn_state(),
        "runtime_overhead": engine._runtime_overhead(),
        "activations": engine._activations(),
    }
    result = engine._aggregate(components)
    assert result.total_value_mib is None
    assert result.total_confidence == Confidence.UNKNOWN
    assert result.unknown_components == ["gdn_state"]
    assert result.safety_margin_applied_mib == 0
    assert result.components == components


def test_aggregate_with_multiple_unknown_components_lists_all() -> None:
    engine = MemoryEngine(_config())
    unknown = ComponentEstimate(value_mib=None, confidence=Confidence.UNKNOWN)
    known = ComponentEstimate(value_mib=100, confidence=Confidence.CONFIRMED)
    components = {"a": unknown, "b": known, "c": unknown}
    result = engine._aggregate(components)
    assert result.unknown_components == ["a", "c"]


def test_aggregate_with_no_unknown_component_raises_confidence_rank_undefined() -> None:
    """Chemin `else` — R-5.5-11, DEFERRED : stub explicite, jamais un ordre
    de Confidence deviné pour trancher `min(...)`."""
    engine = MemoryEngine(_config())
    components = {
        "weights": ComponentEstimate(value_mib=100, confidence=Confidence.CONFIRMED),
        "kv_cache": ComponentEstimate(value_mib=200, confidence=Confidence.ESTIMATED),
    }
    with pytest.raises(MemoryEngineError) as exc_info:
        engine._aggregate(components)
    assert exc_info.value.code == "MEMORY_CONFIDENCE_RANK_UNDEFINED"


# ---------------------------------------------------------------------------
# Constructeur
# ---------------------------------------------------------------------------


def test_constructor_stores_config() -> None:
    config = _config()
    engine = MemoryEngine(config)
    assert engine._config is config
