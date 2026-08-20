"""Test golden — Registry n'a AUCUNE responsabilité de décision (ÉTAPE 5.2 §7, §26).

Le Registry DÉCRIT, il ne DÉCIDE jamais. Ce test golden vérifie
structurellement (analyse statique des imports, pas seulement une
convention documentaire) que `qwen38_installer.registry` ne peut pas
déclencher, même indirectement :
- Hardware Detection ;
- un calcul de mémoire ;
- le Decision Engine ;
- un téléchargement.

Complète (sans le dupliquer) `tests/golden/test_core_dependency_isolation.py` :
celui-ci couvre `core/`, celui-ci couvre `registry/`.
"""

from __future__ import annotations

import ast
from pathlib import Path

REGISTRY_DIR = Path(__file__).resolve().parents[2] / "qwen38_installer" / "registry"

# ÉTAPE 5.2 §21 : Registry peut dépendre de core.types / core.errors / Pydantic /
# PyYAML. Il ne doit dépendre d'aucun de ces sous-packages métier.
FORBIDDEN_TOP_LEVEL_PACKAGES = {
    "hardware",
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


def test_registry_directory_exists() -> None:
    assert REGISTRY_DIR.is_dir()


def test_registry_never_imports_forbidden_business_packages() -> None:
    violations: dict[str, set[str]] = {}
    for py_file in REGISTRY_DIR.rglob("*.py"):
        imported = _imported_qwen38_installer_subpackages(py_file) & FORBIDDEN_TOP_LEVEL_PACKAGES
        if imported:
            violations[str(py_file.relative_to(REGISTRY_DIR))] = imported
    assert not violations, f"Import(s) interdit(s) détecté(s) dans registry/ : {violations}"


def test_registry_only_imports_from_core_and_itself() -> None:
    """Les seuls imports internes au projet autorisés depuis `registry/` visent
    `core` (types, errors) et `registry` lui-même (§21)."""
    for py_file in REGISTRY_DIR.rglob("*.py"):
        imported = _imported_qwen38_installer_subpackages(py_file)
        assert imported <= {"core", "registry"}, (
            f"{py_file.relative_to(REGISTRY_DIR)} importe en dehors de core/registry : {imported}"
        )


def test_registry_module_exposes_no_network_or_subprocess_calls() -> None:
    """Vérification statique complémentaire : aucun module `registry/` n'importe
    de bibliothèque réseau/sous-processus — le Registry ne fait ni détection
    hardware, ni téléchargement, ni installation (§16 : le loader ne doit PAS
    détecter le GPU, faire du réseau, télécharger, installer, décider)."""
    forbidden_stdlib_modules = {
        "socket",
        "subprocess",
        "urllib",
        "http",
        "requests",
        "shutil",  # pas de copie/déplacement de fichiers de production ici
    }
    violations: dict[str, set[str]] = {}
    for py_file in REGISTRY_DIR.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        found: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                found |= {node.module.split(".")[0]}
        forbidden_found = found & forbidden_stdlib_modules
        if forbidden_found:
            violations[str(py_file.relative_to(REGISTRY_DIR))] = forbidden_found
    assert not violations, f"Import(s) réseau/sous-processus détecté(s) : {violations}"


def test_registry_public_api_has_no_decision_or_detection_functions() -> None:
    """Vérifie que le nom des symboles publics exposés par `registry/__init__.py`
    ne suggère aucune capacité de décision/détection (garde-fou nommage, en
    complément des vérifications d'imports ci-dessus)."""
    import qwen38_installer.registry as registry_pkg

    forbidden_name_fragments = ("detect", "decide", "decision", "download", "install", "compute")
    for name in registry_pkg.__all__:
        lowered = name.lower()
        for fragment in forbidden_name_fragments:
            assert fragment not in lowered, (
                f"'{name}' exposé par registry/__init__.py suggère une "
                f"responsabilité de décision/détection ('{fragment}')"
            )
