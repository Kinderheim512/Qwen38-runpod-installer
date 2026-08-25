"""Tests de core/deployment_plan.py — DeploymentPlan (ÉTAPE 4.2 §12).

`hardware_snapshot` (DeploymentPlan) est retypé `HardwareProfile` depuis
l'ÉTAPE 5.3 — ces tests utilisent désormais une vraie instance minimale de
`HardwareProfile` (voir `_minimal_hardware_profile`), plus de dict factice.

`memory_estimate` (DeploymentPlan) est retypé `MemoryEstimate` depuis
l'ÉTAPE 5.5.3B — ces tests utilisent désormais une vraie instance minimale
(voir `_minimal_memory_estimate`), plus de dict factice.

Le champ `explanation` (DeploymentPlan) reste un PLACEHOLDER `Any` — voir
l'avertissement en tête de `core/deployment_plan.py`. Ce test utilise donc
encore une valeur factice simple (str) pour ce champ, PAS une vraie
instance d'`ExplanationTrace` (qui n'existe pas encore).
`backend_verdict` (PlanDecision) est retypé `CompatibilityVerdict` depuis
l'ÉTAPE 5.4.3 — ces tests utilisent désormais une vraie valeur de l'enum
(voir `_minimal_plan_decision`)."""

import pytest
from pydantic import ValidationError
from qwen38_installer.compatibility.types import CompatibilityVerdict
from qwen38_installer.core.deployment_plan import (
    DecisionField,
    DeploymentPlan,
    FallbackAttempt,
    PlanDecision,
)
from qwen38_installer.core.types import Confidence
from qwen38_installer.hardware.profile import (
    GpuArchitectureFamily,
    GpuRaw,
    HardwareInterpreted,
    HardwareProfile,
    HardwareRaw,
    StorageMount,
    VramSafetyClass,
)
from qwen38_installer.memory.types import ComponentEstimate, MemoryEstimate


def _minimal_hardware_profile() -> HardwareProfile:
    return HardwareProfile(
        detected_at="2026-08-20T00:00:00Z",
        raw=HardwareRaw(
            gpus=[
                GpuRaw(
                    index=0,
                    model_name="NVIDIA RTX A6000",
                    vram_total_mib=49140,
                    vram_free_mib=48000,
                    driver_version="550.90.07",
                )
            ],
            ram_total_mib=257698,
            ram_available_mib=200000,
            cpu_model="AMD EPYC 7763",
            cpu_core_count=32,
            cpu_thread_count=64,
            storage=[
                StorageMount(
                    mount_point="/workspace",
                    filesystem="ext4",
                    total_bytes=1_000_000_000_000,
                    free_bytes=500_000_000_000,
                )
            ],
            os_name="Linux",
            os_version="Ubuntu 22.04",
            kernel_version="5.15.0-100-generic",
        ),
        interpreted=HardwareInterpreted(
            gpu_architecture_family=GpuArchitectureFamily.AMPERE,
            fp8_native_support=False,
            nvfp4_capable=False,
            gpu_count=1,
            gpu_homogeneous=True,
            total_vram_available_mib=49140,
            vram_safety_class=VramSafetyClass.STANDARD,
        ),
    )


def _minimal_memory_estimate() -> MemoryEstimate:
    """Reflète le cas nominal actuel réel de `MemoryEngine.estimate()`
    (ÉTAPE 5.5.2B) : `total_value_mib=None`, `total_confidence=UNKNOWN` —
    un `MemoryEstimate` parfaitement valide, pas un cas limite."""
    return MemoryEstimate(
        components={
            "gdn_state": ComponentEstimate(value_mib=None, confidence=Confidence.UNKNOWN),
        },
        total_value_mib=None,
        total_confidence=Confidence.UNKNOWN,
        safety_margin_applied_mib=0,
        unknown_components=["gdn_state"],
        assumptions=[],
    )


def _minimal_plan_decision() -> PlanDecision:
    return PlanDecision(
        backend=DecisionField[str](value="llama.cpp", source="auto"),
        backend_version_or_commit=DecisionField[str](value="fc0fe40", source="auto"),
        backend_verdict=CompatibilityVerdict.SUPPORTED,
        model_id="qwen3.8-27b",
        model_revision=None,
        quantization_id=DecisionField[str](value="Q4_K_M", source="auto"),
        context=DecisionField[int](value=8192, source="auto"),
        kv_cache_dtype=DecisionField[str](value="f16", source="auto"),
        mtp_enabled=DecisionField[bool](value=False, source="auto"),
        vision_enabled=DecisionField[bool](value=False, source="auto"),
        tensor_parallel=DecisionField[bool](value=False, source="auto"),
        gpu_indices=[0],
    )


def _minimal_plan() -> DeploymentPlan:
    return DeploymentPlan(
        schema_version="1.0.0",
        plan_id="plan-0001",
        created_at="2026-08-16T00:00:00Z",
        installer_version="0.0.0.dev0",
        hardware_snapshot=_minimal_hardware_profile(),
        decision=_minimal_plan_decision(),
        memory_estimate=_minimal_memory_estimate(),
        explanation="TBD",  # PLACEHOLDER — sera ExplanationTrace (5.2+)
        ports={"api": [8000]},
        storage_paths={"models": "/workspace/models"},
        environment_variables={},
        validation_plan=["level_0", "level_1"],
    )


def test_minimal_valid_plan_can_be_created() -> None:
    plan = _minimal_plan()
    assert plan.plan_id == "plan-0001"
    assert plan.schema_version == "1.0.0"
    assert plan.fallback_history == []
    assert plan.benchmark_plan is None


