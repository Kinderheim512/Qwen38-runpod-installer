"""Tests de sanité du socle (ÉTAPE 5.0).

Ces tests vérifient uniquement que le repository est correctement câblé
(package importable, structure de test fonctionnelle). Ils ne testent AUCUN
composant métier (HardwareProfile, DeploymentPlan, MemoryEngine, DecisionEngine, ...)
car ces composants n'existent pas encore — voir ÉTAPE 5.0 §10.
"""

import qwen38_installer


def test_package_is_importable() -> None:
    """Le package racine doit être importable sans dépendance lourde."""
    assert qwen38_installer.__name__ == "qwen38_installer"


def test_package_has_version() -> None:
    """Le package doit exposer un attribut de version, même provisoire."""
    assert hasattr(qwen38_installer, "__version__")
    assert isinstance(qwen38_installer.__version__, str)
    assert qwen38_installer.__version__  # non vide
