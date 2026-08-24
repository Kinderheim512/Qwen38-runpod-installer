"""Test golden — `memory/` respecte son périmètre strict (ÉTAPE 4.2 §10,
amendé par ÉTAPE 4.3 §1 ; ÉTAPE 5.5.1 (`docs/handoffs/HANDOFF_5.5.0.md`
§8/§9/§13) ; étendu en ÉTAPE 5.5.2B (`docs/handoffs/DECISIONS_5.5.2A.md`
R-5.5-1/2/3/4/14, qui prescrivent explicitement cette extension).

Vérifie structurellement (analyse statique des imports, pas seulement une
convention documentaire) que :

1. `memory/types.py` reste un SCHÉMA pur : sa seule dépendance
   `qwen38_installer.*` autorisée est `core` (`core.types`) — jamais
   `registry.*`, `hardware.*`, `decision`, `compatibility`, `download`,
   `runtime_manager`, `benchmark`, `diagnostics` (HANDOFF_5.5.0.md §10 :
   dépendances autorisées pour `memory/types.py` à cette étape).
2. `memory/engine.py` (ÉTAPE 5.5.2B) n'importe, au sein du projet, QUE
   `core`, `memory`, `registry` (R-5.5-1/R-5.5-2 : le graphe §3 — `memory
   ──▶ registry` seul — prévaut sur le pseudocode illustratif §10, donc
   `hardware.*` est EXCLU même sous forme de schéma pur, contrairement à
   `compatibility/engine.py`).
3. `memory/` (l'ensemble du sous-package, `types.py` et `engine.py`)
   n'importe jamais `decision.*` (dépendance ABSOLUE interdite,
   HANDOFF_5.5.0.md §10 : « `decision.*` — STRICTEMENT FORBIDDEN »), ni
   `compatibility.*` (absent du contrat), ni `hardware.detector`/
   `hardware.probes` (aucune détection matérielle ne doit jamais être
   déclenchée depuis `memory/`), ni `benchmark.*` (R-5.5-14, DEFERRED —
   `BenchmarkDatabase.get_calibrated` hors périmètre 5.5.2B), ni
   `hardware.profile` (R-5.5-1/2, LOCKED : retiré de la signature réelle de
   `estimate()`, contrairement à `compatibility/engine.py` qui l'autorise).
4. Aucune fonction/classe publique de `memory/types.py`/`memory/engine.py`
   ne suggère une responsabilité de décision finale, de comparaison VRAM,
   de téléchargement ou d'installation (garde-fou de nommage, même principe
   que `test_compatibility_non_responsibility.py`) ; le nom
   `hardware_usable_vram` n'apparaît nulle part dans `memory/` (R-5.5-3,
   DEFERRED à 5.6 — cette fonction n'appartient jamais à `memory/`).
5. `memory/engine.py` ne construit jamais `UnknownComponentPolicy` lui-même
   (ADR-004 : Memory Engine rapporte l'incertitude, ne décide jamais d'un
   rejet — cette construction appartient exclusivement à
   `decision/engine.py` via `.build()`, `memory/types.py` §
   docstring).
6. Aucune division par `tensor_parallel_degree` n'apparaît dans le code
   source de `memory/engine.py` (R-5.5-4 : formule de répartition
   multi-GPU BLOCKED, refus explicite implémenté à la place — garde-fou
   textuel complémentaire au test fonctionnel unitaire).

Complète (sans les dupliquer) `tests/golden/test_core_dependency_isolation.py`
et `tests/golden/test_compatibility_non_responsibility.py`, qui vérifient le
même principe pour `core`/`compatibility`.
"""

from __future__ import annotations

import ast
from pathlib import Path

MEMORY_DIR = Path(__file__).resolve().parents[2] / "qwen38_installer" / "memory"
TYPES_FILE = MEMORY_DIR / "types.py"
ENGINE_FILE = MEMORY_DIR / "engine.py"

# Seule dépendance `qwen38_installer.*` autorisée pour `memory/types.py`
# (HANDOFF_5.5.0.md §10 : « core.types (Confidence) — ALLOW »). Même patron
# que `compatibility/types.py` en 5.4.1.
ALLOWED_INTERNAL_SUBPACKAGES_FOR_TYPES = {"core"}

