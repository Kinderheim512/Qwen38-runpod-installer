"""Tests unitaires — qwen38_installer.compatibility.types (ÉTAPE 5.4.1).

Tous les tests sont offline : aucune dépendance à un Registry réel, un
hardware réel, Internet, Hugging Face, CUDA. Uniquement des instances
Pydantic construites en mémoire (même principe que
`tests/unit/hardware/test_profile.py`, ÉTAPE 5.3 §26/§29).
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError
from qwen38_installer.compatibility.types import (
    CompatibilityEvidence,
    CompatibilityReason,
    CompatibilityResult,
    CompatibilityVerdict,
)
from qwen38_installer.core.types import EvidenceLevel


def _minimal_evidence() -> CompatibilityEvidence:
    return CompatibilityEvidence(evidence_level=EvidenceLevel.DOCUMENTED, source="registry")


def _minimal_reason() -> CompatibilityReason:
    return CompatibilityReason(pass_name="version_min", detail="0.27.1 >= 0.27.1")


def _minimal_result(
    verdict: CompatibilityVerdict = CompatibilityVerdict.SUPPORTED,
) -> CompatibilityResult:
    return CompatibilityResult(
        verdict=verdict,
        reasons=[_minimal_reason()],
        evidence=_minimal_evidence(),
        checked_at="2026-08-22T00:00:00+00:00",
    )


# ---------------------------------------------------------------------------
# 1. Les 4 valeurs exactes de CompatibilityVerdict
# ---------------------------------------------------------------------------


def test_compatibility_verdict_has_exactly_four_values() -> None:
    assert {member.value for member in CompatibilityVerdict} == {
        "SUPPORTED",
        "SUPPORTED_UNVERIFIED",
        "UNSUPPORTED",
        "UNKNOWN",
    }
    assert len(CompatibilityVerdict) == 4


def test_compatibility_verdict_has_no_insufficient_evidence_value() -> None:
    """Le contrat ÉTAPE 4.2 §9 utilise UNKNOWN, pas une 5e valeur dédiée."""
    names = {member.name for member in CompatibilityVerdict}
    assert "INSUFFICIENT_EVIDENCE" not in names


# ---------------------------------------------------------------------------
# 2. Construction valide de CompatibilityReason
# ---------------------------------------------------------------------------


def test_compatibility_reason_valid_construction() -> None:
    reason = CompatibilityReason(
        pass_name="broken_range", detail="commit dans une plage cassée connue"
    )
    assert reason.pass_name == "broken_range"
    assert reason.detail == "commit dans une plage cassée connue"


def test_compatibility_reason_pass_name_is_free_string() -> None:
    """`pass_name` reste une chaîne libre (contrat exact) — pas une énumération figée."""
    reason = CompatibilityReason(pass_name="any_custom_pass", detail="détail arbitraire")
    assert reason.pass_name == "any_custom_pass"


def test_compatibility_reason_missing_fields_rejected() -> None:
    with pytest.raises(ValidationError):
        CompatibilityReason(pass_name="version_min")  # detail manquant


# ---------------------------------------------------------------------------
# 3. Construction valide de CompatibilityEvidence
# ---------------------------------------------------------------------------


def test_compatibility_evidence_valid_construction_minimal() -> None:
    evidence = CompatibilityEvidence(evidence_level=EvidenceLevel.THEORETICAL)
    assert evidence.evidence_level == EvidenceLevel.THEORETICAL
    assert evidence.source is None
    assert evidence.missing == []


def test_compatibility_evidence_valid_construction_full() -> None:
    evidence = CompatibilityEvidence(
        evidence_level=EvidenceLevel.VALIDATED,
        source="RuntimeDescriptor.stable_versions",
        missing=["benchmark_reel"],
    )
    assert evidence.evidence_level == EvidenceLevel.VALIDATED
    assert evidence.source == "RuntimeDescriptor.stable_versions"
    assert evidence.missing == ["benchmark_reel"]


def test_compatibility_evidence_missing_defaults_to_empty_list_not_none() -> None:
    evidence = CompatibilityEvidence(evidence_level=EvidenceLevel.DOCUMENTED)
    assert evidence.missing == []
    assert evidence.missing is not None


def test_compatibility_evidence_two_instances_do_not_share_missing_list() -> None:
    """Le défaut mutable `[]` ne doit pas être partagé entre instances (Pydantic v2 le garantit)."""
    first = CompatibilityEvidence(evidence_level=EvidenceLevel.DOCUMENTED)
    second = CompatibilityEvidence(evidence_level=EvidenceLevel.DOCUMENTED)
    first.missing.append("x")
    assert second.missing == []


def test_compatibility_evidence_requires_evidence_level() -> None:
    with pytest.raises(ValidationError):
        CompatibilityEvidence()  # evidence_level manquant


def test_compatibility_evidence_reuses_core_evidence_level_enum() -> None:
    """Aucun système de preuve parallèle : `EvidenceLevel` vient de `core.types`."""
    evidence = _minimal_evidence()
    assert isinstance(evidence.evidence_level, EvidenceLevel)


# ---------------------------------------------------------------------------
# 4. Construction valide de CompatibilityResult
# ---------------------------------------------------------------------------


def test_compatibility_result_valid_construction() -> None:
    result = _minimal_result()
    assert result.verdict == CompatibilityVerdict.SUPPORTED
    assert result.reasons == [_minimal_reason()]
    assert result.evidence == _minimal_evidence()
    assert result.checked_at == "2026-08-22T00:00:00+00:00"


def test_compatibility_result_accepts_empty_reasons_list() -> None:
    """`reasons` est requis mais peut être une liste vide explicite (pas de défaut implicite)."""
    result = CompatibilityResult(
        verdict=CompatibilityVerdict.UNKNOWN,
        reasons=[],
        evidence=_minimal_evidence(),
        checked_at="2026-08-22T00:00:00+00:00",
    )
    assert result.reasons == []


def test_compatibility_result_reasons_is_required_not_defaulted() -> None:
    """Contrat exact ÉTAPE 4.2 §9 : `reasons` n'a pas de valeur par défaut."""
    with pytest.raises(ValidationError):
        CompatibilityResult(
            verdict=CompatibilityVerdict.SUPPORTED,
            evidence=_minimal_evidence(),
            checked_at="2026-08-22T00:00:00+00:00",
        )


