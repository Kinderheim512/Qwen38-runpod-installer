"""Vérifie que `qwen38_installer.core` ne dépend d'aucun MOTEUR métier
(ÉTAPE 5.1 §32, clarifiée par ARCHITECTURE_DECISION_5.1A — OPTION C, ÉTAPE 5.3
HANDOFF_5.2.md instructions point 3).

Règle clarifiée (5.1A) : `core` PEUT dépendre de SCHÉMAS de données purs d'un
domaine métier (ex. `hardware/profile.py`, aucune logique, pas d'import de
`core` en retour). `core` NE DOIT JAMAIS dépendre d'un MOTEUR métier
(`*/engine.py`, `*/detector.py`, `*/probes.py`, `*/manager.py`).

Ce test vérifie les deux sens :
1. `core` n'importe aucun module de la liste noire des MOTEURS interdits ;
2. `core` n'importe, au sein du projet, que lui-même ou les SCHÉMAS
   explicitement autorisés (liste blanche, pas une règle générique
   « tout `*/types.py` ou `*/profile.py` est OK » — voir
   ARCHITECTURE_DECISION_5.1A.md §15 point 1, risque de dérive).

Version restreinte du test générique `test_no_forbidden_imports` esquissé en
ÉTAPE 4.2 §33 (qui couvre `decision`/`compatibility`/`memory`/`runtime_manager`
entre eux) : ces modules n'existent pas encore. Le test générique complet
sera réintroduit au fur et à mesure que les modules concernés seront
implémentés.
"""

import ast
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parents[2] / "qwen38_installer" / "core"

# Liste blanche explicite des modules SCHÉMAS métier autorisés depuis `core/`
# (ARCHITECTURE_DECISION_5.1A.md §13/§15 point 1 : pas une règle générique,
# un module nommé à chaque retypage). `hardware.profile` ajouté à l'ÉTAPE 5.3
# (retypage de `DeploymentPlan.hardware_snapshot`). `compatibility.types`
# ajouté à l'ÉTAPE 5.4.3 (retypage de `PlanDecision.backend_verdict`,
# Décision 10, DECISIONS_5.4.2A.md §14). `memory.types` ajouté à l'ÉTAPE
# 5.5.3B (retypage de `DeploymentPlan.memory_estimate`, champ obligatoire
# sans décision antérieure équivalente — tranché par le design non commité
# de cette étape).
ALLOWED_BUSINESS_SCHEMA_MODULES = {
    "hardware.profile",
    "compatibility.types",
    "memory.types",
}

# Modules MOTEUR toujours interdits depuis `core/`, même pour un domaine dont
# le schéma est autorisé ci-dessus (ex. `hardware.detector`/`hardware.probes`
# restent interdits alors que `hardware.profile` est autorisé ;
# `compatibility.engine` reste interdit alors que `compatibility.types` est
# autorisé depuis l'ÉTAPE 5.4.3 ; `memory.engine` reste interdit alors que
# `memory.types` est autorisé depuis l'ÉTAPE 5.5.3B).
FORBIDDEN_ENGINE_MODULES_BY_PACKAGE = {
    "hardware": {"hardware.detector", "hardware.probes"},
    "compatibility": {"compatibility.engine"},
    "memory": {"memory.engine"},
}

FORBIDDEN_TOP_LEVEL_PACKAGES = {
    "registry",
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


def _imported_qwen38_installer_modules(py_file: Path) -> set[str]:
    """Retourne les modules `qwen38_installer.<pkg>[.<sub>]` importés, tronqués
    à deux segments (`pkg.sub`) — suffisant pour distinguer `hardware.profile`
    de `hardware.detector`."""
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found |= _extract_module(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found |= _extract_module(node.module)
    return found


def _extract_module(dotted_name: str) -> set[str]:
    parts = dotted_name.split(".")
    if parts[0] != "qwen38_installer" or len(parts) < 2:
        return set()
    return {".".join(parts[1:3])} if len(parts) >= 3 else {parts[1]}


def _imported_qwen38_installer_subpackages(py_file: Path) -> set[str]:
    return {m.split(".")[0] for m in _imported_qwen38_installer_modules(py_file)}


def test_core_module_files_exist() -> None:
    assert CORE_DIR.is_dir()
    py_files = list(CORE_DIR.glob("*.py"))
    assert len(py_files) >= 5  # __init__, types, errors, events, state_machine, deployment_plan


def test_core_never_imports_forbidden_top_level_packages() -> None:
    violations: dict[str, set[str]] = {}
    for py_file in CORE_DIR.glob("*.py"):
        imported = _imported_qwen38_installer_subpackages(py_file) & FORBIDDEN_TOP_LEVEL_PACKAGES
        if imported:
            violations[py_file.name] = imported
    assert not violations, f"Import(s) interdit(s) détecté(s) dans core/ : {violations}"


def test_core_never_imports_business_engine_modules() -> None:
    """Même pour un domaine autorisé (`hardware`), les modules MOTEUR
    (`hardware.detector`, `hardware.probes`) restent strictement interdits
    depuis `core/`."""
    all_forbidden_engines: set[str] = set()
    for engines in FORBIDDEN_ENGINE_MODULES_BY_PACKAGE.values():
        all_forbidden_engines |= engines

    violations: dict[str, set[str]] = {}
    for py_file in CORE_DIR.glob("*.py"):
        imported = _imported_qwen38_installer_modules(py_file) & all_forbidden_engines
        if imported:
            violations[py_file.name] = imported
    assert not violations, f"Import(s) de moteur métier détecté(s) dans core/ : {violations}"


def test_core_only_imports_from_itself_or_allowed_business_schemas() -> None:
    """Les seuls imports internes au projet autorisés depuis `core/` visent `core`
    lui-même ou la liste blanche explicite `ALLOWED_BUSINESS_SCHEMA_MODULES`."""
    for py_file in CORE_DIR.glob("*.py"):
        modules = _imported_qwen38_installer_modules(py_file)
        for module in modules:
            top_level = module.split(".")[0]
            allowed = top_level == "core" or module in ALLOWED_BUSINESS_SCHEMA_MODULES
            assert allowed, (
                f"{py_file.name} importe {module!r}, absent de la liste blanche "
                f"ALLOWED_BUSINESS_SCHEMA_MODULES et différent de 'core'."
            )