# Dépendances ABSOLUMENT interdites depuis tout le sous-package `memory/`
# existant à ce jour (HANDOFF_5.5.0.md §10) :
# - `decision.*` : interdiction explicite du graphe §3 ÉTAPE 4.2
#   (« memory → decision » listé comme dépendance interdite).
# - `compatibility.*` : absent du contrat, `CompatibilityResult` confirmé
#   absent de la signature `MemoryEngine.estimate()` (HANDOFF_5.5.0.md §5
#   point 5).
# `hardware.profile` n'est volontairement PAS dans cette liste : son statut
# pour un futur `memory/engine.py` est une DÉCISION REQUISE (R-5.5-1/R-5.5-2,
# 5.5.2A), pas une interdiction absolue comme `decision`/`compatibility`.
FORBIDDEN_TOP_LEVEL_PACKAGES = {
    "decision",
    "compatibility",
    "fallback",
    "download",
    "storage",
    "runtime_manager",
    "configuration",
    "validation",
    "benchmark",
    "diagnostics",
    "profiles",
    "logging",
    "security",
    "cli",
}

# Modules MOTEUR de détection matérielle, interdits en toutes circonstances
# depuis `memory/`, même principe absolu que pour `compatibility/`
# (HANDOFF_5.5.0.md §10 : « hardware.detector/hardware.probes — FORBIDDEN —
# même principe absolu que pour Compatibility »).
FORBIDDEN_HARDWARE_ENGINE_MODULES = {"hardware.detector", "hardware.probes"}

# Dépendances `qwen38_installer.*` autorisées pour `memory/engine.py`
# (R-5.5-1/R-5.5-2, LOCKED : le graphe §3 — `memory ──▶ registry` seul —
# prévaut sur le pseudocode illustratif §10, qui mentionnait `hardware`
# dans la signature sans jamais la déréférencer). Contrairement à
# `compatibility/engine.py`, `hardware.profile` (schéma pur) N'EST PAS
# autorisé ici : R-5.5-1 tranche explicitement contre son import, même sous
# `TYPE_CHECKING` (DECISIONS_5.5.2A.md R-5.5-1, « Conséquences sur les
# tests »).
ALLOWED_INTERNAL_SUBPACKAGES_FOR_ENGINE = {"core", "memory", "registry"}


