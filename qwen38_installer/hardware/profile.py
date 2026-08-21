"""qwen38_installer.hardware.profile — HardwareProfile et types associés.

Contrat de référence : ÉTAPE 4.2 §5 (« HardwareProfile »), non modifié par
ÉTAPE 4.3 (aucune occurrence de ces types dans le changelog 4.3 — vérifié par
recherche exhaustive dans etape4_3-correction-coherence.md).

------------------------------------------------------------------------
Module de schémas purs — AUCUNE dépendance vers un moteur métier
------------------------------------------------------------------------
Ce module ne définit QUE des contrats de données (Pydantic v2). Il n'importe
ni `qwen38_installer.core.deployment_plan`, ni `qwen38_installer.registry.*`,
ni aucun autre sous-package métier — uniquement la bibliothèque standard et
Pydantic (ÉTAPE 5.3 §7/§24, HANDOFF_5.2.md § Instructions pour 5.3, point 1).

`hardware/detector.py` et `hardware/probes.py` (le *moteur*) peuvent importer
ce module librement. `core/deployment_plan.py` et
`registry/quantizations/schema.py` peuvent également l'importer (ARCHITECTURE_
DECISION_5.1A.md : « core » et « registry » peuvent dépendre de schémas de
données purs, jamais de moteurs métier) — mais ce module lui-même ne doit
jamais importer en retour `core.deployment_plan` ni `registry.*` (pas de
cycle, HANDOFF_5.2.md point 1).

------------------------------------------------------------------------
UNKNOWN ≠ valeur arbitraire (ÉTAPE 5.3 §8)
------------------------------------------------------------------------
Le contrat ÉTAPE 4.2 §5 ne fait usage ni de `Confidence`, ni de
`EvidenceLevel`, ni de `ValueWithConfidence[T]` pour `GpuRaw`/`HardwareRaw`/
`StorageMount`/`HardwareInterpreted`/`HardwareProfile` — uniquement des
champs `Optional[T] = None` pour les informations non observées/non
détectables (ex. `cuda_runtime_version`, `compute_capability`,
`pcie_generation`, `multi_gpu_topology_raw`). Conformément à la règle « ne
pas ajouter de champ métier non prévu » (ÉTAPE 5.3 §6), ces trois types ne
sont PAS introduits ici : `None` représente l'absence d'observation, jamais
`0`/`False`/une valeur inventée (ÉTAPE 5.3 §8/§30).
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class StorageMount(BaseModel):
    """Point de montage de stockage observé (ÉTAPE 4.2 §5).

    Représente ce qui a été réellement observé (`df`/équivalent) — aucun
    calcul dérivé (estimation de taille de modèle, marge, etc. : ÉTAPE 5.3
    §19).
    """

    mount_point: str
    filesystem: str
    total_bytes: int
    free_bytes: int


class GpuRaw(BaseModel):
    """Un GPU tel qu'observé par les probes, sans interprétation (ÉTAPE 4.2 §5).

    `model_name` est la chaîne brute rapportée par l'outil système (ex.
    `nvidia-smi --query-gpu=name`), non normalisée — l'interprétation
    (`GpuArchitectureFamily`) est dérivée séparément par `HardwareInterpreted`
    (ÉTAPE 5.3 §12), jamais stockée ici.

    Les champs `Optional[...] = None` représentent une information non
    détectable pour CE GPU (ex. `nvlink_present` inconnu) — jamais une valeur
    par défaut arbitraire (ÉTAPE 5.3 §8).
    """

    index: int
    model_name: str
    vram_total_mib: int
    vram_free_mib: int
    driver_version: str
    cuda_runtime_version: str | None = None
    compute_capability: str | None = None
    pcie_generation: int | None = None
    pcie_lane_width: int | None = None
    nvlink_present: bool | None = None


class HardwareRaw(BaseModel):
    """Instantané brut du matériel observé (ÉTAPE 4.2 §5).

    Ne contient aucune hypothèse déguisée en observation (ÉTAPE 5.3 §11) :
    par exemple, `gpus == []` signifie explicitement « aucun GPU observé »
    (nvidia-smi absent ou GPU absent doivent être distingués au niveau des
    probes/erreurs, jamais résolus silencieusement à une liste vide qui
    masquerait la différence — voir `hardware/probes.py`).
    """

    gpus: list[GpuRaw]
    ram_total_mib: int
    ram_available_mib: int
    cpu_model: str
    cpu_core_count: int
    cpu_thread_count: int
    storage: list[StorageMount]
    os_name: str
    os_version: str
    kernel_version: str
    multi_gpu_topology_raw: str | None = None


class GpuArchitectureFamily(str, Enum):
    """Famille architecturale d'un GPU (ÉTAPE 4.2 §5).

    Abstraction volontairement grossière : ne doit jamais être confondue avec
    le nom commercial du GPU, le modèle exact, la compute capability ou la
    version CUDA (ÉTAPE 5.3 §9). Aucune valeur ajoutée au-delà de celles du
    contrat.
    """

    AMPERE = "ampere"
    ADA = "ada"
    HOPPER = "hopper"
    BLACKWELL = "blackwell"
    UNKNOWN = "unknown"


class VramSafetyClass(str, Enum):
    """Classification informative de la VRAM disponible (ÉTAPE 4.2 §5).

    Purement descriptive — non utilisée par le Decision Engine (note du
    contrat). Ne calcule et ne représente jamais : VRAM disponible pour
    inference, overhead, KV cache, activations, marge de sécurité, ou
    mémoire modèle (ÉTAPE 5.3 §10) — ces calculs appartiennent à 5.5 (Memory
    Engine).
    """

    TIGHT = "tight"
    STANDARD = "standard"
    GENEROUS = "generous"


class HardwareInterpreted(BaseModel):
    """Couche d'interprétation dérivée du `HardwareRaw` (ÉTAPE 4.2 §5).

    Calculée exclusivement par `HardwareDetector` (jamais par `decision/` ni
    `compatibility/` — règle de validation ÉTAPE 4.2 §5). `total_vram_available_
    mib` est une somme purement informative — jamais traitée comme un pool
    unique de mémoire (ÉTAPE 4.2 §5, renvoyant à ÉTAPE 3 §6).
    """

    gpu_architecture_family: GpuArchitectureFamily
    fp8_native_support: bool
    nvfp4_capable: bool
    gpu_count: int
    gpu_homogeneous: bool
    total_vram_available_mib: int
    vram_safety_class: VramSafetyClass


class HardwareProfile(BaseModel):
    """Profil matériel complet, fiable et sérialisable (ÉTAPE 4.2 §5).

    Règle de validation (ÉTAPE 4.2 §5) : `gpu_homogeneous=False` avec
    `gpu_count>1` doit systématiquement être traité comme HARD CONSTRAINT en
    aval (§10 ÉTAPE 4.2) — cette contrainte appartient au Decision Engine
    (5.6), pas à ce schéma, qui reste un contrat de données pur.

    Sérialisation (ÉTAPE 4.2 §5) : JSON, un fichier par exécution dans
    `deployment-plans/<plan_id>.hardware.json` (référencé, pas dupliqué,
    dans `DeploymentPlan.hardware_snapshot`) — mécanisme exact non tranché
    ici (appartient à `StorageManager`, ÉTAPE 5.8+, voir
    ARCHITECTURE_DECISION_5.1A.md §15 point 3).
    """

    schema_version: str = "1.0.0"
    detected_at: str
    raw: HardwareRaw
    interpreted: HardwareInterpreted


__all__ = [
    "GpuArchitectureFamily",
    "GpuRaw",
    "HardwareInterpreted",
    "HardwareProfile",
    "HardwareRaw",
    "StorageMount",
    "VramSafetyClass",
]
