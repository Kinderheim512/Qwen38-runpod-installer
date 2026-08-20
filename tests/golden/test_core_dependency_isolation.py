"""Vérifie que `qwen38_installer.core` ne dépend d'aucun module métier
(ÉTAPE 5.1 §32 : « C'est CRITIQUE »).

Version restreinte du test générique `test_no_forbidden_imports` esquissé en
ÉTAPE 4.2 §33 (qui couvre `decision`/`compatibility`/`memory`/`runtime_manager`
entre eux) : ces modules n'existent pas encore, seul `core` peut être vérifié
à l'ÉTAPE 5.1. Le test générique complet sera réintroduit au fur et à mesure
que les modules concernés seront implémentés.
"""

import ast
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parents[2] / "qwen38_installer" / "core"

FORBIDDEN_TOP_LEVEL_PACKAGES = {
    "hardware",
    "registry",
    "compatibility",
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


def test_core_module_files_exist() -> None:
    assert CORE_DIR.is_dir()
    py_files = list(CORE_DIR.glob("*.py"))
    assert len(py_files) >= 5  # __init__, types, errors, events, state_machine, deployment_plan


def test_core_never_imports_forbidden_business_packages() -> None:
    violations: dict[str, set[str]] = {}
    for py_file in CORE_DIR.glob("*.py"):
        imported = _imported_qwen38_installer_subpackages(py_file) & FORBIDDEN_TOP_LEVEL_PACKAGES
        if imported:
            violations[py_file.name] = imported
    assert not violations, f"Import(s) interdit(s) détecté(s) dans core/ : {violations}"


def test_core_only_imports_from_itself_within_the_project() -> None:
    """Les seuls imports internes au projet autorisés depuis `core/` visent `core` lui-même."""
    for py_file in CORE_DIR.glob("*.py"):
        imported = _imported_qwen38_installer_subpackages(py_file)
        assert imported <= {"core"}, f"{py_file.name} importe en dehors de core/ : {imported}"
