"""qwen38_installer.registry.runtimes.registry — RuntimeRegistry (lookup).

Contrat de référence : ÉTAPE 5.2 §11 (« Runtime Registry »), §17 (lookup),
§19 (immutabilité).
"""

from __future__ import annotations

from pathlib import Path

from qwen38_installer.core.errors import RegistryError
from qwen38_installer.registry.loader import load_registry_directory
from qwen38_installer.registry.runtimes.schema import RuntimeDescriptor


class RuntimeRegistry:
    """Source de vérité déclarative pour les `RuntimeDescriptor`.

    Le champ d'identité du contrat ÉTAPE 4.2 §8 est `name` (pas de champ
    `runtime_id` défini) : le lookup utilise donc `name`, sans inventer un
    identifiant supplémentaire non prévu par le contrat.

    Immuable une fois chargé (§19), même politique que `ModelRegistry`.
    """

    def __init__(self, entries: dict[str, RuntimeDescriptor]) -> None:
        self._entries: dict[str, RuntimeDescriptor] = dict(entries)

    @classmethod
    def load(cls, directory: Path) -> RuntimeRegistry:
        """Charge tous les `RuntimeDescriptor` (`*.yaml`) d'un dossier (ÉTAPE 4.2 §2)."""
        entries = load_registry_directory(directory, RuntimeDescriptor, id_field="name")
        return cls(entries)

    def get_runtime(self, name: str) -> RuntimeDescriptor:
        """Retourne le `RuntimeDescriptor` correspondant à `name`.

        Lève `RegistryError(code="REGISTRY_NOT_FOUND")` si absent (§17).
        """
        try:
            return self._entries[name]
        except KeyError:
            raise RegistryError(
                f"runtime introuvable dans le Registry : {name!r}",
                code="REGISTRY_NOT_FOUND",
                context={"name": name, "known_names": sorted(self._entries)},
                recommended_action="Vérifier le nom ou ajouter l'entrée au Registry.",
            ) from None

    def __contains__(self, name: str) -> bool:
        return name in self._entries

    def __len__(self) -> int:
        return len(self._entries)

    def __iter__(self):
        return iter(self._entries.values())
