"""Test golden — `memory/` respecte son périmètre strict (ÉTAPE 4.2 §10,
amendé par ÉTAPE 4.3 §1, ÉTAPE 5.5.1, `docs/handoffs/HANDOFF_5.5.0.md` §8/§9/§13).

Vérifie structurellement (analyse statique des imports, pas seulement une
convention documentaire) que :

1. `memory/types.py` reste un SCHÉMA pur : sa seule dépendance
   `qwen38_installer.*` autorisée est `core` (`core.types`) — jamais
   `registry.*`, `hardware.*`, `decision`, `compatibility`, `download`,
   `runtime_manager`, `benchmark`, `diagnostics` (HANDOFF_5.5.0.md §10 :
   dépendances autorisées pour `memory/types.py` à cette étape).
2. `memory/` (l'ensemble du sous-package existant à ce jour — `memory/engine.py`
   n'existe pas encore, ÉTAPE 5.5.2B) n'importe jamais `decision.*`
   (dépendance ABSOLUE interdite, HANDOFF_5.5.0.md §10 : « `decision.*` —
   STRICTEMENT FORBIDDEN — dépendance interdite explicite §3 »), ni
   `compatibility.*` (absent du contrat, `CompatibilityResult` confirmé
   absent de la signature `estimate()`), ni `hardware.detector`/
   `hardware.probes` (aucune détection matérielle ne doit jamais être
   déclenchée depuis `memory/`, même principe que pour `compatibility/`).
   Note : `hardware.profile` (schéma pur) n'est PAS interdit ici — son statut
   pour `memory/engine.py` reste une DÉCISION REQUISE (R-5.5-1/R-5.5-2,
   différée à 5.5.2A) ; `memory/types.py`, lui, ne l'importe pas du tout à
   cette étape (vérifié par le test 1 ci-dessus, liste blanche stricte).
3. Aucune fonction/classe publique de `memory/types.py` ne suggère une
   responsabilité de calcul mémoire final, de décision, de comparaison VRAM,
   de téléchargement ou d'installation (garde-fou de nommage, même principe
   que `test_compatibility_non_responsibility.py`).
4. Aucun `memory/engine.py` n'existe encore (périmètre strict de 5.5.1 — le
   moteur appartient à 5.5.2B, HANDOFF_5.5.0.md §16).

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


def test_memory_engine_does_not_exist_yet() -> None:
    """Périmètre strict de 5.5.1 (HANDOFF_5.5.0.md §16) : `memory/engine.py`
    appartient à 5.5.2B, pas à cette étape. Ce test échouera intentionnellement
    dès que 5.5.2B créera ce fichier — il devra alors être retiré/adapté par
    l'étape qui l'implémente, pas silencieusement contourné avant."""
    assert not ENGINE_FILE.exists(), (
        "memory/engine.py existe déjà — hors périmètre strict de l'ÉTAPE 5.5.1 "
        "(HANDOFF_5.5.0.md §16 : le moteur appartient à 5.5.2B)"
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
    public_names = [name for name in dir(memory_types) if not name.startswith("_")]
    for name in public_names:
        lowered = name.lower()
        for fragment in forbidden_name_fragments:
            assert fragment not in lowered, (
                f"'{name}' exposé par memory/types.py suggère une responsabilité "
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
