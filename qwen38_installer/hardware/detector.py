"""qwen38_installer.hardware.detector — HardwareDetector (ÉTAPE 4.2 §5, ÉTAPE 5.3 §20).

Orchestre le pipeline :

    probes → raw snapshot → interpretation → HardwareProfile

Le Detector ne fait AUCUN appel à Compatibility Engine, Memory Engine,
Decision Engine, Fallback Engine, Download Manager, Runtime Manager (ÉTAPE
5.3 §20) — il répond uniquement à « quel hardware est présent ? » (§45).

Dépendances : `hardware.profile` (schéma pur), `hardware.probes` (collecte),
`core.errors` (`HardwareError`), bibliothèque standard/`datetime`. Aucune
dépendance vers `registry`, `compatibility`, `memory`, `decision`, `fallback`,
`download`, `runtime_manager` (ÉTAPE 5.3 §21/§24).
"""

from __future__ import annotations

from datetime import UTC, datetime

from qwen38_installer.core.errors import HardwareError
from qwen38_installer.hardware.probes import (
    DEFAULT_NVIDIA_SMI_PATH,
    DEFAULT_NVIDIA_SMI_TIMEOUT_S,
    DEFAULT_STORAGE_MOUNT_POINTS,
    NvidiaSmiStatus,
    probe_cpu,
    probe_nvidia_smi,
    probe_nvidia_smi_topology,
    probe_os,
    probe_ram,
    probe_storage,
)
from qwen38_installer.hardware.profile import (
    GpuArchitectureFamily,
    GpuRaw,
    HardwareInterpreted,
    HardwareProfile,
    HardwareRaw,
    VramSafetyClass,
)

# Correspondance modèle GPU → famille architecturale (ÉTAPE 4.2 §5/§9).
# Reconnaissance par sous-chaîne insensible à la casse sur `model_name`
# (chaîne brute `nvidia-smi`, ÉTAPE 4.2 §5). Toute correspondance absente de
# cette table retourne `GpuArchitectureFamily.UNKNOWN` — jamais une valeur
# devinée (ÉTAPE 5.3 §8/§9). Table volontairement limitée aux modèles RunPod
# les plus courants ; ne PAS être traitée comme exhaustive (TBD si un modèle
# manquant est découvert — ÉTAPE 5.3 §44).
_GPU_MODEL_ARCHITECTURE_HINTS: tuple[tuple[str, GpuArchitectureFamily], ...] = (
    ("H100", GpuArchitectureFamily.HOPPER),
    ("H200", GpuArchitectureFamily.HOPPER),
    ("H800", GpuArchitectureFamily.HOPPER),
    ("B100", GpuArchitectureFamily.BLACKWELL),
    ("B200", GpuArchitectureFamily.BLACKWELL),
    ("RTX 50", GpuArchitectureFamily.BLACKWELL),
    ("RTX 40", GpuArchitectureFamily.ADA),
    ("L40", GpuArchitectureFamily.ADA),
    ("L4", GpuArchitectureFamily.ADA),
    ("A100", GpuArchitectureFamily.AMPERE),
    ("A6000", GpuArchitectureFamily.AMPERE),
    ("A5000", GpuArchitectureFamily.AMPERE),
    ("A40", GpuArchitectureFamily.AMPERE),
    ("A30", GpuArchitectureFamily.AMPERE),
    ("A10", GpuArchitectureFamily.AMPERE),
    ("RTX 30", GpuArchitectureFamily.AMPERE),
)

# fp8 natif à partir de Ada/Hopper/Blackwell (ÉTAPE 2, non contesté par 4.2/4.3).
_FP8_NATIVE_FAMILIES = frozenset(
    {GpuArchitectureFamily.ADA, GpuArchitectureFamily.HOPPER, GpuArchitectureFamily.BLACKWELL}
)
# nvfp4 : Blackwell uniquement (ÉTAPE 2).
_NVFP4_CAPABLE_FAMILIES = frozenset({GpuArchitectureFamily.BLACKWELL})

# Seuils VRAM purement informatifs pour `VramSafetyClass` (ÉTAPE 4.2 §5 :
# « classification informative, non utilisée par Decision Engine »). Valeurs
# TBD légitimement grossières — pas une formule de marge (§10, appartient à
# Memory Engine 5.5) : uniquement un repère qualitatif pour Diagnostics/CLI.
_VRAM_SAFETY_TIGHT_MAX_MIB = 16 * 1024
_VRAM_SAFETY_STANDARD_MAX_MIB = 48 * 1024


def _classify_architecture(model_name: str) -> GpuArchitectureFamily:
    upper_name = model_name.upper()
    for hint, family in _GPU_MODEL_ARCHITECTURE_HINTS:
        if hint in upper_name:
            return family
    return GpuArchitectureFamily.UNKNOWN


def _classify_vram_safety(total_vram_available_mib: int) -> VramSafetyClass:
    if total_vram_available_mib <= _VRAM_SAFETY_TIGHT_MAX_MIB:
        return VramSafetyClass.TIGHT
    if total_vram_available_mib <= _VRAM_SAFETY_STANDARD_MAX_MIB:
        return VramSafetyClass.STANDARD
    return VramSafetyClass.GENEROUS