def _imported_qwen38_installer_subpackages(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found |= _extract_subpackage(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found |= _extract_subpackage(node.module)
    return found


def _extract_subpackage(dotted_name: str) -> set[str]:
    parts = dotted_name.split(".")
    if parts[0] != "qwen38_installer" or len(parts) < 2:
        return set()
    return {parts[1]}


def _dotted_imports(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
    return found


def test_memory_directory_exists() -> None:
    assert MEMORY_DIR.is_dir()


def test_memory_types_module_exists() -> None:
    assert TYPES_FILE.is_file()


def test_memory_engine_module_exists() -> None:
    """ÉTAPE 5.5.2B : `memory/engine.py` est désormais implémenté — le test
    5.5.1 qui vérifiait son absence (`test_memory_engine_does_not_exist_yet`)
    a été retiré ici, conformément à sa propre docstring (« devra être
    retiré/adapté par l'étape qui l'implémente, pas silencieusement
    contourné avant »)."""
    assert ENGINE_FILE.is_file()


def test_memory_engine_module_only_imports_core_memory_registry() -> None:
    """`memory/engine.py` n'importe, au sein du projet, QUE `core`,
    `memory` (son propre package, `memory.types`), `registry` — jamais
    `hardware` (y compris `hardware.profile`, R-5.5-1/2, LOCKED), `decision`,
    `compatibility`, `benchmark` (R-5.5-14, DEFERRED), `download`,
    `runtime_manager`."""
    imported = _imported_qwen38_installer_subpackages(ENGINE_FILE)
    assert imported <= ALLOWED_INTERNAL_SUBPACKAGES_FOR_ENGINE, (
        f"memory/engine.py importe : {imported} "
        f"(seul {ALLOWED_INTERNAL_SUBPACKAGES_FOR_ENGINE} est autorisé, "
        "DECISIONS_5.5.2A.md R-5.5-1/R-5.5-2)"
    )


def test_memory_engine_never_imports_hardware_even_typing_only() -> None:
    """R-5.5-1, « Conséquences sur les tests » (LOCKED) : aucun import de
    `qwen38_installer.hardware.*`, sous aucune forme (y compris
    `TYPE_CHECKING`), dans `memory/engine.py` — le golden test d'isolation
    5.5.1 étendu explicitement à `engine.py`."""
    dotted = _dotted_imports(ENGINE_FILE)
    hardware_imports = {d for d in dotted if d.startswith("qwen38_installer.hardware")}
    assert not hardware_imports, (
        f"memory/engine.py importe hardware.* : {hardware_imports} "
        "(interdit, R-5.5-1/R-5.5-2, LOCKED)"
    )


def test_memory_engine_never_imports_benchmark() -> None:
    """R-5.5-14, DEFERRED : `BenchmarkDatabase.get_calibrated` est hors
    périmètre 5.5.2B — `memory/engine.py` n'importe jamais `benchmark.*`."""
    dotted = _dotted_imports(ENGINE_FILE)
    benchmark_imports = {d for d in dotted if d.startswith("qwen38_installer.benchmark")}
    assert not benchmark_imports, (
        f"memory/engine.py importe benchmark.* : {benchmark_imports} (interdit, R-5.5-14)"
    )


def test_memory_engine_never_names_hardware_usable_vram() -> None:
    """R-5.5-3, DEFERRED (à 5.6) : `hardware_usable_vram()` n'est ni
    importée, ni appelée, ni définie dans `memory/` — garde-fou contre une
    dérive de périmètre qui la réintroduirait par erreur."""
    source = ENGINE_FILE.read_text(encoding="utf-8")
    assert "hardware_usable_vram" not in source, (
        "memory/engine.py référence 'hardware_usable_vram' — cette fonction "
        "appartient exclusivement à decision/engine.py (R-5.5-3, DEFERRED à 5.6)"
    )


def test_memory_engine_never_constructs_unknown_component_policy() -> None:
    """ADR-004 / `memory/types.py` docstring : `UnknownComponentPolicy` est
    construite exclusivement par `decision/engine.py` via `.build()` —
    jamais par `MemoryEngine` lui-même."""
    source = ENGINE_FILE.read_text(encoding="utf-8")
    constructs_policy = (
        "UnknownComponentPolicy(" in source or "UnknownComponentPolicy.build" in source
    )
    assert not constructs_policy, (
        "memory/engine.py construit UnknownComponentPolicy — responsabilité "
        "exclusive de decision/engine.py (ADR-004)"
    )


def test_memory_engine_never_divides_by_tensor_parallel_degree() -> None:
    """R-5.5-4 (LOCKED, comportement de refus) : aucune formule de
    répartition par `tensor_parallel_degree` n'est implémentée — garde-fou
    textuel complémentaire au test fonctionnel unitaire
    (`tests/unit/memory/test_engine.py`)."""
    source = ENGINE_FILE.read_text(encoding="utf-8")
    assert "/ tensor_parallel_degree" not in source and "/tensor_parallel_degree" not in source, (
        "memory/engine.py contient une division par tensor_parallel_degree — "
        "formule de répartition multi-GPU BLOCKED (R-5.5-4), non implémentable"
    )


def test_memory_types_module_only_imports_core() -> None:
    """`memory/types.py` n'importe, au sein du projet, QUE `core`
    (`core.types`) — jamais `registry`, `hardware`, `decision`,
    `compatibility`, ni aucun autre sous-package métier (HANDOFF_5.5.0.md
    §10)."""
    imported = _imported_qwen38_installer_subpackages(TYPES_FILE)
    assert imported == ALLOWED_INTERNAL_SUBPACKAGES_FOR_TYPES, (
        f"memory/types.py importe : {imported} "
        f"(seul {ALLOWED_INTERNAL_SUBPACKAGES_FOR_TYPES} est autorisé à l'ÉTAPE 5.5.1)"
    )


def test_memory_package_never_imports_forbidden_business_packages() -> None:
    """Aucun fichier de `memory/` (existant à ce jour) n'importe `decision.*`
    (interdiction ABSOLUE, graphe §3 ÉTAPE 4.2) ni `compatibility.*` (absent
    du contrat)."""
    violations: dict[str, set[str]] = {}
    for py_file in MEMORY_DIR.glob("*.py"):
        imported = _imported_qwen38_installer_subpackages(py_file) & FORBIDDEN_TOP_LEVEL_PACKAGES
        if imported:
            violations[py_file.name] = imported
    assert not violations, f"Import(s) interdit(s) détecté(s) dans memory/ : {violations}"


def test_memory_package_never_imports_hardware_detection_engines() -> None:
    """Même si un futur retypage autorisait `hardware.profile` (schéma pur,
    R-5.5-1) pour `memory/engine.py`, `hardware.detector`/`hardware.probes`
    (le moteur de détection) doivent rester interdits en toutes circonstances
    — aucune détection matérielle ne doit jamais être déclenchée depuis
    `memory/` (HANDOFF_5.5.0.md §10)."""
    violations: dict[str, set[str]] = {}
    for py_file in MEMORY_DIR.glob("*.py"):
        dotted = _dotted_imports(py_file)
        hit = {
            m
            for m in FORBIDDEN_HARDWARE_ENGINE_MODULES
            if any(d.startswith(f"qwen38_installer.{m}") for d in dotted)
        }
        if hit:
            violations[py_file.name] = hit
    assert not violations, f"Import(s) de moteur hardware interdit(s) : {violations}"


def test_memory_types_has_no_decision_or_hardware_computation_functions() -> None:
    """Garde-fou de nommage (même principe que ÉTAPE 5.4.1 pour
    `compatibility/types.py`) : aucune fonction/classe publique de
    `memory/types.py` ne suggère une responsabilité de décision finale, de
    comparaison VRAM, de téléchargement ou d'installation — ces
    responsabilités appartiennent à `memory/engine.py` (calcul des
    composants) et `decision/engine.py` (comparaison, rejet), jamais à ce
    module de schémas."""
    import qwen38_installer.memory.engine as memory_engine
    import qwen38_installer.memory.types as memory_types

    forbidden_name_fragments = (
        "decide",
        "select_best",
        "download",
        "install",
        "check_compatibility",
        "hardware_usable_vram",
        "reject",
    )
    for module in (memory_types, memory_engine):
        public_names = [name for name in dir(module) if not name.startswith("_")]
        for name in public_names:
            lowered = name.lower()
            for fragment in forbidden_name_fragments:
                assert fragment not in lowered, (
                    f"'{name}' exposé par {module.__name__} suggère une responsabilité "
                    f"de décision finale/téléchargement/installation ('{fragment}')"
                )


def test_memory_types_has_no_price_field() -> None:
    """Même principe que `QuantizationDescriptor`/`CompatibilityResult` :
    aucun champ lié au prix/coût n'est introduit — hors périmètre de Memory
    (ÉTAPE 4.2 §10)."""
    from qwen38_installer.memory.types import (
        ComponentEstimate,
        MemoryEstimate,
        UnknownComponentPolicy,
    )

    forbidden_fragments = ("price", "cost")
    for model_cls in (ComponentEstimate, MemoryEstimate, UnknownComponentPolicy):
        for field_name in model_cls.model_fields:
            lowered = field_name.lower()
            for fragment in forbidden_fragments:
                assert fragment not in lowered, (
                    f"{model_cls.__name__}.{field_name} évoque une responsabilité hors "
                    f"périmètre Memory ('{fragment}')"
                )


def test_memory_types_has_no_ram_system_field() -> None:
    """R-5.5-7 (HANDOFF_5.5.0.md §14, RESOLVED BY EXISTING CONTRACT) : la RAM
    système (CPU) est hors périmètre de `MemoryEstimate` — absence
    délibérée, pas un TBD à combler. Vérifie qu'aucun champ nommé
    explicitement `ram_*`/`*_ram_mib` n'a été introduit par erreur."""
    from qwen38_installer.memory.types import MemoryEstimate

    for field_name in MemoryEstimate.model_fields:
        lowered = field_name.lower()
        assert "ram_" not in lowered and not lowered.endswith("_ram_mib"), (
            f"MemoryEstimate.{field_name} évoque un champ RAM système, hors périmètre "
            "de Memory (R-5.5-7, HANDOFF_5.5.0.md §14)"
        )
