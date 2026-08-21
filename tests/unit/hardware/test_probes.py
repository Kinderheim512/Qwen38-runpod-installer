"""Tests unitaires — qwen38_installer.hardware.probes (ÉTAPE 5.3 §27/§29).

Tous les tests sont indépendants d'un GPU réel : les commandes système sont
mockées/injectées (`unittest.mock.patch` sur `subprocess.run`, fixtures
`tmp_path` pour `/proc/*`). Aucun test ne dépend de RunPod, d'un GPU NVIDIA
réel, d'Internet, de Hugging Face, d'un téléchargement, ou d'un runtime CUDA.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from qwen38_installer.core.errors import HardwareError
from qwen38_installer.hardware.probes import (
    NvidiaSmiStatus,
    _longest_prefix_match,
    _parse_nvidia_smi_csv_line,
    probe_cpu,
    probe_nvidia_smi,
    probe_nvidia_smi_topology,
    probe_os,
    probe_ram,
    probe_storage,
)


def _completed(
    *, returncode: int = 0, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


# ---------------------------------------------------------------------------
# 1. nvidia-smi disponible
# ---------------------------------------------------------------------------


def test_nvidia_smi_available_single_gpu() -> None:
    csv_line = "0, NVIDIA RTX A6000, 49140, 48000, 550.90.07, 8.6, 4, 16"
    with patch("subprocess.run", return_value=_completed(stdout=csv_line + "\n")):
        result = probe_nvidia_smi()
    assert result.status == NvidiaSmiStatus.OK
    assert len(result.gpus) == 1
    gpu = result.gpus[0]
    assert gpu.index == 0
    assert gpu.model_name == "NVIDIA RTX A6000"
    assert gpu.vram_total_mib == 49140
    assert gpu.vram_free_mib == 48000
    assert gpu.driver_version == "550.90.07"
    assert gpu.compute_capability == "8.6"
    assert gpu.pcie_generation == 4
    assert gpu.pcie_lane_width == 16


# ---------------------------------------------------------------------------
# 2. nvidia-smi absent
# ---------------------------------------------------------------------------


def test_nvidia_smi_not_found() -> None:
    with patch("subprocess.run", side_effect=FileNotFoundError()):
        result = probe_nvidia_smi()
    assert result.status == NvidiaSmiStatus.NOT_FOUND
    assert result.gpus == []


def test_nvidia_smi_not_found_is_distinct_from_zero_gpus() -> None:
    """ÉTAPE 5.3 §11 : nvidia-smi absent ≠ GPU=0 observé."""
    with patch("subprocess.run", side_effect=FileNotFoundError()):
        result = probe_nvidia_smi()
    assert result.status != NvidiaSmiStatus.OK


# ---------------------------------------------------------------------------
# 3. commande échouée
# ---------------------------------------------------------------------------


def test_nvidia_smi_command_failed() -> None:
    with patch("subprocess.run", return_value=_completed(returncode=1, stderr="driver error")):
        result = probe_nvidia_smi()
    assert result.status == NvidiaSmiStatus.COMMAND_FAILED
    assert result.gpus == []
    assert "driver error" in (result.detail or "")


# ---------------------------------------------------------------------------
# 4. timeout
# ---------------------------------------------------------------------------


def test_nvidia_smi_timeout() -> None:
    with patch(
        "subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="nvidia-smi", timeout=10.0)
    ):
        result = probe_nvidia_smi(timeout=10.0)
    assert result.status == NvidiaSmiStatus.TIMEOUT
    assert result.gpus == []


# ---------------------------------------------------------------------------
# 5. sortie vide
# ---------------------------------------------------------------------------


def test_nvidia_smi_empty_output() -> None:
    with patch("subprocess.run", return_value=_completed(stdout="")):
        result = probe_nvidia_smi()
    assert result.status == NvidiaSmiStatus.EMPTY_OUTPUT
    assert result.gpus == []


def test_nvidia_smi_whitespace_only_output_is_empty() -> None:
    with patch("subprocess.run", return_value=_completed(stdout="   \n  \n")):
        result = probe_nvidia_smi()
    assert result.status == NvidiaSmiStatus.EMPTY_OUTPUT


# ---------------------------------------------------------------------------
# 6. sortie invalide
# ---------------------------------------------------------------------------


def test_nvidia_smi_malformed_output_wrong_field_count() -> None:
    with patch("subprocess.run", return_value=_completed(stdout="0, NVIDIA RTX A6000\n")):
        result = probe_nvidia_smi()
    assert result.status == NvidiaSmiStatus.MALFORMED_OUTPUT
    assert result.gpus == []


def test_nvidia_smi_malformed_output_unparseable_required_field() -> None:
    csv_line = "not_an_index, NVIDIA RTX A6000, 49140, 48000, 550.90.07, 8.6, 4, 16"
    with patch("subprocess.run", return_value=_completed(stdout=csv_line + "\n")):
        result = probe_nvidia_smi()
    assert result.status == NvidiaSmiStatus.MALFORMED_OUTPUT


def test_parse_csv_line_directly_returns_none_on_malformed_line() -> None:
    assert _parse_nvidia_smi_csv_line("garbage") is None


# ---------------------------------------------------------------------------
# 7. GPU unique
# ---------------------------------------------------------------------------


def test_single_gpu_result_has_one_entry() -> None:
    csv_line = "0, NVIDIA A100, 81920, 80000, 550.90.07, 8.0, 4, 16"
    with patch("subprocess.run", return_value=_completed(stdout=csv_line + "\n")):
        result = probe_nvidia_smi()
    assert result.status == NvidiaSmiStatus.OK
    assert len(result.gpus) == 1


# ---------------------------------------------------------------------------
# 8. multi-GPU
# ---------------------------------------------------------------------------


def test_multi_gpu_result_sorted_by_index() -> None:
    # Ordre volontairement inversé dans la sortie brute pour vérifier le tri (§32).
    stdout = (
        "1, NVIDIA A100, 81920, 80000, 550.90.07, 8.0, 4, 16\n"
        "0, NVIDIA A100, 81920, 79000, 550.90.07, 8.0, 4, 16\n"
    )
    with patch("subprocess.run", return_value=_completed(stdout=stdout)):
        result = probe_nvidia_smi()
    assert result.status == NvidiaSmiStatus.OK
    assert [g.index for g in result.gpus] == [0, 1]


def test_multi_gpu_result_is_deterministic_across_calls() -> None:
    stdout = (
        "2, NVIDIA A100, 81920, 80000, 550.90.07, 8.0, 4, 16\n"
        "0, NVIDIA A100, 81920, 79000, 550.90.07, 8.0, 4, 16\n"
        "1, NVIDIA A100, 81920, 78000, 550.90.07, 8.0, 4, 16\n"
    )
    with patch("subprocess.run", return_value=_completed(stdout=stdout)):
        first = probe_nvidia_smi()
        second = probe_nvidia_smi()
    assert [g.index for g in first.gpus] == [g.index for g in second.gpus] == [0, 1, 2]


# ---------------------------------------------------------------------------
# 9. informations partielles
# ---------------------------------------------------------------------------


def test_partial_information_optional_fields_become_none() -> None:
    csv_line = "0, NVIDIA RTX A6000, 49140, 48000, 550.90.07, [N/A], [N/A], [N/A]"
    with patch("subprocess.run", return_value=_completed(stdout=csv_line + "\n")):
        result = probe_nvidia_smi()
    assert result.status == NvidiaSmiStatus.OK
    gpu = result.gpus[0]
    assert gpu.compute_capability is None
    assert gpu.pcie_generation is None
    assert gpu.pcie_lane_width is None
    # Champs non collectés par cette probe (nécessitent une commande séparée) :
    assert gpu.cuda_runtime_version is None
    assert gpu.nvlink_present is None


# ---------------------------------------------------------------------------
# Topology probe
# ---------------------------------------------------------------------------


def test_topology_probe_returns_output_on_success() -> None:
    with patch("subprocess.run", return_value=_completed(stdout="GPU0\tGPU1\nGPU0\t X \tNV4\n")):
        topo = probe_nvidia_smi_topology()
    assert topo is not None
    assert "GPU0" in topo


def test_topology_probe_returns_none_when_not_found() -> None:
    with patch("subprocess.run", side_effect=FileNotFoundError()):
        topo = probe_nvidia_smi_topology()
    assert topo is None


def test_topology_probe_returns_none_on_command_failure() -> None:
    with patch("subprocess.run", return_value=_completed(returncode=1)):
        topo = probe_nvidia_smi_topology()
    assert topo is None


def test_topology_probe_returns_none_on_timeout() -> None:
    with patch(
        "subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="nvidia-smi", timeout=10.0)
    ):
        topo = probe_nvidia_smi_topology()
    assert topo is None


# ---------------------------------------------------------------------------
# CPU probe (mock /proc/cpuinfo via tmp_path + monkeypatch)
# ---------------------------------------------------------------------------


def test_probe_cpu_parses_single_socket(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cpuinfo = tmp_path / "cpuinfo"
    cpuinfo.write_text(
        "processor\t: 0\nmodel name\t: AMD EPYC 7763\nphysical id\t: 0\ncpu cores\t: 32\n\n"
        "processor\t: 1\nmodel name\t: AMD EPYC 7763\nphysical id\t: 0\ncpu cores\t: 32\n",
        encoding="utf-8",
    )
    with patch("qwen38_installer.hardware.probes.Path") as mock_path:
        mock_path.return_value = cpuinfo
        model, cores, threads = probe_cpu()
    assert model == "AMD EPYC 7763"
    assert cores == 32
    assert threads == 2


def test_probe_cpu_raises_hardware_error_when_proc_cpuinfo_absent() -> None:
    with patch("qwen38_installer.hardware.probes.Path") as mock_path:
        mock_path.return_value.is_file.return_value = False
        with pytest.raises(HardwareError) as exc_info:
            probe_cpu()
    assert exc_info.value.code == "HARDWARE_CPU_PROBE_UNAVAILABLE"


# ---------------------------------------------------------------------------
# RAM probe
# ---------------------------------------------------------------------------


def test_probe_ram_parses_meminfo(tmp_path: Path) -> None:
    meminfo = tmp_path / "meminfo"
    meminfo.write_text(
        "MemTotal:       16384000 kB\nMemAvailable:   12288000 kB\n", encoding="utf-8"
    )
    with patch("qwen38_installer.hardware.probes.Path") as mock_path:
        mock_path.return_value = meminfo
        total, available = probe_ram()
    assert total == 16384000 // 1024
    assert available == 12288000 // 1024


def test_probe_ram_raises_hardware_error_when_proc_meminfo_absent() -> None:
    with patch("qwen38_installer.hardware.probes.Path") as mock_path:
        mock_path.return_value.is_file.return_value = False
        with pytest.raises(HardwareError) as exc_info:
            probe_ram()
    assert exc_info.value.code == "HARDWARE_RAM_PROBE_UNAVAILABLE"


# ---------------------------------------------------------------------------
# OS probe
# ---------------------------------------------------------------------------


def test_probe_os_returns_non_empty_triplet() -> None:
    os_name, os_version, kernel_version = probe_os()
    assert os_name
    assert os_version
    assert kernel_version


# ---------------------------------------------------------------------------
# Storage probe
# ---------------------------------------------------------------------------


def test_probe_storage_skips_missing_mount_points() -> None:
    mounts = probe_storage(mount_points=["/this/path/does/not/exist/at/all"])
    assert mounts == []


def test_probe_storage_collects_existing_mount_point(tmp_path: Path) -> None:
    mounts = probe_storage(mount_points=[str(tmp_path)])
    assert len(mounts) == 1
    assert mounts[0].mount_point == str(tmp_path)
    assert mounts[0].total_bytes > 0


def test_longest_prefix_match_prefers_more_specific_mount() -> None:
    fs_by_mount = {"/": "ext4", "/workspace": "xfs"}
    assert _longest_prefix_match(fs_by_mount, "/workspace/models") == "xfs"
    assert _longest_prefix_match(fs_by_mount, "/tmp") == "ext4"


def test_longest_prefix_match_returns_none_when_no_match() -> None:
    assert _longest_prefix_match({}, "/whatever") is None
