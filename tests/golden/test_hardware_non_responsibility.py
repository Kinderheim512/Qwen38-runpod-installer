"""Test golden — `hardware/` respecte son périmètre (ÉTAPE 5.3 §20/§21/§24/§45).

Vérifie structurellement (analyse statique des imports, pas seulement une
convention documentaire) que :

1. `hardware/profile.py` reste un SCHÉMA pur : aucune dépendance vers
   `hardware.detector`/`hardware.probes` (pas de cycle interne), ni vers
   `core.deployment_plan`, ni vers `registry.*` (HANDOFF_5.2.md instructions
   pour 5.3, point 1).
2. `hardware/` (l'ensemble du sous-package, moteur compris) n'importe jamais
   `compatibility`, `memory`, `decision`, `fallback`, `download`,
   `runtime_manager`, `registry` — ÉTAPE 5.3 §21/§24 : Hardware Detection ne
   décide jamais, elle détecte.

Complète `tests/golden/test_core_dependency_isolation.py` et
`tests/golden/test_registry_non_responsibility.py` (qui vérifient le sens
inverse : ce que `core`/`registry` ont le droit d'importer DEPUIS
`hardware`).
"""

from __future__ import annotations

import ast
from pathlib import Path

HARDWARE_DIR = Path(__file__).resolve().parents[2] / "qwen38_installer" / "hardware"
PROFILE_FILE = HARDWARE_DIR / "profile.py"

FORBIDDEN_TOP_LEVEL_PACKAGES = {
    # NOTE : `core` n'est PAS interdit ici en général — `hardware.probes`/
    # `hardware.detector` peuvent légitimement utiliser `core.errors`
    # (`HardwareError`, ÉTAPE 5.3 §31 : réutiliser le système d'erreurs Core
    # existant). Seul `hardware/profile.py` doit rester totalement
    # indépendant (vérifié séparément par
    # `test_hardware_profile_module_is_a_pure_schema`, pour éviter tout cycle
    # avec `core.deployment_plan`).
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


def test_hardware_directory_exists() -> None:
    assert HARDWARE_DIR.is_dir()


def test_hardware_profile_module_is_a_pure_schema() -> None:
    """`hardware/profile.py` n'importe RIEN au sein du projet — ni `core`, ni
    `registry`, ni même `hardware.detector`/`hardware.probes` (pas de cycle
    interne, HANDOFF_5.2.md instructions pour 5.3, point 1)."""
    assert PROFILE_FILE.is_file()
    imported = _imported_qwen38_installer_subpackages(PROFILE_FILE)
    assert imported == set(), f"hardware/profile.py importe : {imported} (doit être vide)"


def test_hardware_package_never_imports_forbidden_business_packages() -> None:
    violations: dict[str, set[str]] = {}
    for py_file in HARDWARE_DIR.glob("*.py"):
        imported = _imported_qwen38_installer_subpackages(py_file) & FORBIDDEN_TOP_LEVEL_PACKAGES
        if imported:
            violations[py_file.name] = imported
    assert not violations, f"Import(s) interdit(s) détecté(s) dans hardware/ : {violations}"


def test_hardware_detector_and_probes_may_import_profile_freely() -> None:
    """`hardware.detector`/`hardware.probes` (le moteur) peuvent importer
    `hardware.profile` (le schéma) sans restriction — seule direction
    autorisée (HANDOFF_5.2.md instructions pour 5.3, point 1)."""
    detector_file = HARDWARE_DIR / "detector.py"
    probes_file = HARDWARE_DIR / "probes.py"
    assert detector_file.is_file()
    assert probes_file.is_file()
    # Pas d'assertion négative ici : l'import de `hardware.profile` par
    # detector.py/probes.py est attendu et vérifié positivement par les tests
    # d'intégration (tests/integration/hardware/).


def test_hardware_public_api_has_no_decision_or_download_functions() -> None:
    """Garde-fou de nommage (§45) : l'API publique de `hardware/__init__.py` ne
    suggère aucune capacité de décision/téléchargement/installation."""
    import qwen38_installer.hardware as hardware_pkg

    forbidden_name_fragments = ("decide", "decision", "download", "install", "compute_memory")
    for name in hardware_pkg.__all__:
        lowered = name.lower()
        for fragment in forbidden_name_fragments:
            assert fragment not in lowered, (
                f"'{name}' exposé par hardware/__init__.py suggère une responsabilité "
                f"de décision/téléchargement ('{fragment}')"
            )
