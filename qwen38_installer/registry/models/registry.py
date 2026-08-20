"""qwen38_installer.registry.models.registry — ModelRegistry (lookup).

Contrat de référence : ÉTAPE 5.2 §9 (« Model Registry »), §17 (lookup),
§19 (immutabilité).
"""

from __future__ import annotations

from pathlib import Path

from qwen38_installer.core.errors import RegistryError
from qwen38_installer.registry.loader import load_registry_directory
from qwen38_installer.registry.models.schema import ModelDescriptor


class ModelRegistry:
    """Source de vérité déclarative pour les `ModelDescriptor`.

    Immuable une fois chargé (§19) : aucune méthode publique ne permet de
    modifier les entrées après construction. Le dict interne n'est jamais
    exposé directement — seules des vues en lecture (`get`, `__iter__`,
    `__len__`, `__contains__`) sont publiques.
    """

    def __init__(self, entries: dict[str, ModelDescriptor]) -> None:
        self._entries: dict[str, ModelDescriptor] = dict(entries)

    @classmethod
    def load(cls, directory: Path) -> ModelRegistry:
        """Charge tous les `ModelDescriptor` (`*.yaml`) d'un dossier (ÉTAPE 4.2 §2)."""
        entries = load_registry_directory(directory, ModelDescriptor, id_field="model_id")
        return cls(entries)

    def get_model(self, model_id: str) -> ModelDescriptor:
        """Retourne le `ModelDescriptor` correspondant à `model_id`.

        Lève `RegistryError(code="REGISTRY_NOT_FOUND")` si absent — ne
        retourne jamais silencieusement `None` (§17).
        """
        try:
            return self._entries[model_id]
        except KeyError:
            raise RegistryError(
                f"modèle introuvable dans le Registry : {model_id!r}",
                code="REGISTRY_NOT_FOUND",
                context={"model_id": model_id, "known_ids": sorted(self._entries)},
                recommended_action="Vérifier l'identifiant ou ajouter l'entrée au Registry.",
            ) from None

    def __contains__(self, model_id: str) -> bool:
        return model_id in self._entries

    def __len__(self) -> int:
        return len(self._entries)

    def __iter__(self):
        return iter(self._entries.values())
