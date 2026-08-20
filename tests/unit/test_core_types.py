"""Tests de core/types.py — Confidence, EvidenceLevel, ValueWithConfidence, SchemaVersioned.

Contrat de référence : ÉTAPE 4.2 §4. Voir aussi le test golden dédié
`tests/golden/test_value_with_confidence_unknown.py` pour la règle UNKNOWN.
"""

import json

import pytest
from pydantic import BaseModel, ValidationError
from qwen38_installer.core.types import (
    Confidence,
    EvidenceLevel,
    SchemaVersioned,
    ValueWithConfidence,
)

# --- Confidence -------------------------------------------------------------


def test_confidence_has_exactly_five_values() -> None:
    assert {c.value for c in Confidence} == {
        "CONFIRMED",
        "ESTIMATED",
        "MEASURED",
        "VALIDATED",
        "UNKNOWN",
    }


def test_confidence_does_not_contain_forbidden_levels() -> None:
    names = {c.name for c in Confidence}
    assert "LOW" not in names
    assert "HIGH" not in names
    assert "MEDIUM" not in names


def test_confidence_is_str_enum_serializable_as_plain_string() -> None:
    assert Confidence.CONFIRMED.value == "CONFIRMED"
    assert isinstance(Confidence.CONFIRMED, str)


# --- EvidenceLevel ------------------------------------------------------------


def test_evidence_level_has_exactly_six_values() -> None:
    assert {e.value for e in EvidenceLevel} == {
        "THEORETICAL",
        "DOCUMENTED",
        "COMMUNITY",
        "SINGLE_RUN",
        "MULTIPLE_RUNS",
        "VALIDATED",
    }


# --- ValueWithConfidence ------------------------------------------------------


def test_value_with_confidence_known_value_confirmed() -> None:
    v = ValueWithConfidence[int](value=24576, confidence=Confidence.CONFIRMED, source="nvidia-smi")
    assert v.value == 24576
    assert v.confidence == Confidence.CONFIRMED


def test_value_with_confidence_estimated_value() -> None:
    v = ValueWithConfidence[float](
        value=1.5, confidence=Confidence.ESTIMATED, reason="calcul théorique"
    )
    assert v.value == 1.5
    assert v.confidence == Confidence.ESTIMATED


def test_value_with_confidence_unknown_with_none_is_valid() -> None:
    v = ValueWithConfidence[int](value=None, confidence=Confidence.UNKNOWN)
    assert v.value is None
    assert v.confidence == Confidence.UNKNOWN


def test_value_with_confidence_unknown_with_value_raises() -> None:
    with pytest.raises(ValueError):
        ValueWithConfidence[int](value=42, confidence=Confidence.UNKNOWN)


def test_value_with_confidence_default_value_is_none() -> None:
    v = ValueWithConfidence[int](confidence=Confidence.UNKNOWN)
    assert v.value is None


def test_value_with_confidence_serialization_roundtrip() -> None:
    original = ValueWithConfidence[int](
        value=100, confidence=Confidence.MEASURED, source="benchmark"
    )
    as_json = original.model_dump_json()
    restored = ValueWithConfidence[int].model_validate_json(as_json)
    assert restored == original
    assert restored.value == 100
    assert restored.confidence == Confidence.MEASURED


def test_value_with_confidence_serialization_preserves_unknown() -> None:
    original = ValueWithConfidence[int](
        value=None, confidence=Confidence.UNKNOWN, reason="non mesuré"
    )
    payload = json.loads(original.model_dump_json())
    assert payload["value"] is None
    assert payload["confidence"] == "UNKNOWN"
    restored = ValueWithConfidence[int].model_validate(payload)
    assert restored.value is None
    assert restored.confidence == Confidence.UNKNOWN


def test_value_with_confidence_generic_type_is_respected_by_nesting() -> None:
    class Wrapper(BaseModel):
        vram_mib: ValueWithConfidence[int]

    w = Wrapper(vram_mib=ValueWithConfidence[int](value=24576, confidence=Confidence.CONFIRMED))
    assert w.vram_mib.value == 24576


def test_value_with_confidence_deserialization_rejects_unknown_with_value() -> None:
    """La règle UNKNOWN doit aussi être appliquée lors d'une désérialisation, pas
    seulement à la construction directe (model_post_init s'exécute dans les deux cas)."""
    with pytest.raises((ValueError, ValidationError)):
        ValueWithConfidence[int].model_validate({"value": 5, "confidence": "UNKNOWN"})


# --- SchemaVersioned -----------------------------------------------------------


def test_schema_versioned_accepts_semver() -> None:
    s = SchemaVersioned(schema_version="1.0.1")
    assert s.schema_version == "1.0.1"


def test_schema_versioned_rejects_non_semver() -> None:
    with pytest.raises(ValidationError):
        SchemaVersioned(schema_version="v1")


def test_schema_versioned_rejects_missing_version() -> None:
    with pytest.raises(ValidationError):
        SchemaVersioned()  # type: ignore[call-arg]
