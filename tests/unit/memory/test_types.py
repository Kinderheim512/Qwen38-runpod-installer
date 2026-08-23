"""Tests unitaires — qwen38_installer.memory.types (ÉTAPE 5.5.1).

Tous les tests sont offline : aucune dépendance à un Registry réel, un
hardware réel, Internet, Hugging Face, CUDA. Uniquement des instances
Pydantic construites en mémoire (même principe que
`tests/unit/compatibility/test_types.py`, ÉTAPE 5.4.1).

Contrat de référence : ÉTAPE 4.2 §10, amendé par ÉTAPE 4.3 §1 pour
`UnknownComponentPolicy`/`UnknownPolicyStatus`. Ce fichier ne teste QUE des
types purs — aucun calcul mémoire, aucune formule, aucune comparaison VRAM
réelle (ces responsabilités appartiennent à `memory/engine.py`, 5.5.2B, et
`decision/engine.py`, 5.6, hors périmètre de 5.5.1).
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError
from qwen38_installer.core.types import Confidence
from qwen38_installer.memory.types import (
    ComponentEstimate,
    MemoryEstimate,
    UnknownComponentPolicy,
    UnknownPolicyStatus,
)


def _confirmed_component(value_mib: int = 1024) -> ComponentEstimate:
    return ComponentEstimate(value_mib=value_mib, confidence=Confidence.ESTIMATED)


def _unknown_component(reason: str = "non calibré") -> ComponentEstimate:
    return ComponentEstimate(value_mib=None, confidence=Confidence.UNKNOWN, reason=reason)


def _minimal_estimate(
    total_confidence: Confidence = Confidence.ESTIMATED,
    total_value_mib: int | None = 4096,
) -> MemoryEstimate:
    return MemoryEstimate(
        components={"weights": _confirmed_component()},
        total_value_mib=total_value_mib,
        total_confidence=total_confidence,
        safety_margin_applied_mib=410,
        unknown_components=[],
        assumptions=[],
    )


# ---------------------------------------------------------------------------
# 1. Construction valide de ComponentEstimate
# ---------------------------------------------------------------------------


def test_component_estimate_valid_construction_minimal() -> None:
    component = ComponentEstimate(value_mib=2048, confidence=Confidence.ESTIMATED)
    assert component.value_mib == 2048
    assert component.confidence == Confidence.ESTIMATED
    assert component.source is None
    assert component.formula_used is None
    assert component.reason is None


def test_component_estimate_valid_construction_full() -> None:
    component = ComponentEstimate(
        value_mib=8192,
        confidence=Confidence.MEASURED,
        source="BenchmarkDatabase.get_calibrated",
        formula_used="weights_size_bytes / (1024**2)",
        reason="quantization connue",
    )
    assert component.value_mib == 8192
    assert component.confidence == Confidence.MEASURED
    assert component.source == "BenchmarkDatabase.get_calibrated"
    assert component.formula_used == "weights_size_bytes / (1024**2)"
    assert component.reason == "quantization connue"


def test_component_estimate_unknown_with_none_value_mib_allowed() -> None:
    """Cas `gdn_state` (ÉTAPE 4.2 §10, littéral) : `value_mib=None`,
    `confidence=UNKNOWN`, construit sans exception."""
    component = _unknown_component()
    assert component.value_mib is None
    assert component.confidence == Confidence.UNKNOWN


def test_component_estimate_value_mib_none_with_non_unknown_confidence_not_rejected() -> None:
    """Le contrat §10 ne prescrit aucune validation croisée pour ce type
    précis (contrairement à `core.types.ValueWithConfidence`) — ce module
    n'invente pas de règle absente du contrat."""
    component = ComponentEstimate(value_mib=None, confidence=Confidence.ESTIMATED)
    assert component.value_mib is None
    assert component.confidence == Confidence.ESTIMATED


# ---------------------------------------------------------------------------
# 2. Validation des champs de ComponentEstimate
# ---------------------------------------------------------------------------


def test_component_estimate_requires_value_mib_field_present() -> None:
    """`value_mib` est requis (pas de défaut implicite) même s'il accepte `None`."""
    with pytest.raises(ValidationError):
        ComponentEstimate(confidence=Confidence.ESTIMATED)  # value_mib manquant


def test_component_estimate_requires_confidence() -> None:
    with pytest.raises(ValidationError):
        ComponentEstimate(value_mib=1024)  # confidence manquant


def test_component_estimate_rejects_invalid_confidence_string() -> None:
    with pytest.raises(ValidationError):
        ComponentEstimate(value_mib=1024, confidence="NOT_A_REAL_CONFIDENCE")


