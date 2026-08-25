"""Tests d'intégration — pipeline complet Hardware Detection (ÉTAPE 5.3 §28/§29).

Vérifie l'orchestration probes → raw → interpretation → HardwareProfile de
bout en bout, ainsi que l'intégration avec `core.deployment_plan.DeploymentPlan`
et `registry.quantizations.schema.QuantizationDescriptor` (retypage ÉTAPE
5.3 §22/§23). 100% offline : probes système mockées.
"""

from __future__ import annotations

from unittest.mock import patch

from qwen38_installer.core.deployment_plan import DecisionField, DeploymentPlan, PlanDecision
from qwen38_installer.core.types import Confidence
from qwen38_installer.hardware.detector import HardwareDetector
from qwen38_installer.hardware.probes import NvidiaSmiProbeResult, NvidiaSmiStatus
from qwen38_installer.hardware.profile import (
    GpuArchitectureFamily,
    GpuRaw,
    HardwareProfile,
    StorageMount,
)
from qwen38_installer.memory.types import ComponentEstimate, MemoryEstimate
from qwen38_installer.registry.quantizations import QualityTier, QuantizationDescriptor

_CPU = ("AMD EPYC 7763", 32, 64)
_RAM = (257698, 200000)
_OS = ("Linux", "Ubuntu 22.04", "5.15.0-100-generic")
_STORAGE = [
    StorageMount(
        mount_point="/workspace",
        filesystem="ext4",
        total_bytes=1_000_000_000_000,
        free_bytes=500_000_000_000,
    )
]
_GPU = GpuRaw(
    index=0,
    model_name="NVIDIA A100",
    vram_total_mib=81920,
    vram_free_mib=80000,
    driver_version="550.90.07",
)


def _detect_profile() -> HardwareProfile:
    with (
        patch(
            "qwen38_installer.hardware.detector.probe_nvidia_smi",
            return_value=NvidiaSmiProbeResult(status=NvidiaSmiStatus.OK, gpus=[_GPU]),
        ),
        patch("qwen38_installer.hardware.detector.probe_nvidia_smi_topology", return_value=None),
        patch("qwen38_installer.hardware.detector.probe_cpu", return_value=_CPU),
        patch("qwen38_installer.hardware.detector.probe_ram", return_value=_RAM),
        patch("qwen38_installer.hardware.detector.probe_os", return_value=_OS),
        patch("qwen38_installer.hardware.detector.probe_storage", return_value=_STORAGE),
    ):
        return HardwareDetector().detect()


def test_end_to_end_detection_pipeline_produces_valid_profile() -> None:
    profile = _detect_profile()
    assert profile.raw.gpus[0].model_name == "NVIDIA A100"
    assert profile.interpreted.gpu_architecture_family == GpuArchitectureFamily.AMPERE
    assert profile.interpreted.gpu_count == 1


def test_detected_profile_embeds_into_deployment_plan() -> None:
    """`DeploymentPlan.hardware_snapshot` accepte directement le résultat du
    Detector, sans conversion (retypage ÉTAPE 5.3 §22)."""
    profile = _detect_profile()
    plan = DeploymentPlan(
        schema_version="1.0.0",
        plan_id="plan-integration-0001",
        created_at="2026-08-20T00:00:00Z",
        installer_version="0.0.0.dev0",
        hardware_snapshot=profile,
        decision=PlanDecision(
            backend=DecisionField[str](value="llama.cpp", source="auto"),
            backend_version_or_commit=DecisionField[str](value="fc0fe40", source="auto"),
            backend_verdict="SUPPORTED",
            model_id="qwen3.8-27b",
            model_revision=None,
            quantization_id=DecisionField[str](value="Q4_K_M", source="auto"),
            context=DecisionField[int](value=8192, source="auto"),
            kv_cache_dtype=DecisionField[str](value="f16", source="auto"),
            mtp_enabled=DecisionField[bool](value=False, source="auto"),
            vision_enabled=DecisionField[bool](value=False, source="auto"),
            tensor_parallel=DecisionField[bool](value=False, source="auto"),
            gpu_indices=[0],
        ),
        memory_estimate=MemoryEstimate(
            components={
                "gdn_state": ComponentEstimate(value_mib=None, confidence=Confidence.UNKNOWN),
            },
            total_value_mib=None,
            total_confidence=Confidence.UNKNOWN,
            safety_margin_applied_mib=0,
            unknown_components=["gdn_state"],
            assumptions=[],
        ),
        explanation="TBD",
        ports={"api": [8000]},
        storage_paths={"models": "/workspace/models"},
        environment_variables={},
        validation_plan=["level_0"],
    )
    assert (
        plan.hardware_snapshot.interpreted.gpu_architecture_family == GpuArchitectureFamily.AMPERE
    )
    # Round-trip JSON complet du plan, snapshot hardware compris.
    restored = DeploymentPlan.model_validate_json(plan.model_dump_json())
    assert restored.hardware_snapshot == profile


def test_detected_gpu_architecture_family_flows_into_quantization_descriptor() -> None:
    """`QuantizationDescriptor.gpu_architecture_required` accepte directement
    la famille dérivée par le Detector (retypage ÉTAPE 5.3 §23)."""
    profile = _detect_profile()
    quant = QuantizationDescriptor(
        schema_version="1.0.0",
        id="Q4_K_M",
        format="gguf",
        source_repository="example/repo",
        source_revision="abcdef1",
        size={"value_bytes": 1_000_000, "confidence": "ESTIMATED"},
        backend_compatible=["llama.cpp"],
        gpu_architecture_required=profile.interpreted.gpu_architecture_family,
        quality_tier=QualityTier.GOOD,
    )
    assert quant.gpu_architecture_required == GpuArchitectureFamily.AMPERE


def test_multi_run_detection_is_deterministic() -> None:
    first = _detect_profile()
    second = _detect_profile()
    assert first.raw == second.raw
    assert first.interpreted == second.interpreted
