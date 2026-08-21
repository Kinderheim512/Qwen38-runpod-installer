"""Tests unitaires — qwen38_installer.hardware.profile (ÉTAPE 5.3 §26).

Tous les tests sont offline (§29) : aucune dépendance à un GPU réel, RunPod,
Internet, Hugging Face, CUDA. Uniquement des instances Pydantic construites en
mémoire.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from qwen38_installer.hardware.profile import (
    GpuArchitectureFamily,
    GpuRaw,
    HardwareInterpreted,
    HardwareProfile,
    HardwareRaw,
    StorageMount,
    VramSafetyClass,
)


def _minimal_gpu(index: int = 0) -> GpuRaw:
    return GpuRaw(
        index=index,
        model_name="NVIDIA RTX A6000",
        vram_total_mib=49140,
        vram_free_mib=48000,
        driver_version="550.90.07",
    )


def _minimal_storage() -> StorageMount:
    return StorageMount(
        mount_point="/workspace",
        filesystem="ext4",
        total_bytes=1_000_000_000_000,
        free_bytes=500_000_000_000,
    )


def _minimal_raw(gpus: list[GpuRaw] | None = None) -> HardwareRaw:
    return HardwareRaw(
        gpus=gpus if gpus is not None else [_minimal_gpu()],
        ram_total_mib=257698,
        ram_available_mib=200000,
        cpu_model="AMD EPYC 7763",
        cpu_core_count=32,
        cpu_thread_count=64,
        storage=[_minimal_storage()],
        os_name="Linux",
        os_version="Ubuntu 22.04",
        kernel_version="5.15.0-100-generic",
    )


def _minimal_interpreted(gpu_count: int = 1, gpu_homogeneous: bool = True) -> HardwareInterpreted:
    return HardwareInterpreted(
        gpu_architecture_family=GpuArchitectureFamily.AMPERE,
        fp8_native_support=False,
        nvfp4_capable=False,
        gpu_count=gpu_count,
        gpu_homogeneous=gpu_homogeneous,
        total_vram_available_mib=49140,
        vram_safety_class=VramSafetyClass.STANDARD,
    )


def _minimal_profile() -> HardwareProfile:
    return HardwareProfile(
        detected_at="2026-08-20T00:00:00Z",
        raw=_minimal_raw(),
        interpreted=_minimal_interpreted(),
    )


# ---------------------------------------------------------------------------
# Profil valide / invalide
# ---------------------------------------------------------------------------


def test_minimal_valid_profile_can_be_created() -> None:
    profile = _minimal_profile()
    assert profile.schema_version == "1.0.0"  # défaut du contrat ÉTAPE 4.2 §5
    assert profile.detected_at == "2026-08-20T00:00:00Z"


def test_profile_requires_raw_and_interpreted() -> None:
    with pytest.raises(ValidationError):
        HardwareProfile(detected_at="2026-08-20T00:00:00Z")  # type: ignore[call-arg]


def test_profile_schema_version_can_be_overridden() -> None:
    profile = _minimal_profile().model_copy(update={"schema_version": "1.0.1"})
    assert profile.schema_version == "1.0.1"


# ---------------------------------------------------------------------------
# GPU valide / incomplet
# ---------------------------------------------------------------------------


def test_gpu_raw_minimal_required_fields() -> None:
    gpu = _minimal_gpu()
    assert gpu.cuda_runtime_version is None
    assert gpu.compute_capability is None
    assert gpu.pcie_generation is None
    assert gpu.pcie_lane_width is None
    assert gpu.nvlink_present is None


def test_gpu_raw_missing_required_field_raises() -> None:
    with pytest.raises(ValidationError):
        GpuRaw(index=0, model_name="x", vram_total_mib=1, vram_free_mib=1)  # type: ignore[call-arg]


def test_gpu_raw_with_all_optional_fields_populated() -> None:
    gpu = GpuRaw(
        index=0,
        model_name="NVIDIA H100",
        vram_total_mib=81920,
        vram_free_mib=80000,
        driver_version="550.90.07",
        cuda_runtime_version="12.4",
        compute_capability="9.0",
        pcie_generation=5,
        pcie_lane_width=16,
        nvlink_present=True,
    )
    assert gpu.compute_capability == "9.0"
    assert gpu.nvlink_present is True


# ---------------------------------------------------------------------------
# Hardware raw
# ---------------------------------------------------------------------------


def test_hardware_raw_with_no_gpu_is_valid() -> None:
    """Absence de GPU = liste vide, un état matériel valide (pas une erreur de schéma :
    l'absence réelle de nvidia-smi est une erreur de détection, gérée par les probes,
    pas par ce schéma — ÉTAPE 5.3 §11)."""
    raw = _minimal_raw(gpus=[])
    assert raw.gpus == []


def test_hardware_raw_multi_gpu() -> None:
    raw = _minimal_raw(gpus=[_minimal_gpu(0), _minimal_gpu(1)])
    assert len(raw.gpus) == 2
    assert [g.index for g in raw.gpus] == [0, 1]


def test_hardware_raw_multi_gpu_topology_optional() -> None:
    raw = _minimal_raw()
    assert raw.multi_gpu_topology_raw is None
    raw_with_topo = raw.model_copy(update={"multi_gpu_topology_raw": "GPU0  GPU1\nGPU0  X   NV4"})
    assert raw_with_topo.multi_gpu_topology_raw is not None


def test_hardware_raw_missing_required_field_raises() -> None:
    with pytest.raises(ValidationError):
        HardwareRaw(gpus=[])  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------


def test_storage_mount_valid() -> None:
    mount = _minimal_storage()
    assert mount.free_bytes <= mount.total_bytes


def test_storage_mount_missing_field_raises() -> None:
    with pytest.raises(ValidationError):
        StorageMount(mount_point="/workspace", filesystem="ext4")  # type: ignore[call-arg]


def test_hardware_raw_multiple_storage_mounts() -> None:
    raw = _minimal_raw().model_copy(
        update={
            "storage": [
                _minimal_storage(),
                StorageMount(
                    mount_point="/tmp",
                    filesystem="tmpfs",
                    total_bytes=1_000_000,
                    free_bytes=500_000,
                ),
            ]
        }
    )
    assert len(raw.storage) == 2


# ---------------------------------------------------------------------------
# Architecture / VRAM
# ---------------------------------------------------------------------------


def test_gpu_architecture_family_enum_values_match_contract() -> None:
    """ÉTAPE 4.2 §5 : AMPERE, ADA, HOPPER, BLACKWELL, UNKNOWN — aucune valeur ajoutée
    (ÉTAPE 5.3 §9)."""
    assert {member.value for member in GpuArchitectureFamily} == {
        "ampere",
        "ada",
        "hopper",
        "blackwell",
        "unknown",
    }


def test_vram_safety_class_enum_values_match_contract() -> None:
    """ÉTAPE 4.2 §5 : TIGHT, STANDARD, GENEROUS — aucune valeur ajoutée."""
    assert {member.value for member in VramSafetyClass} == {"tight", "standard", "generous"}


def test_gpu_architecture_family_unknown_is_a_first_class_value() -> None:
    interpreted = _minimal_interpreted().model_copy(
        update={"gpu_architecture_family": GpuArchitectureFamily.UNKNOWN}
    )
    assert interpreted.gpu_architecture_family == GpuArchitectureFamily.UNKNOWN


# ---------------------------------------------------------------------------
# Unknown / confidence / evidence
# ---------------------------------------------------------------------------


def test_optional_gpu_fields_default_to_none_never_zero_or_false() -> None:
    """UNKNOWN ≠ 0, UNKNOWN ≠ false (ÉTAPE 5.3 §8) : les champs non observés
    restent `None`, jamais une valeur substituée."""
    gpu = _minimal_gpu()
    assert gpu.cuda_runtime_version is None
    assert gpu.nvlink_present is None
    assert gpu.pcie_generation is None


def test_multi_gpu_topology_raw_none_means_not_observed_not_absent_topology() -> None:
    raw = _minimal_raw()
    assert raw.multi_gpu_topology_raw is None


def test_contract_does_not_introduce_confidence_or_evidence_wrapper() -> None:
    """ÉTAPE 4.2 §5 ne fait usage ni de `Confidence`, ni de `EvidenceLevel`, ni de
    `ValueWithConfidence[T]` pour ces schémas — vérifié structurellement pour ne pas
    inventer un champ métier non prévu (ÉTAPE 5.3 §6/§8)."""
    assert "confidence" not in GpuRaw.model_fields
    assert "confidence" not in HardwareRaw.model_fields
    assert "confidence" not in HardwareInterpreted.model_fields
    assert "confidence" not in HardwareProfile.model_fields


# ---------------------------------------------------------------------------
# Schema version
# ---------------------------------------------------------------------------


def test_schema_version_defaults_to_1_0_0() -> None:
    profile = _minimal_profile()
    assert profile.schema_version == "1.0.0"


# ---------------------------------------------------------------------------
# Sérialisation / round-trip
# ---------------------------------------------------------------------------


def test_serialization_roundtrip_preserves_data() -> None:
    profile = _minimal_profile()
    as_json = profile.model_dump_json()
    restored = HardwareProfile.model_validate_json(as_json)
    assert restored == profile


def test_deserialization_from_dict() -> None:
    profile = _minimal_profile()
    payload = profile.model_dump(mode="json")
    restored = HardwareProfile.model_validate(payload)
    assert restored == profile


def test_roundtrip_preserves_optional_none_fields() -> None:
    profile = _minimal_profile()
    payload = profile.model_dump(mode="json")
    assert payload["raw"]["gpus"][0]["cuda_runtime_version"] is None
    restored = HardwareProfile.model_validate(payload)
    assert restored.raw.gpus[0].cuda_runtime_version is None


def test_roundtrip_preserves_multi_gpu_order() -> None:
    profile = _minimal_profile().model_copy(
        update={"raw": _minimal_raw(gpus=[_minimal_gpu(0), _minimal_gpu(1), _minimal_gpu(2)])}
    )
    payload = profile.model_dump(mode="json")
    restored = HardwareProfile.model_validate(payload)
    assert [g.index for g in restored.raw.gpus] == [0, 1, 2]


# ---------------------------------------------------------------------------
# Multi-GPU (profil complet)
# ---------------------------------------------------------------------------


def test_multi_gpu_profile_heterogeneous_flagged_by_interpreted() -> None:
    """`gpu_homogeneous` est un champ déclaratif porté par `HardwareInterpreted`
    (calculé par le Detector) — ce schéma se contente de le stocker fidèlement,
    sans imposer de contrainte HARD CONSTRAINT ici (celle-ci appartient au Decision
    Engine, ÉTAPE 4.2 §5 « Règles de validation »)."""
    profile = _minimal_profile().model_copy(
        update={
            "raw": _minimal_raw(gpus=[_minimal_gpu(0), _minimal_gpu(1)]),
            "interpreted": _minimal_interpreted(gpu_count=2, gpu_homogeneous=False),
        }
    )
    assert profile.interpreted.gpu_count == 2
    assert profile.interpreted.gpu_homogeneous is False


def test_multi_gpu_profile_homogeneous() -> None:
    profile = _minimal_profile().model_copy(
        update={
            "raw": _minimal_raw(gpus=[_minimal_gpu(0), _minimal_gpu(1)]),
            "interpreted": _minimal_interpreted(gpu_count=2, gpu_homogeneous=True),
        }
    )
    assert profile.interpreted.gpu_homogeneous is True