def test_component_estimate_rejects_non_int_value_mib() -> None:
    with pytest.raises(ValidationError):
        ComponentEstimate(value_mib="beaucoup", confidence=Confidence.ESTIMATED)


# ---------------------------------------------------------------------------
# 3. Construction valide de MemoryEstimate
# ---------------------------------------------------------------------------


def test_memory_estimate_valid_construction_minimal() -> None:
    estimate = _minimal_estimate()
    assert estimate.components == {"weights": _confirmed_component()}
    assert estimate.total_value_mib == 4096
    assert estimate.total_confidence == Confidence.ESTIMATED
    assert estimate.safety_margin_applied_mib == 410
    assert estimate.unknown_components == []
    assert estimate.assumptions == []


def test_memory_estimate_accepts_seven_contract_components() -> None:
    """Les sept clés nommées par le contrat §10 (`weights`, `kv_cache`,
    `gdn_state`, `vision_tower`, `mtp_head`, `runtime_overhead`,
    `activations`) — non contraintes structurellement (dict libre), mais
    doivent être acceptées sans erreur."""
    components = {
        "weights": _confirmed_component(4096),
        "kv_cache": _confirmed_component(512),
        "gdn_state": _unknown_component(),
        "vision_tower": ComponentEstimate(value_mib=0, confidence=Confidence.CONFIRMED),
        "mtp_head": ComponentEstimate(value_mib=0, confidence=Confidence.CONFIRMED),
        "runtime_overhead": _confirmed_component(1024),
        "activations": _confirmed_component(2048),
    }
    estimate = MemoryEstimate(
        components=components,
        total_value_mib=None,
        total_confidence=Confidence.UNKNOWN,
        safety_margin_applied_mib=819,
        unknown_components=["gdn_state"],
        assumptions=["marge élargie appliquée aux composants connus (ADR-004)"],
    )
    assert set(estimate.components) == {
        "weights",
        "kv_cache",
        "gdn_state",
        "vision_tower",
        "mtp_head",
        "runtime_overhead",
        "activations",
    }


def test_memory_estimate_components_dict_is_not_a_fixed_schema() -> None:
    """Le contrat ne fige pas les clés — un dict avec des clés arbitraires
    doit rester acceptable structurellement (aucune contrainte inventée)."""
    estimate = MemoryEstimate(
        components={"custom_component": _confirmed_component()},
        total_value_mib=1024,
        total_confidence=Confidence.ESTIMATED,
        safety_margin_applied_mib=102,
        unknown_components=[],
        assumptions=[],
    )
    assert "custom_component" in estimate.components


def test_memory_estimate_total_value_mib_none_when_unknown_accepted() -> None:
    """Cas contractuel (§10) : `total_value_mib=None` quand un composant
    requis est `UNKNOWN` — ce type se contente de PORTER cette valeur déjà
    décidée par le moteur, il ne la calcule pas."""
    estimate = _minimal_estimate(total_confidence=Confidence.UNKNOWN, total_value_mib=None)
    assert estimate.total_value_mib is None
    assert estimate.total_confidence == Confidence.UNKNOWN


def test_memory_estimate_does_not_compute_total_from_components() -> None:
    """Ce type ne recalcule/valide jamais `total_value_mib` à partir de
    `components` — volontairement incohérent ici pour prouver l'absence de
    logique d'agrégation dans le type (RESPONSABILITÉ DE `memory/engine.py`,
    5.5.2B, hors périmètre de 5.5.1)."""
    estimate = MemoryEstimate(
        components={"weights": _confirmed_component(4096)},
        total_value_mib=999999,  # valeur volontairement incohérente
        total_confidence=Confidence.ESTIMATED,
        safety_margin_applied_mib=0,
        unknown_components=[],
        assumptions=[],
    )
    assert estimate.total_value_mib == 999999  # aucune re-dérivation/rejet


# ---------------------------------------------------------------------------
# 4. Validation des champs de MemoryEstimate
# ---------------------------------------------------------------------------


def test_memory_estimate_requires_all_fields() -> None:
    with pytest.raises(ValidationError):
        MemoryEstimate(
            components={},
            total_value_mib=None,
            total_confidence=Confidence.UNKNOWN,
            safety_margin_applied_mib=0,
            unknown_components=[],
            # assumptions manquant
        )


def test_memory_estimate_unknown_components_and_assumptions_accept_empty_lists() -> None:
    """Listes vides explicites acceptées, sans défaut implicite (même
    principe que `CompatibilityResult.reasons`, ÉTAPE 5.4.1)."""
    estimate = _minimal_estimate()
    assert estimate.unknown_components == []
    assert estimate.assumptions == []


