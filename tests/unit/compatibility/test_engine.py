"""Tests unitaires — qwen38_installer.compatibility.engine (ÉTAPE 5.4.2B).

Tous les tests sont offline : aucune dépendance à un Registry réel, un
hardware réel, Internet, Hugging Face, CUDA. Uniquement des instances
Pydantic construites en mémoire (même principe que
`tests/unit/compatibility/test_types.py`, ÉTAPE 5.4.1).

Couvre la matrice exigée par DECISIONS_5.4.2A.md §22 (A-Q + agrégation +
ordre + doublons + RegistryError + entrée invalide + aucune contrainte).
"""

from __future__ import annotations

import pytest
from qwen38_installer.compatibility.engine import CompatibilityEngine
from qwen38_installer.compatibility.types import CompatibilityVerdict
from qwen38_installer.core.errors import CompatibilityError, RegistryError
from qwen38_installer.core.types import Confidence, ValueWithConfidence
from qwen38_installer.registry.models.schema import (
    ContextSpec,
    LayerLayout,
    ModelCapabilities,
    ModelDescriptor,
)
from qwen38_installer.registry.runtimes.registry import RuntimeRegistry
from qwen38_installer.registry.runtimes.schema import (
    BrokenRange,
    InstallationMethod,
    RuntimeDescriptor,
    SupportedFeatures,
)

# ---------------------------------------------------------------------------
# Fixtures / builders (pas de données réelles — mêmes principe que le
# Registry lui-même, ÉTAPE 5.2 §10 : le schéma reste générique).
# ---------------------------------------------------------------------------


def _vwc(
    value: bool | None, confidence: Confidence, source: str | None = "registry:features"
) -> ValueWithConfidence[bool]:
    return ValueWithConfidence(value=value, confidence=confidence, source=source)


def _supported_features(
    *,
    vision: ValueWithConfidence[bool] | None = None,
    mtp: ValueWithConfidence[bool] | None = None,
    tensor_parallel: ValueWithConfidence[bool] | None = None,
    flash_attention: ValueWithConfidence[bool] | None = None,
    kv_cache_quant: list[str] | None = None,
) -> SupportedFeatures:
    return SupportedFeatures(
        vision=vision or _vwc(True, Confidence.CONFIRMED),
        mtp=mtp or _vwc(True, Confidence.CONFIRMED),
        tensor_parallel=tensor_parallel or _vwc(True, Confidence.CONFIRMED),
        flash_attention=flash_attention or _vwc(True, Confidence.CONFIRMED),
        kv_cache_quant=kv_cache_quant if kv_cache_quant is not None else ["bf16", "fp8"],
    )


def _runtime_descriptor(
    *,
    name: str = "llama.cpp",
    min_version: str | None = None,
    min_known_good_commit: str | None = None,
    known_broken_ranges: list[BrokenRange] | None = None,
    supported_features: SupportedFeatures | None = None,
) -> RuntimeDescriptor:
    return RuntimeDescriptor(
        schema_version="1.0.0",
        name=name,
        stable_versions=[],
        min_known_good_commit=min_known_good_commit,
        min_version=min_version,
        known_broken_ranges=known_broken_ranges or [],
        supported_architectures=[],
        supported_features=supported_features or _supported_features(),
        cuda_requirements={},
        installation_method=InstallationMethod.PIP_STABLE,
        health_check_method="validation.health_check.noop",
        benchmark_method="benchmark.noop",
    )


def _registry(*descriptors: RuntimeDescriptor) -> RuntimeRegistry:
    return RuntimeRegistry({d.name: d for d in descriptors})


def _model_descriptor() -> ModelDescriptor:
    return ModelDescriptor(
        schema_version="1.0.0",
        model_id="Qwen/Qwen3.8-27B",
        revision=None,
        architecture="qwen3_5",
        parameter_count=27_000_000_000,
        is_dense=False,
        layers=LayerLayout(total=48, full_attention_interval=4),
        context=ContextSpec(native=32768, extended_max=None),
        capabilities=ModelCapabilities(
            vision=False, video=False, mtp=False, tool_calling=True, reasoning=True
        ),
        vocab_size=151936,
        formats_available=[],
        file_groups={},
        dependencies={},
        architecture_details=None,
    )


