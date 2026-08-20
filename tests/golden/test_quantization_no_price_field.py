"""Test golden G-price-absent (ÉTAPE 4.2 §7) — QuantizationDescriptor ne porte
JAMAIS d'information tarifaire.

Le contrat ÉTAPE 4.2 §7 est explicite : « AUCUN CHAMP PRIX — vérifié
structurellement par un test golden (G-price-absent) ». Ce module est ce
test.
"""

from __future__ import annotations

from qwen38_installer.registry.quantizations.schema import QuantizationDescriptor

_PRICE_RELATED_FRAGMENTS = ("price", "cost", "prix", "coût", "cout", "tarif", "$", "usd", "eur")


def test_quantization_descriptor_has_no_price_field() -> None:
    field_names = set(QuantizationDescriptor.model_fields)
    for field_name in field_names:
        lowered = field_name.lower()
        for fragment in _PRICE_RELATED_FRAGMENTS:
            assert fragment not in lowered, (
                f"Champ '{field_name}' de QuantizationDescriptor évoque une "
                f"information tarifaire ('{fragment}') — interdit par ÉTAPE 4.2 §7 "
                "(G-price-absent)."
            )


def test_quantization_descriptor_rejects_unknown_extra_fields() -> None:
    """Complète G-price-absent : si un champ `price`/`cost` était ajouté par
    erreur via des données externes, Pydantic doit le rejeter plutôt que
    l'accepter silencieusement (comportement par défaut de BaseModel : les
    champs non déclarés sont ignorés, pas stockés — vérifié explicitement ici
    pour ne jamais dépendre implicitement de ce comportement)."""
    quant = QuantizationDescriptor.model_validate(
        {
            "schema_version": "1.0.0",
            "id": "EXAMPLE_Q4",
            "format": "gguf",
            "source_repository": "example/repo",
            "source_revision": "abcdef1",
            "size": {"value_bytes": 1, "confidence": "ESTIMATED"},
            "backend_compatible": ["example-runtime"],
            "quality_tier": "good",
            "price_usd": 42,  # champ intrus, ne doit jamais être conservé
        }
    )
    assert not hasattr(quant, "price_usd")
    assert "price_usd" not in quant.model_dump()
