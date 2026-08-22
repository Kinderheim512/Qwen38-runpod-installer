"""Test golden — `compatibility/` respecte son périmètre strict (ÉTAPE 4.2 §9,
ÉTAPE 5.4.1, `docs/handoffs/PREP_5.4.md` §5/§9/§12).

Vérifie structurellement (analyse statique des imports, pas seulement une
convention documentaire) que :

1. `compatibility/types.py` reste un SCHÉMA pur : sa seule dépendance
   `qwen38_installer.*` autorisée est `core` (`core.types`) — jamais
   `registry.*`, `hardware.*`, `decision`, `memory`, `download`,
   `runtime_manager`, `benchmark`, `diagnostics` (ÉTAPE 5.4.1, périmètre
   strict PREP-5.4-01 : Compatibility Engine ne prend ni `HardwareProfile`
   ni `QuantizationDescriptor` en entrée selon le contrat ÉTAPE 4.2 §9).
2. `compatibility/` (l'ensemble du sous-package, y compris le futur moteur
   `engine.py` de l'ÉTAPE 5.4.2) n'importe jamais `hardware.detector` ni
   `hardware.probes` (aucune détection matérielle), ni `decision`/`memory`
   (Compatibility Engine ne doit jamais devenir Decision Engine — ÉTAPE
   5.4.0 §12/§18).
3. L'API publique de `compatibility/__init__.py` ne suggère aucune
   responsabilité de décision/téléchargement/installation/calcul mémoire
   (même garde-fou de nommage que `hardware/__init__.py`, ÉTAPE 5.3 §45).

Complète (sans les dupliquer) `tests/golden/test_core_dependency_isolation.py`,
`tests/golden/test_registry_non_responsibility.py` et
`tests/golden/test_hardware_non_responsibility.py`, qui vérifient le même
principe pour `core`/`registry`/`hardware`.
"""

from __future__ import annotations

import ast
from pathlib import Path

COMPATIBILITY_DIR = Path(__file__).resolve().parents[2] / "qwen38_installer" / "compatibility"
TYPES_FILE = COMPATIBILITY_DIR / "types.py"

# Seule dépendance `qwen38_installer.*` autorisée pour `compatibility/types.py`
# (ÉTAPE 5.4.1 : « il peut dépendre de core.types »). Contrairement à
# `hardware/profile.py` (zéro dépendance interne), `compatibility/types.py`
# réutilise délibérément `core.types.EvidenceLevel` plutôt que de créer un
# second système de confiance.
ALLOWED_INTERNAL_SUBPACKAGES_FOR_TYPES = {"core"}

# Modules MOTEUR/business toujours interdits depuis tout le sous-package
# `compatibility/` (y compris le futur `engine.py`, ÉTAPE 5.4.2) — même
# liste de principe que pour `hardware`/`registry`, adaptée au périmètre
# strict de Compatibility (ÉTAPE 4.2 §9 : seul `registry.runtimes` sera
# autorisé pour `engine.py`, pas encore pertinent pour `types.py` à 5.4.1).
FORBIDDEN_TOP_LEVEL_PACKAGES = {
    "hardware",
    "memory",
    "decision",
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


def test_compatibility_directory_exists() -> None:
    assert COMPATIBILITY_DIR.is_dir()


def test_compatibility_types_module_only_imports_core() -> None:
    """`compatibility/types.py` n'importe, au sein du projet, QUE `core`
    (`core.types`) — jamais `registry`, `hardware`, ni aucun autre
    sous-package métier (ÉTAPE 5.4.1)."""
    assert TYPES_FILE.is_file()
    imported = _imported_qwen38_installer_subpackages(TYPES_FILE)
    assert imported == ALLOWED_INTERNAL_SUBPACKAGES_FOR_TYPES, (
        f"compatibility/types.py importe : {imported} "
        f"(seul {ALLOWED_INTERNAL_SUBPACKAGES_FOR_TYPES} est autorisé)"
    )


def test_compatibility_package_never_imports_forbidden_business_packages() -> None:
    violations: dict[str, set[str]] = {}
    for py_file in COMPATIBILITY_DIR.glob("*.py"):
        imported = _imported_qwen38_installer_subpackages(py_file) & FORBIDDEN_TOP_LEVEL_PACKAGES
        if imported:
            violations[py_file.name] = imported
    assert not violations, f"Import(s) interdit(s) détecté(s) dans compatibility/ : {violations}"


def test_compatibility_package_never_imports_hardware_engines_even_if_hardware_allowed_later() -> (
    None
):
    """Garde-fou dédié et explicite (ÉTAPE 5.4.0 §13/§21) : même si un futur
    retypage autorisait `hardware.profile` (schéma pur) pour
    `compatibility/`, `hardware.detector`/`hardware.probes` (le moteur de
    détection) doivent rester interdits en toutes circonstances — aucune
    détection matérielle ne doit jamais être déclenchée depuis
    `compatibility/`."""
    forbidden_engine_modules = {"hardware.detector", "hardware.probes"}
    violations: dict[str, set[str]] = {}
    for py_file in COMPATIBILITY_DIR.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        dotted_imports: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                dotted_imports.add(node.module)
            elif isinstance(node, ast.Import):
                dotted_imports.update(alias.name for alias in node.names)
        hit = {
            m
            for m in forbidden_engine_modules
            if any(d.startswith(f"qwen38_installer.{m}") for d in dotted_imports)
        }
        if hit:
            violations[py_file.name] = hit
    assert not violations, f"Import(s) de moteur hardware interdit(s) : {violations}"


def test_compatibility_public_api_has_no_decision_or_download_functions() -> None:
    """Garde-fou de nommage (même principe que ÉTAPE 5.3 §45 pour
    `hardware/__init__.py`) : l'API publique de `compatibility/__init__.py`
    ne suggère aucune capacité de décision finale/téléchargement/
    installation/calcul mémoire — Compatibility Engine ne doit jamais
    devenir Decision Engine (ÉTAPE 5.4.0 §12/§18)."""
    import qwen38_installer.compatibility as compatibility_pkg

    forbidden_name_fragments = (
        "decide",
        "download",
        "install",
        "compute_memory",
        "estimate_memory",
    )
    for name in compatibility_pkg.__all__:
        lowered = name.lower()
        for fragment in forbidden_name_fragments:
            assert fragment not in lowered, (
                f"'{name}' exposé par compatibility/__init__.py suggère une responsabilité "
                f"de décision finale/téléchargement/calcul mémoire ('{fragment}')"
            )


def test_compatibility_types_has_no_price_or_hardware_fields() -> None:
    """Vérification croisée avec `tests/unit/compatibility/test_types.py` :
    aucun des 4 types n'introduit de champ lié au hardware (VRAM, GPU, CPU,
    RAM) ni au prix — hors périmètre de Compatibility (ÉTAPE 4.2 §9)."""
    from qwen38_installer.compatibility.types import (
        CompatibilityEvidence,
        CompatibilityReason,
        CompatibilityResult,
    )

    forbidden_fragments = ("vram", "gpu", "cpu", "ram_", "price", "cost")
    for model_cls in (CompatibilityReason, CompatibilityEvidence, CompatibilityResult):
        for field_name in model_cls.model_fields:
            lowered = field_name.lower()
            for fragment in forbidden_fragments:
                assert fragment not in lowered, (
                    f"{model_cls.__name__}.{field_name} évoque une responsabilité hors "
                    f"périmètre Compatibility ('{fragment}')"
                )
