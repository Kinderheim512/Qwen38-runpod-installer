"""qwen38_installer.hardware.probes — collecte brute du matériel (ÉTAPE 4.2 §5, ÉTAPE 5.3 §13-19).

Responsabilité UNIQUE : COLLECTER. Ce module ne choisit jamais un modèle, une
quantization, un runtime ; ne calcule jamais de mémoire nécessaire ; ne fait
ni benchmark, ni téléchargement, ni installation (ÉTAPE 5.3 §13).

Tous les appels `subprocess` du projet pour la détection matérielle sont
centralisés ici (ÉTAPE 4.2 §1, ÉTAPE 5.3 §15) : arguments explicites, jamais
`shell=True`, timeout systématique, erreurs contrôlées. Aucune commande
système n'est jamais construite à partir d'une entrée utilisateur, d'un
modèle/URL Registry, ou d'un texte non fiable (ÉTAPE 5.3 §15/§34) — seuls des
argv fixes, connus à l'écriture du code, sont exécutés.

Dépendances : `hardware.profile` (schéma pur), `core.errors`
(`HardwareError`), bibliothèque standard uniquement (`subprocess`, `pathlib`,
`platform`). Aucune dépendance vers `registry`, `compatibility`, `memory`,
`decision` (ÉTAPE 5.3 §24).
"""

from __future__ import annotations

import platform
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from qwen38_installer.core.errors import HardwareError
from qwen38_installer.hardware.profile import GpuRaw, StorageMount

DEFAULT_NVIDIA_SMI_TIMEOUT_S = 10.0
DEFAULT_NVIDIA_SMI_PATH = "nvidia-smi"

# Points de montage typiques d'un pod RunPod (ÉTAPE 2/3, repris ici comme
# valeurs par défaut du Detector) — un mount absent est simplement omis du
# résultat (§19 : ne pas transformer 5.3 en outil général d'inventaire, ne
# pas inventer un mount qui n'existe pas sur CE système).
DEFAULT_STORAGE_MOUNT_POINTS: tuple[str, ...] = ("/", "/workspace")

_NVIDIA_SMI_QUERY_FIELDS = (
    "index",
    "name",
    "memory.total",
    "memory.free",
    "driver_version",
    "compute_cap",
    "pcie.link.gen.current",
    "pcie.link.width.current",
)


class NvidiaSmiStatus(str, Enum):
    """Statut d'exécution de la probe `nvidia-smi` (ÉTAPE 5.3 §14/§27).

    Distingue explicitement « nvidia-smi absent » de « aucun GPU observé »
    (ÉTAPE 5.3 §11) : seul `OK` avec `gpus == []` doit être interprété comme
    « système réellement sans GPU » par le Detector ; tout autre statut est
    une détection manquante/erreur contrôlée.
    """

    OK = "OK"
    NOT_FOUND = "NOT_FOUND"
    COMMAND_FAILED = "COMMAND_FAILED"
    TIMEOUT = "TIMEOUT"
    EMPTY_OUTPUT = "EMPTY_OUTPUT"
    MALFORMED_OUTPUT = "MALFORMED_OUTPUT"


@dataclass(frozen=True)
class NvidiaSmiProbeResult:
    """Résultat structuré de la probe `nvidia-smi --query-gpu` (ÉTAPE 5.3 §14).

    `gpus` n'est fiable que si `status == NvidiaSmiStatus.OK` — dans tous les
    autres cas, la liste est vide et ne doit JAMAIS être interprétée comme
    « 0 GPU observé » (ÉTAPE 5.3 §11), mais comme une détection non aboutie.
    """

    status: NvidiaSmiStatus
    gpus: list[GpuRaw] = field(default_factory=list)
    detail: str | None = None


