"""qwen38_installer.registry.quantizations.registry — QuantizationRegistry (lookup).

Contrat de référence : ÉTAPE 5.2 §12 (« Quantization Registry »), §17
(lookup), §19 (immutabilité).
"""

from __future__ import annotations

from pathlib import Path

from qwen38_installer.core.errors import RegistryError
from qwen38_installer.registry.loader import load_registry_directory
from qwen38_installer.registry.quantizations.schema import QuantizationDescriptor


class QuantizationRegistry:
    """Source de vérité déclarative pour les `QuantizationDescriptor`.

    Immuable une fois chargé (§19), même politique que `ModelRegistry` /
    `RuntimeRegistry`. Ne calcule jamais VRAM/performance/qualité/throughput
    (§12 du brief 5.2) — porte uniquement les valeurs déclarées.
    """

    def __init__(self, entries: dict[str, QuantizationDescriptor]) -> None:
        self._entries: dict[str, QuantizationDescriptor] = dict(entries)

    @classmethod
    def load(cls, directory: Path) -> QuantizationRegistry:
        """Charge tous les `QuantizationDescriptor` (`*.yaml`) d'un dossier (ÉTAPE 4.2 §2)."""
        entries = load_registry_directory(directory, QuantizationDescriptor, id_field="id")
        return cls(entries)

    def get_quantization(self, quantization_id: str) -> QuantizationDescriptor:
        """Retourne le `QuantizationDescriptor` correspondant à `quantization_id`.

        Lève `RegistryError(code="REGISTRY_NOT_FOUND")` si absent (§17).
        """
        try:
            return self._entries[quantization_id]
        except KeyError:
            raise RegistryError(
                f"quantization introuvable dans le Registry : {quantization_id!r}",
                code="REGISTRY_NOT_FOUND",
                context={"quantization_id": quantization_id, "known_ids": sorted(self._entries)},
                recommended_action="Vérifier l'identifiant ou ajouter l'entrée au Registry.",
            ) from None

    def __contains__(self, quantization_id: str) -> bool:
        return quantization_id in self._entries

    def __len__(self) -> int:
        return len(self._entries)

    def __iter__(self):
        return iter(self._entries.values())
