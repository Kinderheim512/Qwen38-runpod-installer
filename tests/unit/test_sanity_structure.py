"""Vérifie que la structure de repository validée en ÉTAPE 4.2 §2 / ÉTAPE 4.3 est en place.

Ne vérifie que la PRÉSENCE des répertoires (socle), jamais leur contenu métier.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PKG_ROOT = REPO_ROOT / "qwen38_installer"

EXPECTED_SUBPACKAGES = [
    "core",
    "hardware",
    "registry",
    "registry/models",
    "registry/runtimes",
    "registry/quantizations",
    "compatibility",
    "memory",
    "decision",
    "fallback",
    "download",
    "storage",
    "runtime_manager",
    "runtime_manager/adapters",
    "configuration",
    "validation",
    "benchmark",
    "diagnostics",
    "profiles",
    "logging",
    "security",
    "cli",
]

EXPECTED_TEST_DIRS = ["unit", "integration", "golden", "simulation"]


def test_expected_subpackages_exist() -> None:
    missing = [p for p in EXPECTED_SUBPACKAGES if not (PKG_ROOT / p).is_dir()]
    assert not missing, f"Sous-packages manquants : {missing}"


def test_expected_subpackages_are_importable_packages() -> None:
    missing_init = [p for p in EXPECTED_SUBPACKAGES if not (PKG_ROOT / p / "__init__.py").exists()]
    assert not missing_init, f"__init__.py manquant dans : {missing_init}"


def test_expected_test_dirs_exist() -> None:
    missing = [d for d in EXPECTED_TEST_DIRS if not (REPO_ROOT / "tests" / d).is_dir()]
    assert not missing, f"Répertoires de tests manquants : {missing}"


def test_hardware_defaults_registry_file_present() -> None:
    """Le fichier de configuration versionné doit rester dans Git (ÉTAPE 5.0 §5)."""
    assert (PKG_ROOT / "registry" / "hardware_defaults.yaml").is_file()