def test_compatibility_result_missing_required_field_rejected() -> None:
    with pytest.raises(ValidationError):
        CompatibilityResult(
            reasons=[_minimal_reason()],
            evidence=_minimal_evidence(),
            checked_at="2026-08-22T00:00:00+00:00",
        )  # verdict manquant


def test_compatibility_result_accumulates_reasons_from_multiple_passes() -> None:
    """`reasons` peut porter plusieurs entrées (une par passe du moteur, ÉTAPE 5.4.2)."""
    result = CompatibilityResult(
        verdict=CompatibilityVerdict.UNSUPPORTED,
        reasons=[
            CompatibilityReason(pass_name="version_min", detail="ok"),
            CompatibilityReason(pass_name="broken_range", detail="commit cassé"),
        ],
        evidence=_minimal_evidence(),
        checked_at="2026-08-22T00:00:00+00:00",
    )
    assert len(result.reasons) == 2
    assert [r.pass_name for r in result.reasons] == ["version_min", "broken_range"]


@pytest.mark.parametrize("verdict", list(CompatibilityVerdict))
def test_compatibility_result_accepts_all_four_verdicts(verdict: CompatibilityVerdict) -> None:
    result = _minimal_result(verdict=verdict)
    assert result.verdict == verdict


# ---------------------------------------------------------------------------
# 5. Validation Pydantic (types incorrects rejetés)
# ---------------------------------------------------------------------------


def test_compatibility_result_rejects_invalid_verdict_string() -> None:
    with pytest.raises(ValidationError):
        CompatibilityResult(
            verdict="NOT_A_REAL_VERDICT",
            reasons=[_minimal_reason()],
            evidence=_minimal_evidence(),
            checked_at="2026-08-22T00:00:00+00:00",
        )


def test_compatibility_evidence_rejects_invalid_evidence_level_string() -> None:
    with pytest.raises(ValidationError):
        CompatibilityEvidence(evidence_level="NOT_A_REAL_LEVEL")