def _engine(*descriptors: RuntimeDescriptor) -> CompatibilityEngine:
    return CompatibilityEngine(_registry(*descriptors))


MODEL = _model_descriptor()


# ---------------------------------------------------------------------------
# A-D : version_min, traitement "version"
# ---------------------------------------------------------------------------


def test_a_version_greater_or_equal_min_version_is_supported() -> None:
    runtime = _runtime_descriptor(min_version="0.27.1")
    result = _engine(runtime).check("llama.cpp", "0.27.1", MODEL, [])
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    assert any(r.pass_name == "version_min" for r in result.reasons)


def test_a_version_strictly_greater_is_supported() -> None:
    runtime = _runtime_descriptor(min_version="0.27.1")
    result = _engine(runtime).check("llama.cpp", "1.2.0", MODEL, [])
    assert result.verdict == CompatibilityVerdict.SUPPORTED


def test_b_version_less_than_min_version_is_unsupported() -> None:
    runtime = _runtime_descriptor(min_version="0.27.1")
    result = _engine(runtime).check("llama.cpp", "0.26.9", MODEL, [])
    assert result.verdict == CompatibilityVerdict.UNSUPPORTED
    reason = next(r for r in result.reasons if r.pass_name == "version_min")
    assert "0.26.9" in reason.detail


def test_c_min_version_absent_produces_no_reason_and_supported() -> None:
    runtime = _runtime_descriptor(min_version=None)
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, [])
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    assert result.reasons == []


def test_d_min_version_not_comparable_is_unknown() -> None:
    runtime = _runtime_descriptor(min_version="0.27.1rc1")
    result = _engine(runtime).check("llama.cpp", "1.0.0", MODEL, [])
    assert result.verdict == CompatibilityVerdict.UNKNOWN
    reason = next(r for r in result.reasons if r.pass_name == "version_min")
    assert "0.27.1rc1" in reason.detail
    assert result.evidence.missing == ["parseable_min_version"]


def test_version_1_2_equals_1_2_0() -> None:
    """1.2 == 1.2.0 pour la comparaison (Décision 2)."""
    runtime = _runtime_descriptor(min_version="1.2.0")
    result = _engine(runtime).check("llama.cpp", "1.2", MODEL, [])
    assert result.verdict == CompatibilityVerdict.SUPPORTED


@pytest.mark.parametrize("value", ["v1.2", "1.2-rc1", "fc0fe40", "abcdef"])
def test_non_numeric_values_are_treated_as_commit(value: str) -> None:
    """v1.2 / 1.2-rc1 / fc0fe40 / abcdef -> traitement commit (Décision 2)."""
    runtime = _runtime_descriptor(min_version="0.1.0", min_known_good_commit=value)
    result = _engine(runtime).check("llama.cpp", value, MODEL, [])
    # Traité comme commit : correspond exactement à min_known_good_commit -> SUPPORTED.
    # (Si min_version avait été comparé, "0.1.0" contre une valeur non
    # comparable n'aurait aucun sens — la preuve que la version PASSE 1 est
    # bien celle du commit est justement que le résultat est SUPPORTED ici.)
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    reason = result.reasons[0]
    assert reason.pass_name == "version_min"
    assert "commit" in reason.detail


def test_purely_numeric_ambiguous_string_is_treated_as_version() -> None:
    """Ambiguïté assumée (Décision 2, §26) : chaîne purement numérique ->
    toujours traitée comme version, jamais comme commit."""
    runtime = _runtime_descriptor(min_version="100000")
    result = _engine(runtime).check("llama.cpp", "123456", MODEL, [])
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    reason = result.reasons[0]
    assert "commit" not in reason.detail


# ---------------------------------------------------------------------------
# E-F : version_min, traitement "commit" (min_known_good_commit)
# ---------------------------------------------------------------------------