def test_complete_plan_with_fallback_history_and_benchmark_plan() -> None:
    plan = _minimal_plan()
    plan = plan.model_copy(
        update={
            "fallback_history": [
                FallbackAttempt(
                    attempted_plan_summary="vLLM / Q8 / ctx=16384",
                    failure_reason="OOM",
                    timestamp="2026-08-16T00:01:00Z",
                )
            ],
            "benchmark_plan": {"tokens_per_second_target": None},
        }
    )
    assert len(plan.fallback_history) == 1
    assert plan.fallback_history[0].failure_reason == "OOM"
    assert plan.benchmark_plan == {"tokens_per_second_target": None}


def test_plan_decision_requires_all_mandatory_fields() -> None:
    with pytest.raises(ValidationError):
        PlanDecision(model_id="qwen3.8-27b")  # type: ignore[call-arg]


def test_deployment_plan_requires_schema_version() -> None:
    with pytest.raises(ValidationError):
        DeploymentPlan(
            plan_id="p",
            created_at="t",
            installer_version="v",
            hardware_snapshot=_minimal_hardware_profile(),
            decision=_minimal_plan_decision(),
            memory_estimate=_minimal_memory_estimate(),
            explanation="TBD",
            ports={},
            storage_paths={},
            environment_variables={},
            validation_plan=[],
        )  # type: ignore[call-arg]


def test_serialization_roundtrip_preserves_data() -> None:
    plan = _minimal_plan()
    as_json = plan.model_dump_json()
    restored = DeploymentPlan.model_validate_json(as_json)
    assert restored == plan
    assert restored.decision.backend.value == "llama.cpp"


def test_deserialization_from_dict() -> None:
    plan = _minimal_plan()
    payload = plan.model_dump(mode="json")
    restored = DeploymentPlan.model_validate(payload)
    assert restored.plan_id == plan.plan_id


def test_nested_models_are_preserved_through_serialization() -> None:
    plan = _minimal_plan()
    payload = plan.model_dump()
    assert payload["decision"]["backend"]["value"] == "llama.cpp"
    assert payload["decision"]["backend"]["source"] == "auto"


def test_optional_fields_default_correctly() -> None:
    plan = _minimal_plan()
    assert plan.decision.model_revision is None
    assert plan.benchmark_plan is None


def test_environment_variables_field_is_a_plain_dict_not_validated_for_secrets() -> None:
    """Le masquage/interdiction de secrets appartient à Security avant save()
    (ÉTAPE 4.2 §12) — DeploymentPlan lui-même ne doit pas ajouter de contrainte
    métier à ce sujet (ÉTAPE 5.1 §23)."""
    plan = _minimal_plan().model_copy(
        update={"environment_variables": {"HF_TOKEN": "peut être n'importe quoi ici"}}
    )
    assert plan.environment_variables["HF_TOKEN"] == "peut être n'importe quoi ici"


def test_deployment_plan_does_not_reject_unrelated_business_constraints() -> None:
    """DeploymentPlan valide la structure, pas la compatibilité matérielle —
    ex. un contexte négatif n'est PAS un cas testé ici volontairement, car le
    contrat ÉTAPE 4.2 §12 ne déclare aucune contrainte de positivité sur
    `context` à ce niveau (cette règle, si elle existe, appartient au
    Decision/Compatibility Engine, ÉTAPE 5.1 §23)."""
    plan = _minimal_plan()
    assert plan.decision.context.value == 8192


def test_memory_estimate_accepts_unknown_total_confidence() -> None:
    """Cas nominal actuel réel de `MemoryEngine.estimate()` (ÉTAPE 5.5.2B) :
    `total_value_mib=None`, `total_confidence=Confidence.UNKNOWN` est un
    `MemoryEstimate` parfaitement valide, pas un cas limite — doit être
    accepté sans erreur par `DeploymentPlan` (ÉTAPE 5.5.3B)."""
    plan = _minimal_plan()
    assert plan.memory_estimate.total_value_mib is None
    assert plan.memory_estimate.total_confidence == Confidence.UNKNOWN


def test_memory_estimate_is_mandatory() -> None:
    """`DeploymentPlan.memory_estimate` est obligatoire depuis l'ÉTAPE
    5.5.3B (décision opérateur, aucun défaut, aucun `Optional`) — omettre
    ce champ doit lever `ValidationError`."""
    with pytest.raises(ValidationError):
        DeploymentPlan(
            schema_version="1.0.0",
            plan_id="p",
            created_at="t",
            installer_version="v",
            hardware_snapshot=_minimal_hardware_profile(),
            decision=_minimal_plan_decision(),
            explanation="TBD",
            ports={},
            storage_paths={},
            environment_variables={},
            validation_plan=[],
        )  # type: ignore[call-arg]


def test_memory_estimate_rejects_none() -> None:
    """`memory_estimate: MemoryEstimate` n'accepte pas `None` — pas de
    `Optional`/`| None` (décision opérateur, ÉTAPE 5.5.3B)."""
    with pytest.raises(ValidationError):
        DeploymentPlan(
            schema_version="1.0.0",
            plan_id="p",
            created_at="t",
            installer_version="v",
            hardware_snapshot=_minimal_hardware_profile(),
            decision=_minimal_plan_decision(),
            memory_estimate=None,  # type: ignore[arg-type]
            explanation="TBD",
            ports={},
            storage_paths={},
            environment_variables={},
            validation_plan=[],
        )