def _run_command(argv: Sequence[str], *, timeout: float) -> subprocess.CompletedProcess[str] | None:
    """Exécute une commande fixe (argv explicite, jamais `shell=True`) et retourne
    le résultat, ou `None` si l'exécutable est introuvable.

    Ne lève jamais pour un timeout ou un code de retour non nul — ce sont des
    états contrôlés que l'appelant doit interpréter explicitement (ÉTAPE 5.3
    §15/§31), pas des exceptions non gérées.
    """
    try:
        return subprocess.run(  # noqa: S603 — argv fixe, jamais shell=True (ÉTAPE 5.3 §15)
            list(argv),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        return None


def _parse_optional_int(raw: str) -> int | None:
    stripped = raw.strip()
    if not stripped or stripped.upper() in {"[N/A]", "N/A"}:
        return None
    try:
        return int(stripped)
    except ValueError:
        return None


def _parse_required_int(raw: str) -> int | None:
    """Comme `_parse_optional_int`, mais l'absence de valeur signale une ligne
    malformée pour un champ requis de `GpuRaw` (ex. `vram_total_mib`) — le
    résultat `None` doit faire échouer le parsing de CETTE ligne, jamais être
    substitué par `0` (ÉTAPE 5.3 §8/§11)."""
    return _parse_optional_int(raw)


def _parse_optional_str(raw: str) -> str | None:
    stripped = raw.strip()
    if not stripped or stripped.upper() in {"[N/A]", "N/A"}:
        return None
    return stripped


def _parse_nvidia_smi_csv_line(line: str) -> GpuRaw | None:
    """Parse une ligne CSV `nvidia-smi --query-gpu=... --format=csv,noheader,nounits`.

    Retourne `None` si la ligne est malformée (nombre de champs incorrect, ou
    un champ REQUIS de `GpuRaw` non interprétable) — l'appelant traite alors
    la sortie globale comme `MALFORMED_OUTPUT` (ÉTAPE 5.3 §14/§27), plutôt que
    de fabriquer un `GpuRaw` partiellement inventé.
    """
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != len(_NVIDIA_SMI_QUERY_FIELDS):
        return None

    index_raw, name, vram_total_raw, vram_free_raw, driver, compute_cap, pcie_gen, pcie_width = (
        parts
    )

    index = _parse_required_int(index_raw)
    vram_total = _parse_required_int(vram_total_raw)
    vram_free = _parse_required_int(vram_free_raw)
    name = _parse_optional_str(name) or ""
    driver = _parse_optional_str(driver) or ""

    if index is None or vram_total is None or vram_free is None or not name or not driver:
        return None

    return GpuRaw(
        index=index,
        model_name=name,
        vram_total_mib=vram_total,
        vram_free_mib=vram_free,
        driver_version=driver,
        # `cuda_runtime_version` n'est pas exposé par `--query-gpu` (nécessite un
        # parsing distinct de l'en-tête `nvidia-smi -q`, hors périmètre 5.3 —
        # laissé `None`, TBD, plutôt qu'une valeur devinée, ÉTAPE 5.3 §8/§44).
        cuda_runtime_version=None,
        compute_capability=_parse_optional_str(compute_cap),
        pcie_generation=_parse_optional_int(pcie_gen),
        pcie_lane_width=_parse_optional_int(pcie_width),
        # `nvlink_present` nécessite une commande séparée (`nvidia-smi nvlink -s`)
        # non implémentée en 5.3 — laissé `None`, TBD (ÉTAPE 5.3 §8/§44).
        nvlink_present=None,
    )


def probe_nvidia_smi(
    *,
    nvidia_smi_path: str = DEFAULT_NVIDIA_SMI_PATH,
    timeout: float = DEFAULT_NVIDIA_SMI_TIMEOUT_S,
) -> NvidiaSmiProbeResult:
    """Interroge `nvidia-smi --query-gpu=...` pour la liste des GPU (ÉTAPE 4.2 §14).

    Gère explicitement (ÉTAPE 5.3 §14/§27) : `nvidia-smi` absent, commande en
    erreur, timeout, sortie vide, sortie malformée, GPU absent (liste vide
    avec `status=OK`), GPU unique, plusieurs GPU, informations partielles
    (champs optionnels non rapportés par le driver → `None`, pas `0`).

    Le résultat est trié par `index` croissant pour garantir un ordre stable
    et déterministe (ÉTAPE 5.3 §32), indépendant de l'ordre retourné par le
    driver.
    """
    argv = [
        nvidia_smi_path,
        f"--query-gpu={','.join(_NVIDIA_SMI_QUERY_FIELDS)}",
        "--format=csv,noheader,nounits",
    ]
    try:
        result = _run_command(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        return NvidiaSmiProbeResult(
            status=NvidiaSmiStatus.TIMEOUT,
            detail=f"{nvidia_smi_path} n'a pas répondu sous {timeout}s",
        )

    if result is None:
        return NvidiaSmiProbeResult(
            status=NvidiaSmiStatus.NOT_FOUND,
            detail=f"exécutable introuvable : {nvidia_smi_path}",
        )

    if result.returncode != 0:
        return NvidiaSmiProbeResult(
            status=NvidiaSmiStatus.COMMAND_FAILED,
            detail=(result.stderr or result.stdout or "").strip() or f"code {result.returncode}",
        )

    stdout = result.stdout or ""
    lines = [line for line in stdout.splitlines() if line.strip()]
    if not lines:
        # Sortie vide MAIS commande réussie (code 0) : cas distinct de « aucun
        # GPU présent » — un driver fonctionnel avec 0 GPU rapporterait
        # normalement une erreur de commande, pas un succès vide (ÉTAPE 5.3
        # §14/§27) ; traité prudemment comme une sortie vide, pas comme
        # `gpus=[]` observé avec confiance.
        return NvidiaSmiProbeResult(status=NvidiaSmiStatus.EMPTY_OUTPUT, detail="sortie vide")

    gpus: list[GpuRaw] = []
    for line in lines:
        parsed = _parse_nvidia_smi_csv_line(line)
        if parsed is None:
            return NvidiaSmiProbeResult(
                status=NvidiaSmiStatus.MALFORMED_OUTPUT,
                detail=f"ligne CSV non interprétable : {line!r}",
            )
        gpus.append(parsed)

    gpus.sort(key=lambda g: g.index)
    return NvidiaSmiProbeResult(status=NvidiaSmiStatus.OK, gpus=gpus)


def probe_nvidia_smi_topology(
    *,
    nvidia_smi_path: str = DEFAULT_NVIDIA_SMI_PATH,
    timeout: float = DEFAULT_NVIDIA_SMI_TIMEOUT_S,
) -> str | None:
    """Interroge `nvidia-smi topo -m` (topologie multi-GPU brute, ÉTAPE 4.2 §5).

    Purement informatif (`HardwareRaw.multi_gpu_topology_raw`) : retourne
    `None` si l'outil est absent, échoue, ou dépasse le timeout — jamais une
    chaîne inventée (ÉTAPE 5.3 §8/§16).
    """
    argv = [nvidia_smi_path, "topo", "-m"]
    try:
        result = _run_command(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    if result is None or result.returncode != 0:
        return None
    stdout = (result.stdout or "").strip()
    return stdout or None


def probe_cpu() -> tuple[str, int, int]:
    """Collecte `(cpu_model, cpu_core_count, cpu_thread_count)` depuis `/proc/cpuinfo`
    (ÉTAPE 4.2 §5, ÉTAPE 5.3 §18).

    Best-effort documenté : `cpu_core_count` est la somme des champs
    `cpu cores` par `physical id` distinct (cœurs physiques, hyperthreading
    exclu) ; `cpu_thread_count` est le nombre d'entrées `processor` (cœurs
    logiques). Sur un système RunPod/Linux typique (seule cible supportée,
    ÉTAPE 4.2 §1), `/proc/cpuinfo` est toujours présent — son absence lève
    `HardwareError` (erreur contrôlée, ÉTAPE 5.3 §31), pas une valeur
    inventée.
    """
    cpuinfo_path = Path("/proc/cpuinfo")
    if not cpuinfo_path.is_file():
        raise HardwareError(
            "/proc/cpuinfo introuvable — cible non-Linux non supportée (ÉTAPE 4.2 §1)",
            code="HARDWARE_CPU_PROBE_UNAVAILABLE",
            context={"path": str(cpuinfo_path)},
            recommended_action="Exécuter sur un système Linux (seule cible supportée).",
        )

    text = cpuinfo_path.read_text(encoding="utf-8")
    model_name: str | None = None
    thread_count = 0
    cores_by_physical_id: dict[str, int] = {}
    current_physical_id: str | None = None

    for raw_line in text.splitlines():
        if ":" not in raw_line:
            continue
        key, _, value = raw_line.partition(":")
        key = key.strip()
        value = value.strip()
        if key == "processor":
            thread_count += 1
        elif key == "model name" and model_name is None:
            model_name = value
        elif key == "physical id":
            current_physical_id = value
        elif key == "cpu cores" and current_physical_id is not None:
            cores_by_physical_id.setdefault(current_physical_id, int(value))

    core_count = sum(cores_by_physical_id.values()) if cores_by_physical_id else thread_count
    if model_name is None or thread_count == 0:
        raise HardwareError(
            "/proc/cpuinfo présent mais sans champ 'model name'/'processor' exploitable",
            code="HARDWARE_CPU_PROBE_MALFORMED",
            context={"path": str(cpuinfo_path)},
            recommended_action="Vérifier le format de /proc/cpuinfo sur ce système.",
        )
    return model_name, core_count, thread_count


def probe_ram() -> tuple[int, int]:
    """Collecte `(ram_total_mib, ram_available_mib)` depuis `/proc/meminfo`
    (ÉTAPE 4.2 §5, ÉTAPE 5.3 §18)."""
    meminfo_path = Path("/proc/meminfo")
    if not meminfo_path.is_file():
        raise HardwareError(
            "/proc/meminfo introuvable — cible non-Linux non supportée (ÉTAPE 4.2 §1)",
            code="HARDWARE_RAM_PROBE_UNAVAILABLE",
            context={"path": str(meminfo_path)},
            recommended_action="Exécuter sur un système Linux (seule cible supportée).",
        )

    values_kib: dict[str, int] = {}
    for raw_line in meminfo_path.read_text(encoding="utf-8").splitlines():
        if ":" not in raw_line:
            continue
        key, _, rest = raw_line.partition(":")
        digits = "".join(ch for ch in rest if ch.isdigit())
        if digits:
            values_kib[key.strip()] = int(digits)

    if "MemTotal" not in values_kib or "MemAvailable" not in values_kib:
        raise HardwareError(
            "/proc/meminfo présent mais sans MemTotal/MemAvailable exploitable",
            code="HARDWARE_RAM_PROBE_MALFORMED",
            context={"path": str(meminfo_path)},
            recommended_action="Vérifier le format de /proc/meminfo sur ce système.",
        )
    ram_total_mib = values_kib["MemTotal"] // 1024
    ram_available_mib = values_kib["MemAvailable"] // 1024
    return ram_total_mib, ram_available_mib


def probe_os() -> tuple[str, str, str]:
    """Collecte `(os_name, os_version, kernel_version)` via le module standard
    `platform` et `/etc/os-release` (ÉTAPE 4.2 §5, ÉTAPE 5.3 §18)."""
    os_name = platform.system() or "unknown"
    kernel_version = platform.release() or "unknown"

    os_version = platform.version() or "unknown"
    os_release_path = Path("/etc/os-release")
    if os_release_path.is_file():
        for raw_line in os_release_path.read_text(encoding="utf-8").splitlines():
            if raw_line.startswith("PRETTY_NAME="):
                os_version = raw_line.split("=", 1)[1].strip().strip('"')
                break
    return os_name, os_version, kernel_version


def probe_storage(
    mount_points: Sequence[str] = DEFAULT_STORAGE_MOUNT_POINTS,
) -> list[StorageMount]:
    """Collecte l'espace disque des points de montage candidats (ÉTAPE 4.2 §5,
    ÉTAPE 5.3 §19).

    Un point de montage candidat absent du système (ex. `/workspace` hors
    RunPod) est silencieusement omis du résultat — ce n'est pas une erreur,
    5.3 ne devant pas devenir un outil général d'inventaire système (§19).
    Le type de système de fichiers est lu depuis `/proc/mounts` (correspondance
    de préfixe la plus longue) ; `"unknown"` si non déterminable.
    """
    import shutil

    fs_by_mount = _read_proc_mounts_filesystems()
    mounts: list[StorageMount] = []
    for mount_point in mount_points:
        path = Path(mount_point)
        if not path.exists():
            continue
        usage = shutil.disk_usage(mount_point)
        filesystem = _longest_prefix_match(fs_by_mount, mount_point) or "unknown"
        mounts.append(
            StorageMount(
                mount_point=mount_point,
                filesystem=filesystem,
                total_bytes=usage.total,
                free_bytes=usage.free,
            )
        )
    return mounts


def _read_proc_mounts_filesystems() -> dict[str, str]:
    proc_mounts_path = Path("/proc/mounts")
    if not proc_mounts_path.is_file():
        return {}
    result: dict[str, str] = {}
    for raw_line in proc_mounts_path.read_text(encoding="utf-8").splitlines():
        fields = raw_line.split()
        if len(fields) >= 3:
            _device, mount_point, filesystem = fields[0], fields[1], fields[2]
            result[mount_point] = filesystem
    return result


def _longest_prefix_match(fs_by_mount: dict[str, str], mount_point: str) -> str | None:
    candidates = [
        m for m in fs_by_mount if mount_point == m or mount_point.startswith(m.rstrip("/") + "/")
    ]
    if not candidates:
        return fs_by_mount.get(mount_point)
    best = max(candidates, key=len)
    return fs_by_mount[best]


__all__ = [
    "DEFAULT_NVIDIA_SMI_PATH",
    "DEFAULT_NVIDIA_SMI_TIMEOUT_S",
    "DEFAULT_STORAGE_MOUNT_POINTS",
    "NvidiaSmiProbeResult",
    "NvidiaSmiStatus",
    "probe_cpu",
    "probe_nvidia_smi",
    "probe_nvidia_smi_topology",
    "probe_os",
    "probe_ram",
    "probe_storage",
]