def test_e_commit_equals_min_known_good_commit_is_supported() -> None:
    runtime = _runtime_descriptor(min_known_good_commit="fc0fe40")
    result = _engine(runtime).check("llama.cpp", "fc0fe40", MODEL, [])
    assert result.verdict == CompatibilityVerdict.SUPPORTED


def test_f_commit_different_from_min_known_good_commit_is_unknown() -> None:
    runtime = _runtime_descriptor(min_known_good_commit="fc0fe40")
    result = _engine(runtime).check("llama.cpp", "abcdef1", MODEL, [])
    assert result.verdict == CompatibilityVerdict.UNKNOWN
    assert result.evidence.missing == ["commit_ancestry_data"]


def test_min_known_good_commit_absent_produces_no_reason() -> None:
    runtime = _runtime_descriptor(min_known_good_commit=None)
    result = _engine(runtime).check("llama.cpp", "abcdef1", MODEL, [])
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    assert result.reasons == []


# ---------------------------------------------------------------------------
# G-K : broken_range
# ---------------------------------------------------------------------------


def test_g_empty_broken_ranges_no_reason() -> None:
    runtime = _runtime_descriptor(known_broken_ranges=[])
    result = _engine(runtime).check("llama.cpp", "abcdef1", MODEL, [])
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    assert result.reasons == []


def test_h_commit_matches_start_commit_is_unsupported() -> None:
    broken = BrokenRange(start_commit="aaa", end_commit="bbb", reason="crash", source="issue#1")
    runtime = _runtime_descriptor(known_broken_ranges=[broken])
    result = _engine(runtime).check("llama.cpp", "aaa", MODEL, [])
    assert result.verdict == CompatibilityVerdict.UNSUPPORTED
    reason = next(r for r in result.reasons if r.pass_name == "broken_range")
    assert "aaa" in reason.detail
    assert result.evidence.source == "issue#1"


def test_i_commit_matches_end_commit_is_unsupported() -> None:
    broken = BrokenRange(start_commit="aaa", end_commit="bbb", reason="crash", source="issue#2")
    runtime = _runtime_descriptor(known_broken_ranges=[broken])
    result = _engine(runtime).check("llama.cpp", "bbb", MODEL, [])
    assert result.verdict == CompatibilityVerdict.UNSUPPORTED
    assert result.evidence.source == "issue#2"


def test_j_commit_not_matching_any_bound_is_unknown() -> None:
    broken = BrokenRange(start_commit="aaa", end_commit="bbb", reason="crash", source="issue#3")
    runtime = _runtime_descriptor(known_broken_ranges=[broken])
    result = _engine(runtime).check("llama.cpp", "zzz", MODEL, [])
    assert result.verdict == CompatibilityVerdict.UNKNOWN
    reason = next(r for r in result.reasons if r.pass_name == "broken_range")
    assert "indéterminable" in reason.detail
    assert result.evidence.missing == ["commit_ancestry_data"]


def test_k_multiple_broken_ranges_unsupported_dominates_unknown() -> None:
    """Range A (correspondance exacte) + Range B (indéterminée) ->
    p2_verdict = UNSUPPORTED, la raison UNKNOWN de Range B reste présente."""
    range_a = BrokenRange(start_commit="A", end_commit="B", reason="r1", source="src_a")
    range_b = BrokenRange(start_commit="C", end_commit="D", reason="r2", source="src_b")
    runtime = _runtime_descriptor(known_broken_ranges=[range_a, range_b])
    result = _engine(runtime).check("llama.cpp", "B", MODEL, [])
    assert result.verdict == CompatibilityVerdict.UNSUPPORTED
    broken_reasons = [r for r in result.reasons if r.pass_name == "broken_range"]
    assert len(broken_reasons) == 2
    assert any("indéterminable" in r.detail for r in broken_reasons)
    assert any("B" in r.detail and "correspond" in r.detail for r in broken_reasons)
    # La cohorte gagnante (UNSUPPORTED) a une source unique -> conservée.
    assert result.evidence.source == "src_a"