def test_memory_estimate_two_instances_do_not_share_mutable_list_defaults() -> None:
    first = _minimal_estimate()
    second = _minimal_estimate()
    first.assumptions.append("x")
    assert second.assumptions == []


def test_memory_estimate_rejects_invalid_total_confidence_string() -> None:
    with pytest.raises(ValidationError):
        MemoryEstimate(
            components={},
            total_value_mib=None,
            total_confidence="NOT_A_REAL_CONFIDENCE",
            safety_margin_applied_mib=0,
            unknown_components=[],
            assumptions=[],
        )


# ---------------------------------------------------------------------------
# 5. UnknownPolicyStatus
# ---------------------------------------------------------------------------


def test_unknown_policy_status_has_exactly_two_values() -> None:
    assert {member.value for member in UnknownPolicyStatus} == {
        "CALIBRATED",
        "UNKNOWN_POLICY_UNRESOLVED",
    }
    assert len(UnknownPolicyStatus) == 2


def test_unknown_policy_status_is_str_enum() -> None:
    assert UnknownPolicyStatus.CALIBRATED == "CALIBRATED"
    assert isinstance(UnknownPolicyStatus.CALIBRATED.value, str)


# ---------------------------------------------------------------------------
# 6. UnknownComponentPolicy — construction via .build() (ÉTAPE 4.3 §1)
# ---------------------------------------------------------------------------


def test_unknown_component_policy_build_calibrated_case() -> None:
    """`unknown_widening_multiplier` calibré (non `None`) -> status
    CALIBRATED, `effective_required_mib` calculé selon la formule exacte du
    contrat ÉTAPE 4.3 §1."""
    policy = UnknownComponentPolicy.build(
        known_components_sum_mib=10000,
        base_safety_margin_percent=10.0,
        unknown_widening_multiplier=2.5,
    )
    assert policy.status == UnknownPolicyStatus.CALIBRATED
    # effective = int(10000 * (1 + (10/100) * 2.5)) = int(10000 * 1.25) = 12500
    assert policy.effective_required_mib == 12500
    assert policy.known_components_sum_mib == 10000
    assert policy.base_safety_margin_percent == 10.0
    assert policy.unknown_widening_multiplier == 2.5


def test_unknown_component_policy_build_unresolved_case() -> None:
    """`unknown_widening_multiplier is None` (TBD, ÉTAPE 3 ADR-004) ->
    status UNKNOWN_POLICY_UNRESOLVED, `effective_required_mib=None` — jamais
    une valeur par défaut implicite (ÉTAPE 4.3 §1, littéral)."""
    policy = UnknownComponentPolicy.build(
        known_components_sum_mib=10000,
        base_safety_margin_percent=10.0,
        unknown_widening_multiplier=None,
    )
    assert policy.status == UnknownPolicyStatus.UNKNOWN_POLICY_UNRESOLVED
    assert policy.effective_required_mib is None
    assert policy.unknown_widening_multiplier is None


def test_unknown_component_policy_build_unresolved_never_defaults_to_zero() -> None:
    """Garde-fou explicite : `effective_required_mib` n'est JAMAIS `0` dans
    le cas non résolu — seulement `None` (ÉTAPE 4.3 §1, littéral : « jamais
    0, jamais une valeur par défaut implicite »)."""
    policy = UnknownComponentPolicy.build(
        known_components_sum_mib=0,
        base_safety_margin_percent=10.0,
        unknown_widening_multiplier=None,
    )
    assert policy.effective_required_mib is None
    assert policy.effective_required_mib != 0


def test_unknown_component_policy_direct_pydantic_construction_still_possible_but_not_used() -> (
    None
):
    """Le constructeur Pydantic direct reste techniquement utilisable (aucun
    verrou Pydantic n'empêche l'instanciation directe — seule la CONVENTION
    contractuelle, ÉTAPE 4.3 §1, réserve `.build()` à `decision/engine.py`).
    Ce test documente cette possibilité sans l'encourager ni l'interdire
    structurellement, conformément au contrat exact."""
    policy = UnknownComponentPolicy(
        known_components_sum_mib=100,
        base_safety_margin_percent=10.0,
        unknown_widening_multiplier=None,
        status=UnknownPolicyStatus.UNKNOWN_POLICY_UNRESOLVED,
        effective_required_mib=None,
    )
    assert policy.status == UnknownPolicyStatus.UNKNOWN_POLICY_UNRESOLVED