def test_compatibility_reason_rejects_non_string_pass_name() -> None:
    with pytest.raises(ValidationError):
        CompatibilityReason(pass_name=123, detail="detail")


# ---------------------------------------------------------------------------
# 6. Sérialisation / désérialisation
# ---------------------------------------------------------------------------


def test_compatibility_result_round_trip_model_dump_json() -> None:
    result = _minimal_result(verdict=CompatibilityVerdict.SUPPORTED_UNVERIFIED)
    dumped = result.model_dump_json()
    restored = CompatibilityResult.model_validate_json(dumped)
    assert restored == result


def test_compatibility_result_model_dump_is_json_serializable_stdlib() -> None:
    """`model_dump(mode=\"json\")` doit être directement sérialisable par `json.dumps`
    (pas de type Python non natif qui fuiterait, ex. un `Enum` brut non converti)."""
    result = _minimal_result()
    payload = result.model_dump(mode="json")
    serialized = json.dumps(payload)  # ne doit lever aucune exception
    assert json.loads(serialized)["verdict"] == "SUPPORTED"


def test_compatibility_evidence_round_trip() -> None:
    evidence = CompatibilityEvidence(
        evidence_level=EvidenceLevel.COMMUNITY, source="forum", missing=["a", "b"]
    )
    restored = CompatibilityEvidence.model_validate_json(evidence.model_dump_json())
    assert restored == evidence


def test_compatibility_verdict_serializes_as_plain_string_value() -> None:
    """`CompatibilityVerdict` hérite de `str` : sérialisé comme chaîne brute, pas comme objet."""
    result = _minimal_result(verdict=CompatibilityVerdict.UNKNOWN)
    payload = result.model_dump(mode="json")
    assert payload["verdict"] == "UNKNOWN"
    assert isinstance(payload["verdict"], str)


# ---------------------------------------------------------------------------
# 7. Configuration stricte des schémas (extra fields)
# ---------------------------------------------------------------------------


def test_project_does_not_use_strict_extra_forbid_convention() -> None:
    """Le projet n'utilise `extra=\"forbid\"` nulle part ailleurs (core.types,
    registry.*, hardware.profile) à ce stade — vérifié pour ne pas introduire
    une convention de configuration Pydantic incohérente avec le reste du
    projet sans décision architecturale documentée (voir HANDOFF_5.4.1.md,
    section « Décisions NON prises »). Ce test documente l'état actuel plutôt
    que de supposer silencieusement un comportement strict non demandé par le
    contrat ÉTAPE 4.2 §9 pour ces 4 types précis.
    """
    # Comportement par défaut de Pydantic v2 (`extra="ignore"`) : un champ
    # supplémentaire non déclaré est silencieusement ignoré, pas rejeté.
    reason = CompatibilityReason.model_validate(
        {"pass_name": "version_min", "detail": "ok", "prix_usd": 42}
    )
    assert not hasattr(reason, "prix_usd")


def test_compatibility_reason_has_no_price_field() -> None:
    """Même principe que `QuantizationDescriptor` (ÉTAPE 4.2 §7, « AUCUN CHAMP PRIX »)."""
    assert "price" not in CompatibilityReason.model_fields
    assert "cost" not in CompatibilityReason.model_fields


# ---------------------------------------------------------------------------
# 8. Aucun champ prix/coût sur l'ensemble des 4 types
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "model_cls",
    [CompatibilityVerdict, CompatibilityReason, CompatibilityEvidence, CompatibilityResult],
)
def test_no_price_or_cost_field_anywhere_in_compatibility_types(model_cls: object) -> None:
    field_names: set[str] = set()
    if hasattr(model_cls, "model_fields"):
        field_names = set(model_cls.model_fields)  # type: ignore[attr-defined]
    elif hasattr(model_cls, "__members__"):
        field_names = set(model_cls.__members__)  # type: ignore[attr-defined]
    forbidden_fragments = ("price", "cost", "prix", "cout", "coût")
    for name in field_names:
        lowered = name.lower()
        for fragment in forbidden_fragments:
            assert fragment not in lowered, f"{model_cls.__name__}.{name} évoque un prix/coût"