def test_broken_range_only_applies_to_commit_treatment() -> None:
    """Si runtime_version_or_commit est comparable comme version, PASSE 2
    ne s'applique pas du tout, même avec des broken_ranges non vides."""
    broken = BrokenRange(start_commit="1.0.0", end_commit="1.1.0", reason="x", source="s")
    runtime = _runtime_descriptor(min_version="0.1.0", known_broken_ranges=[broken])
    result = _engine(runtime).check("llama.cpp", "1.0.0", MODEL, [])
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    assert all(r.pass_name != "broken_range" for r in result.reasons)


# ---------------------------------------------------------------------------
# L-Q : required_features
# ---------------------------------------------------------------------------


def test_l_feature_true_documented_is_supported() -> None:
    runtime = _runtime_descriptor(
        supported_features=_supported_features(vision=_vwc(True, Confidence.CONFIRMED))
    )
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["vision"])
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    reason = result.reasons[0]
    assert reason.pass_name == "feature"


def test_m_feature_false_is_unsupported() -> None:
    runtime = _runtime_descriptor(
        supported_features=_supported_features(vision=_vwc(False, Confidence.CONFIRMED))
    )
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["vision"])
    assert result.verdict == CompatibilityVerdict.UNSUPPORTED


def test_n_feature_estimated_is_supported_unverified() -> None:
    runtime = _runtime_descriptor(
        supported_features=_supported_features(mtp=_vwc(True, Confidence.ESTIMATED))
    )
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["mtp"])
    assert result.verdict == CompatibilityVerdict.SUPPORTED_UNVERIFIED


def test_o_feature_confidence_unknown_is_unknown() -> None:
    runtime = _runtime_descriptor(
        supported_features=_supported_features(tensor_parallel=_vwc(None, Confidence.UNKNOWN))
    )
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["tensor_parallel"])
    assert result.verdict == CompatibilityVerdict.UNKNOWN
    assert result.evidence.missing == ["feature_confidence_data"]


def test_p_unknown_feature_name_raises_compatibility_error() -> None:
    runtime = _runtime_descriptor()
    with pytest.raises(CompatibilityError) as exc_info:
        _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["not_a_real_feature"])
    assert exc_info.value.code == "COMPATIBILITY_UNKNOWN_FEATURE"


def test_q_kv_cache_quant_is_unknown_without_attribute_error() -> None:
    runtime = _runtime_descriptor()
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["kv_cache_quant"])
    assert result.verdict == CompatibilityVerdict.UNKNOWN
    assert result.evidence.missing == ["boolean_feature_check"]


# ---------------------------------------------------------------------------
# Ordre / doublons required_features (Décision 9)
# ---------------------------------------------------------------------------


def test_required_features_order_is_preserved_in_reasons() -> None:
    runtime = _runtime_descriptor(
        supported_features=_supported_features(
            vision=_vwc(False, Confidence.CONFIRMED),
            mtp=_vwc(True, Confidence.CONFIRMED),
        )
    )
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["mtp", "vision"])
    feature_reasons = [r for r in result.reasons if r.pass_name == "feature"]
    assert "mtp" in feature_reasons[0].detail
    assert "vision" in feature_reasons[1].detail


def test_duplicate_required_features_produce_duplicate_reasons() -> None:
    runtime = _runtime_descriptor(
        supported_features=_supported_features(vision=_vwc(True, Confidence.CONFIRMED))
    )
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["vision", "vision"])
    feature_reasons = [r for r in result.reasons if r.pass_name == "feature"]
    assert len(feature_reasons) == 2


# ---------------------------------------------------------------------------
# Agrégation des verdicts (Décision 11) — table d'exemples obligatoires
# ---------------------------------------------------------------------------


def test_aggregation_supported_plus_supported_is_supported() -> None:
    runtime = _runtime_descriptor(
        min_version="0.1.0",
        supported_features=_supported_features(vision=_vwc(True, Confidence.CONFIRMED)),
    )
    result = _engine(runtime).check("llama.cpp", "1.0.0", MODEL, ["vision"])
    assert result.verdict == CompatibilityVerdict.SUPPORTED


