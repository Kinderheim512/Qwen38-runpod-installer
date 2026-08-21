"""Tests unitaires — qwen38_installer.hardware.detector (ÉTAPE 5.3 §28/§29).

Tous les tests mockent les probes (`qwen38_installer.hardware.detector.probe_*`) —
aucune dépendance à RunPod, un GPU NVIDIA réel, Internet, ou CUDA.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from qwen38_installer.core.errors import HardwareError
from qwen38_installer.hardware.detector import HardwareDetector
from qwen38_installer.hardware.probes import NvidiaSmiProbeResult, NvidiaSmiStatus
from qwen38_installer.hardware.profile import GpuArchitectureFamily, GpuRaw, StorageMount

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


def _gpu(index: int, model_name: str = "NVIDIA A100", vram_free: int = 80000) -> GpuRaw:
    return GpuRaw(
        index=index,
        model_name=model_name,
        vram_total_mib=81920,
        vram_free_mib=vram_free,
        driver_version="550.90.07",
    )


def _patched_detector(*, gpu_result: NvidiaSmiProbeResult, topology: str | None = None):
    return (
        patch("qwen38_installer.hardware.detector.probe_nvidia_smi", return_value=gpu_result),
        patch(
            "qwen38_installer.hardware.detector.probe_nvidia_smi_topology", return_value=topology
        ),
        patch("qwen38_installer.hardware.detector.probe_cpu", return_value=_CPU),
        patch("qwen38_installer.hardware.detector.probe_ram", return_value=_RAM),
        patch("qwen38_installer.hardware.detector.probe_os", return_value=_OS),
        patch("qwen38_installer.hardware.detector.probe_storage", return_value=_STORAGE),
    )


def _detect_with(*, gpu_result: NvidiaSmiProbeResult, topology: str | None = None):
    patches = _patched_detector(gpu_result=gpu_result, topology=topology)
    with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
        return HardwareDetector().detect()


# ---------------------------------------------------------------------------
# toutes probes réussissent
# ---------------------------------------------------------------------------


def test_all_probes_succeed_single_gpu() -> None:
    profile = _detect_with(
        gpu_result=NvidiaSmiProbeResult(status=NvidiaSmiStatus.OK, gpus=[_gpu(0)])
    )
    assert profile.raw.cpu_model == "AMD EPYC 7763"
    assert profile.raw.ram_total_mib == 257698
    assert profile.interpreted.gpu_count == 1
    assert profile.interpreted.gpu_architecture_family == GpuArchitectureFamily.AMPERE


# ---------------------------------------------------------------------------
# une probe échoue / plusieurs probes échouent
# ---------------------------------------------------------------------------


def test_gpu_probe_command_failed_raises_hardware_error() -> None:
    with pytest.raises(HardwareError) as exc_info:
        _detect_with(
            gpu_result=NvidiaSmiProbeResult(
                status=NvidiaSmiStatus.COMMAND_FAILED, detail="driver error"
            )
        )
    assert exc_info.value.code == "HARDWARE_GPU_DETECTION_FAILED"


def test_gpu_probe_timeout_raises_hardware_error() -> None:
    with pytest.raises(HardwareError):
        _detect_with(gpu_result=NvidiaSmiProbeResult(status=NvidiaSmiStatus.TIMEOUT))


def test_gpu_probe_malformed_output_raises_hardware_error() -> None:
    with pytest.raises(HardwareError):
        _detect_with(gpu_result=NvidiaSmiProbeResult(status=NvidiaSmiStatus.MALFORMED_OUTPUT))


def test_gpu_probe_empty_output_raises_hardware_error() -> None:
    with pytest.raises(HardwareError):
        _detect_with(gpu_result=NvidiaSmiProbeResult(status=NvidiaSmiStatus.EMPTY_OUTPUT))


def test_cpu_probe_failure_propagates() -> None:
    """Une probe CPU en échec (HardwareError) n'est jamais absorbée silencieusement."""
    gpu_patch, topo_patch, _cpu_patch, ram_patch, os_patch, storage_patch = _patched_detector(
        gpu_result=NvidiaSmiProbeResult(status=NvidiaSmiStatus.NOT_FOUND)
    )
    with (
        gpu_patch,
        topo_patch,
        ram_patch,
        os_patch,
        storage_patch,
        patch(
            "qwen38_installer.hardware.detector.probe_cpu",
            side_effect=HardwareError("boom", code="HARDWARE_CPU_PROBE_UNAVAILABLE"),
        ),
        pytest.raises(HardwareError) as exc_info,
    ):
        HardwareDetector().detect()
    assert exc_info.value.code == "HARDWARE_CPU_PROBE_UNAVAILABLE"


# ---------------------------------------------------------------------------
# GPU absent
# ---------------------------------------------------------------------------


def test_gpu_absent_nvidia_smi_not_found_produces_empty_gpu_list_not_an_error() -> None:
    """ÉTAPE 5.3 §14 : nvidia-smi absent = environnement sans GPU NVIDIA, cas
    légitime — ne lève pas, produit gpus=[]."""
    profile = _detect_with(gpu_result=NvidiaSmiProbeResult(status=NvidiaSmiStatus.NOT_FOUND))
    assert profile.raw.gpus == []
    assert profile.interpreted.gpu_count == 0
    assert profile.interpreted.gpu_architecture_family == GpuArchitectureFamily.UNKNOWN