# ---------------------------------------------------------------------------
# 7. UnknownComponentPolicy.is_eligible()
# ---------------------------------------------------------------------------


def test_unknown_component_policy_is_eligible_true_when_vram_sufficient() -> None:
    policy = UnknownComponentPolicy.build(
        known_components_sum_mib=10000,
        base_safety_margin_percent=10.0,
        unknown_widening_multiplier=2.0,
    )
    # effective = int(10000 * (1 + 0.1*2.0)) = 12000
    assert policy.effective_required_mib == 12000
    assert policy.is_eligible(vram_available_mib=12000) is True
    assert policy.is_eligible(vram_available_mib=24000) is True


def test_unknown_component_policy_is_eligible_false_when_vram_insufficient() -> None:
    policy = UnknownComponentPolicy.build(
        known_components_sum_mib=10000,
        base_safety_margin_percent=10.0,
        unknown_widening_multiplier=2.0,
    )
    assert policy.is_eligible(vram_available_mib=11999) is False


def test_unknown_component_policy_is_eligible_always_false_when_unresolved() -> None:
    """Cas 3 du contrat (ÉTAPE 4.3 §1) : `UNKNOWN_POLICY_UNRESOLVED` ->
    `is_eligible()` retourne toujours `False`, quelle que soit la VRAM
    disponible — ne jamais présumer une configuration sûre faute de
    calibration."""
    policy = UnknownComponentPolicy.build(
        known_components_sum_mib=10000,
        base_safety_margin_percent=10.0,
        unknown_widening_multiplier=None,
    )
    assert policy.is_eligible(vram_available_mib=0) is False
    assert policy.is_eligible(vram_available_mib=10**9) is False


# ---------------------------------------------------------------------------
# 8. Validation des champs de UnknownComponentPolicy
# ---------------------------------------------------------------------------


def test_unknown_component_policy_requires_status_field() -> None:
    with pytest.raises(ValidationError):
        UnknownComponentPolicy(
            known_components_sum_mib=100,
            base_safety_margin_percent=10.0,
            unknown_widening_multiplier=None,
            effective_required_mib=None,
        )  # status manquant


def test_unknown_component_policy_rejects_invalid_status_string() -> None:
    with pytest.raises(ValidationError):
        UnknownComponentPolicy(
            known_components_sum_mib=100,
            base_safety_margin_percent=10.0,
            unknown_widening_multiplier=None,
            status="NOT_A_REAL_STATUS",
            effective_required_mib=None,
        )


# ---------------------------------------------------------------------------
# 9. Sérialisation Pydantic
# ---------------------------------------------------------------------------


def test_memory_estimate_round_trip_model_dump_json() -> None:
    estimate = _minimal_estimate()
    dumped = estimate.model_dump_json()
    restored = MemoryEstimate.model_validate_json(dumped)
    assert restored == estimate


def test_memory_estimate_model_dump_is_json_serializable_stdlib() -> None:
    estimate = _minimal_estimate()
    payload = estimate.model_dump(mode="json")
    serialized = json.dumps(payload)  # ne doit lever aucune exception
    assert json.loads(serialized)["total_confidence"] == "ESTIMATED"


def test_component_estimate_round_trip() -> None:
    component = _confirmed_component()
    restored = ComponentEstimate.model_validate_json(component.model_dump_json())
    assert restored == component


def test_unknown_component_policy_round_trip_calibrated() -> None:
    policy = UnknownComponentPolicy.build(
        known_components_sum_mib=5000,
        base_safety_margin_percent=10.0,
        unknown_widening_multiplier=1.5,
    )
    restored = UnknownComponentPolicy.model_validate_json(policy.model_dump_json())
    assert restored == policy


def test_unknown_component_policy_round_trip_unresolved() -> None:
    policy = UnknownComponentPolicy.build(
        known_components_sum_mib=5000,
        base_safety_margin_percent=10.0,
        unknown_widening_multiplier=None,
    )
    restored = UnknownComponentPolicy.model_validate_json(policy.model_dump_json())
    assert restored == policy


def test_unknown_policy_status_serializes_as_plain_string_value() -> None:
    """`UnknownPolicyStatus` hérite de `str` : sérialisé comme chaîne brute."""
    policy = UnknownComponentPolicy.build(
        known_components_sum_mib=100,
        base_safety_margin_percent=10.0,
        unknown_widening_multiplier=None,
    )
    payload = policy.model_dump(mode="json")
    assert payload["status"] == "UNKNOWN_POLICY_UNRESOLVED"
    assert isinstance(payload["status"], str)