def test_aggregation_supported_plus_supported_unverified_is_supported_unverified() -> None:
    runtime = _runtime_descriptor(
        min_version="0.1.0",
        supported_features=_supported_features(mtp=_vwc(True, Confidence.ESTIMATED)),
    )
    result = _engine(runtime).check("llama.cpp", "1.0.0", MODEL, ["mtp"])
    assert result.verdict == CompatibilityVerdict.SUPPORTED_UNVERIFIED


def test_aggregation_supported_plus_unknown_is_unknown() -> None:
    runtime = _runtime_descriptor(
        min_version="0.1.0",
        supported_features=_supported_features(tensor_parallel=_vwc(None, Confidence.UNKNOWN)),
    )
    result = _engine(runtime).check("llama.cpp", "1.0.0", MODEL, ["tensor_parallel"])
    assert result.verdict == CompatibilityVerdict.UNKNOWN


def test_aggregation_supported_unverified_plus_unknown_is_unknown() -> None:
    runtime = _runtime_descriptor(
        supported_features=_supported_features(
            mtp=_vwc(True, Confidence.ESTIMATED),
            tensor_parallel=_vwc(None, Confidence.UNKNOWN),
        )
    )
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["mtp", "tensor_parallel"])
    assert result.verdict == CompatibilityVerdict.UNKNOWN


def test_aggregation_unknown_plus_unsupported_is_unsupported() -> None:
    runtime = _runtime_descriptor(
        supported_features=_supported_features(
            vision=_vwc(False, Confidence.CONFIRMED),
            tensor_parallel=_vwc(None, Confidence.UNKNOWN),
        )
    )
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["vision", "tensor_parallel"])
    assert result.verdict == CompatibilityVerdict.UNSUPPORTED


def test_aggregation_supported_plus_unsupported_is_unsupported() -> None:
    runtime = _runtime_descriptor(
        min_version="0.1.0",
        supported_features=_supported_features(vision=_vwc(False, Confidence.CONFIRMED)),
    )
    result = _engine(runtime).check("llama.cpp", "1.0.0", MODEL, ["vision"])
    assert result.verdict == CompatibilityVerdict.UNSUPPORTED


def test_no_constraint_at_all_is_supported() -> None:
    runtime = _runtime_descriptor(min_version=None, min_known_good_commit=None)
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, [])
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    assert result.reasons == []
    assert result.evidence.source is None
    assert result.evidence.missing == []


def test_combination_of_three_passes_simultaneously() -> None:
    """version_min (SUPPORTED, commit==min_known_good_commit) +
    broken_range (une plage UNKNOWN) + feature (UNSUPPORTED) -> UNSUPPORTED
    domine, les 3 passes contribuent bien à `reasons`."""
    broken = BrokenRange(start_commit="X", end_commit="Y", reason="r", source="s")
    runtime = _runtime_descriptor(
        min_known_good_commit="fc0fe40",
        known_broken_ranges=[broken],
        supported_features=_supported_features(vision=_vwc(False, Confidence.CONFIRMED)),
    )
    result = _engine(runtime).check("llama.cpp", "fc0fe40", MODEL, ["vision"])
    assert result.verdict == CompatibilityVerdict.UNSUPPORTED
    pass_names = {r.pass_name for r in result.reasons}
    assert pass_names == {"version_min", "broken_range", "feature"}


# ---------------------------------------------------------------------------
# Agrégation de CompatibilityEvidence (Décision 12)
# ---------------------------------------------------------------------------


def test_evidence_source_identical_across_cohort_is_preserved() -> None:
    """Deux features partageant la même source (`ValueWithConfidence.source`)
    dans la cohorte gagnante -> cette source est conservée telle quelle."""
    runtime = _runtime_descriptor(
        supported_features=_supported_features(
            vision=_vwc(True, Confidence.CONFIRMED, source="same_src"),
            mtp=_vwc(True, Confidence.CONFIRMED, source="same_src"),
        )
    )
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["vision", "mtp"])
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    assert result.evidence.source == "same_src"