def test_gpu_absent_ok_status_empty_list_is_also_valid() -> None:
    profile = _detect_with(gpu_result=NvidiaSmiProbeResult(status=NvidiaSmiStatus.OK, gpus=[]))
    assert profile.raw.gpus == []
    assert profile.interpreted.gpu_count == 0


# ---------------------------------------------------------------------------
# CPU / RAM / storage
# ---------------------------------------------------------------------------


def test_cpu_ram_storage_values_flow_through_to_profile() -> None:
    profile = _detect_with(gpu_result=NvidiaSmiProbeResult(status=NvidiaSmiStatus.NOT_FOUND))
    assert profile.raw.cpu_core_count == 32
    assert profile.raw.cpu_thread_count == 64
    assert profile.raw.ram_available_mib == 200000
    assert profile.raw.storage == _STORAGE
    assert profile.raw.os_name == "Linux"


# ---------------------------------------------------------------------------
# informations inconnues
# ---------------------------------------------------------------------------


def test_unknown_gpu_model_yields_unknown_architecture_family() -> None:
    profile = _detect_with(
        gpu_result=NvidiaSmiProbeResult(
            status=NvidiaSmiStatus.OK, gpus=[_gpu(0, model_name="Some Future GPU X9000")]
        )
    )
    assert profile.interpreted.gpu_architecture_family == GpuArchitectureFamily.UNKNOWN
    assert profile.interpreted.fp8_native_support is False
    assert profile.interpreted.nvfp4_capable is False


# ---------------------------------------------------------------------------
# multi-GPU
# ---------------------------------------------------------------------------


def test_multi_gpu_homogeneous() -> None:
    profile = _detect_with(
        gpu_result=NvidiaSmiProbeResult(status=NvidiaSmiStatus.OK, gpus=[_gpu(0), _gpu(1)]),
        topology="GPU0\tGPU1\nGPU0\t X \tNV4\n",
    )
    assert profile.interpreted.gpu_count == 2
    assert profile.interpreted.gpu_homogeneous is True
    assert profile.interpreted.total_vram_available_mib == 160000
    assert profile.raw.multi_gpu_topology_raw is not None


def test_multi_gpu_heterogeneous_is_flagged() -> None:
    profile = _detect_with(
        gpu_result=NvidiaSmiProbeResult(
            status=NvidiaSmiStatus.OK,
            gpus=[_gpu(0, model_name="NVIDIA A100"), _gpu(1, model_name="NVIDIA H100")],
        )
    )
    assert profile.interpreted.gpu_homogeneous is False
    # Familles différentes → UNKNOWN, jamais une famille devinée arbitrairement.
    assert profile.interpreted.gpu_architecture_family == GpuArchitectureFamily.UNKNOWN


def test_single_gpu_never_queries_topology() -> None:
    """La topologie multi-GPU n'a de sens qu'à partir de 2 GPU — évite un
    appel `nvidia-smi topo -m` inutile (ÉTAPE 5.3 §33 : rester rapide)."""
    gpu_patch, topo_patch, cpu_patch, ram_patch, os_patch, storage_patch = _patched_detector(
        gpu_result=NvidiaSmiProbeResult(status=NvidiaSmiStatus.OK, gpus=[_gpu(0)])
    )
    with (
        gpu_patch,
        cpu_patch,
        ram_patch,
        os_patch,
        storage_patch,
        patch("qwen38_installer.hardware.detector.probe_nvidia_smi_topology") as topo_mock,
    ):
        HardwareDetector().detect()
        topo_mock.assert_not_called()


# ---------------------------------------------------------------------------
# résultat déterministe
# ---------------------------------------------------------------------------


def test_detection_is_deterministic_given_identical_probe_results() -> None:
    gpu_result = NvidiaSmiProbeResult(status=NvidiaSmiStatus.OK, gpus=[_gpu(0), _gpu(1)])
    profile_1 = _detect_with(gpu_result=gpu_result)
    profile_2 = _detect_with(gpu_result=gpu_result)
    assert profile_1.raw == profile_2.raw
    assert profile_1.interpreted == profile_2.interpreted


def test_detector_never_imports_business_engines() -> None:
    """Vérification structurelle complémentaire (§20) : le module n'IMPORTE
    aucun moteur métier interdit (analyse AST des imports — les mentions en
    docstring/commentaire, ex. « n'appelle jamais Compatibility Engine »,
    sont légitimes et ne doivent pas faire échouer ce test)."""
    import ast

    import qwen38_installer.hardware.detector as detector_module

    module_source = detector_module.__file__
    assert module_source is not None
    with open(module_source, encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=module_source)

    forbidden_top_level = {
        "compatibility",
        "memory",
        "decision",
        "fallback",
        "download",
        "runtime_manager",
        "registry",
    }
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            parts = node.module.split(".")
            if parts[0] == "qwen38_installer" and len(parts) > 1:
                imported.add(parts[1])
    violations = imported & forbidden_top_level
    assert not violations, f"import(s) de moteur métier interdit(s) : {violations}"