def _interpret(gpus: list[GpuRaw]) -> HardwareInterpreted:
    """Dérive `HardwareInterpreted` à partir des `GpuRaw` observés (ÉTAPE 5.3 §12).

    Toute valeur dérivée reste traçable comme interprétée (ce type distinct de
    `HardwareRaw`) — jamais fusionnée avec l'observation brute (ÉTAPE 5.3
    §12). Aucun calcul de mémoire pour l'inference, aucune marge, aucun
    overhead (§10/§17 — appartient à 5.5).
    """
    gpu_count = len(gpus)
    if gpu_count == 0:
        architecture_family = GpuArchitectureFamily.UNKNOWN
        gpu_homogeneous = True  # ensemble vide : vacuously homogène, aucune contradiction
        total_vram_available_mib = 0
    else:
        architectures = {_classify_architecture(g.model_name) for g in gpus}
        architecture_family = (
            next(iter(architectures)) if len(architectures) == 1 else GpuArchitectureFamily.UNKNOWN
        )
        model_names = {g.model_name for g in gpus}
        gpu_homogeneous = len(model_names) == 1
        total_vram_available_mib = sum(g.vram_free_mib for g in gpus)

    return HardwareInterpreted(
        gpu_architecture_family=architecture_family,
        fp8_native_support=architecture_family in _FP8_NATIVE_FAMILIES,
        nvfp4_capable=architecture_family in _NVFP4_CAPABLE_FAMILIES,
        gpu_count=gpu_count,
        gpu_homogeneous=gpu_homogeneous,
        total_vram_available_mib=total_vram_available_mib,
        vram_safety_class=_classify_vram_safety(total_vram_available_mib),
    )


class HardwareDetector:
    """Orchestre la détection matérielle complète (ÉTAPE 4.2 §5, ÉTAPE 5.3 §20).

    N'appelle jamais Compatibility/Memory/Decision/Fallback/Download/Runtime
    Manager (§20) — produit uniquement un `HardwareProfile`.
    """

    def __init__(
        self,
        *,
        nvidia_smi_path: str = DEFAULT_NVIDIA_SMI_PATH,
        nvidia_smi_timeout: float = DEFAULT_NVIDIA_SMI_TIMEOUT_S,
        storage_mount_points: tuple[str, ...] = DEFAULT_STORAGE_MOUNT_POINTS,
    ) -> None:
        self._nvidia_smi_path = nvidia_smi_path
        self._nvidia_smi_timeout = nvidia_smi_timeout
        self._storage_mount_points = storage_mount_points

    def detect(self) -> HardwareProfile:
        """Exécute le pipeline complet et retourne un `HardwareProfile`.

        Lève `HardwareError` si `nvidia-smi` échoue de façon non récupérable
        (`COMMAND_FAILED`, `TIMEOUT`, `MALFORMED_OUTPUT`, `EMPTY_OUTPUT`) —
        distinct de `NOT_FOUND`, qui est traité comme « environnement sans
        GPU NVIDIA » (RunPod CPU-only ou local sans pilote, cas légitime,
        ÉTAPE 5.3 §14) et produit une liste de GPU vide, PAS une erreur.
        """
        gpu_probe_result = probe_nvidia_smi(
            nvidia_smi_path=self._nvidia_smi_path, timeout=self._nvidia_smi_timeout
        )

        if gpu_probe_result.status == NvidiaSmiStatus.OK:
            gpus = gpu_probe_result.gpus
        elif gpu_probe_result.status == NvidiaSmiStatus.NOT_FOUND:
            # nvidia-smi absent : environnement sans GPU NVIDIA (pas une erreur
            # de détection en soi) — ÉTAPE 5.3 §14/§11 : distinct de « GPU=0
            # observé avec confiance », mais un pipeline d'installation doit
            # pouvoir continuer sur un système réellement sans GPU (ex.
            # diagnostics CPU-only). Représenté par une liste vide.
            gpus = []
        else:
            raise HardwareError(
                f"détection GPU non aboutie : {gpu_probe_result.status.value}",
                code="HARDWARE_GPU_DETECTION_FAILED",
                context={
                    "status": gpu_probe_result.status.value,
                    "detail": gpu_probe_result.detail,
                },
                recommended_action=(
                    "Vérifier que nvidia-smi fonctionne correctement sur ce système "
                    "(pilote NVIDIA installé, GPU non bloqué, permissions)."
                ),
            )

        multi_gpu_topology_raw = (
            probe_nvidia_smi_topology(
                nvidia_smi_path=self._nvidia_smi_path, timeout=self._nvidia_smi_timeout
            )
            if len(gpus) > 1
            else None
        )

        cpu_model, cpu_core_count, cpu_thread_count = probe_cpu()
        ram_total_mib, ram_available_mib = probe_ram()
        os_name, os_version, kernel_version = probe_os()
        storage = probe_storage(mount_points=self._storage_mount_points)

        raw = HardwareRaw(
            gpus=gpus,
            ram_total_mib=ram_total_mib,
            ram_available_mib=ram_available_mib,
            cpu_model=cpu_model,
            cpu_core_count=cpu_core_count,
            cpu_thread_count=cpu_thread_count,
            storage=storage,
            os_name=os_name,
            os_version=os_version,
            kernel_version=kernel_version,
            multi_gpu_topology_raw=multi_gpu_topology_raw,
        )
        interpreted = _interpret(gpus)

        return HardwareProfile(
            detected_at=datetime.now(UTC).isoformat(),
            raw=raw,
            interpreted=interpreted,
        )


__all__ = ["HardwareDetector"]