def test_evidence_source_different_across_cohort_is_none() -> None:
    runtime = _runtime_descriptor(
        supported_features=_supported_features(
            vision=_vwc(True, Confidence.CONFIRMED, source="src_1"),
            mtp=_vwc(True, Confidence.CONFIRMED, source="src_2"),
        )
    )
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, ["vision", "mtp"])
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    assert result.evidence.source is None


def test_evidence_missing_is_union_of_winning_cohort_in_order() -> None:
    """Deux sous-vérifications UNKNOWN dans la cohorte gagnante, avec des
    `missing` différents -> union dédupliquée, ordre de première apparition."""
    runtime = _runtime_descriptor(
        supported_features=_supported_features(
            tensor_parallel=_vwc(None, Confidence.UNKNOWN),
            kv_cache_quant=["bf16"],
        )
    )
    result = _engine(runtime).check(
        "llama.cpp", "0.1.0", MODEL, ["tensor_parallel", "kv_cache_quant"]
    )
    assert result.verdict == CompatibilityVerdict.UNKNOWN
    assert result.evidence.missing == ["feature_confidence_data", "boolean_feature_check"]


def test_evidence_missing_excludes_non_winning_cohort() -> None:
    """Une sous-vérification hors cohorte gagnante ne contribue pas à
    `missing`, même si elle a son propre `missing`."""
    runtime = _runtime_descriptor(
        min_version="0.1.0",
        supported_features=_supported_features(
            vision=_vwc(False, Confidence.CONFIRMED),  # UNSUPPORTED -> gagnante
            tensor_parallel=_vwc(None, Confidence.UNKNOWN),  # UNKNOWN -> hors cohorte
        ),
    )
    result = _engine(runtime).check("llama.cpp", "1.0.0", MODEL, ["vision", "tensor_parallel"])
    assert result.verdict == CompatibilityVerdict.UNSUPPORTED
    assert result.evidence.missing == []


# ---------------------------------------------------------------------------
# RegistryError propagée / entrée invalide
# ---------------------------------------------------------------------------


def test_registry_error_propagates_unmodified() -> None:
    runtime = _runtime_descriptor(name="llama.cpp")
    engine = _engine(runtime)
    with pytest.raises(RegistryError) as exc_info:
        engine.check("does-not-exist", "0.1.0", MODEL, [])
    assert exc_info.value.code == "REGISTRY_NOT_FOUND"


@pytest.mark.parametrize("value", ["", None])
def test_empty_or_none_runtime_version_or_commit_raises_compatibility_error(
    value: str | None,
) -> None:
    runtime = _runtime_descriptor()
    engine = _engine(runtime)
    with pytest.raises(CompatibilityError) as exc_info:
        engine.check("llama.cpp", value, MODEL, [])  # type: ignore[arg-type]
    assert exc_info.value.code == "COMPATIBILITY_INVALID_INPUT"


def test_unknown_feature_error_raised_before_registry_lookup() -> None:
    """La validation d'entrée (y compris features inconnues) a lieu avant
    le lookup Registry — vérifié en interrogeant un runtime absent avec une
    feature invalide : c'est bien COMPATIBILITY_UNKNOWN_FEATURE qui est
    levée, pas REGISTRY_NOT_FOUND."""
    engine = CompatibilityEngine(RuntimeRegistry({}))
    with pytest.raises(CompatibilityError) as exc_info:
        engine.check("does-not-exist", "0.1.0", MODEL, ["not_a_real_feature"])
    assert exc_info.value.code == "COMPATIBILITY_UNKNOWN_FEATURE"


# ---------------------------------------------------------------------------
# checked_at
# ---------------------------------------------------------------------------


def test_checked_at_is_iso8601_string() -> None:
    runtime = _runtime_descriptor()
    result = _engine(runtime).check("llama.cpp", "0.1.0", MODEL, [])
    # ISO 8601 avec offset explicite (UTC) — round-trip via fromisoformat.
    from datetime import datetime

    parsed = datetime.fromisoformat(result.checked_at)
    assert parsed.tzinfo is not None
