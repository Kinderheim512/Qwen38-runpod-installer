"""Test golden — règle UNKNOWN de `ValueWithConfidence` (ÉTAPE 4.2 §4).

Ce test est une spécification exécutable : il protège contre toute régression
future qui autoriserait silencieusement `Confidence.UNKNOWN` avec une `value`
non nulle (ÉTAPE 5.1 §30 : « Créer explicitement au moins un test golden pour
ValueWithConfidence + Confidence.UNKNOWN + value=None [positif], et un test
négatif : Confidence.UNKNOWN + value != None [erreur] »).
"""

import pytest
from qwen38_installer.core.types import Confidence, ValueWithConfidence


@pytest.mark.golden
def test_golden_unknown_confidence_with_none_value_is_valid() -> None:
    """Cas positif : UNKNOWN + value=None doit toujours être acceptable."""
    v = ValueWithConfidence[int](value=None, confidence=Confidence.UNKNOWN)
    assert v.confidence is Confidence.UNKNOWN
    assert v.value is None


@pytest.mark.golden
def test_golden_unknown_confidence_with_non_none_value_always_raises() -> None:
    """Cas négatif : UNKNOWN + value non nul doit TOUJOURS lever une erreur,
    quel que soit le type générique T ou la valeur concrète fournie."""
    for value in (0, 1, -1, "x", "", 3.14, False, True):
        with pytest.raises(ValueError):
            ValueWithConfidence(value=value, confidence=Confidence.UNKNOWN)


@pytest.mark.golden
def test_golden_falsy_but_non_none_values_still_raise_under_unknown() -> None:
    """Protection spécifique contre une régression fréquente : `0`, `False`,
    `""` sont "falsy" en Python mais restent des valeurs non nulles au sens de
    la règle ÉTAPE 4.2 §4 (`value is not None`), donc doivent aussi être
    rejetées sous UNKNOWN — pas seulement les valeurs "truthy"."""
    with pytest.raises(ValueError):
        ValueWithConfidence[int](value=0, confidence=Confidence.UNKNOWN)
    with pytest.raises(ValueError):
        ValueWithConfidence[bool](value=False, confidence=Confidence.UNKNOWN)
    with pytest.raises(ValueError):
        ValueWithConfidence[str](value="", confidence=Confidence.UNKNOWN)
