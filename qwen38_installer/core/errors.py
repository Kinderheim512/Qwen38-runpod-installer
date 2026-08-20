"""qwen38_installer.core.errors — hiérarchie d'erreurs du projet.

Contrat de référence : ÉTAPE 4.2 §31 (« Error Model »).

`core` reste la couche la plus basse (ÉTAPE 5.1 §32) : ce module ne dépend
d'aucun autre sous-package du projet.
"""

from __future__ import annotations

from typing import Any


class InstallerError(Exception):
    """Exception de base pour toutes les erreurs métier du projet.

    Porte exactement les 5 champs prescrits par ÉTAPE 4.2 §31 : `code`,
    `message`, `cause`, `context`, `recommended_action`.

    `to_dict()` fournit une représentation structurée brute, sans masquage de
    secret : le masquage effectif (`mask()`) appartient au module `logging/`
    (`logging/structured.py`, ÉTAPE 4.2 §24), hors périmètre de l'ÉTAPE 5.1.
    Les appelants qui loggent une `InstallerError` doivent donc passer par le
    pipeline de logging structuré plutôt que par un `to_dict()`/`str()` brut
    dès que ce module existera.
    """

    def __init__(
        self,
        message: str,
        *,
        code: str,
        cause: BaseException | None = None,
        context: dict[str, Any] | None = None,
        recommended_action: str = "",
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.cause = cause
        self.context: dict[str, Any] = dict(context) if context is not None else {}
        self.recommended_action = recommended_action

    def to_dict(self) -> dict[str, Any]:
        """Représentation structurée brute (pas de masquage de secret ici)."""
        return {
            "error_type": type(self).__name__,
            "code": self.code,
            "message": self.message,
            "cause": repr(self.cause) if self.cause is not None else None,
            "context": self.context,
            "recommended_action": self.recommended_action,
        }

    def __repr__(self) -> str:
        return f"{type(self).__name__}(code={self.code!r}, message={self.message!r})"


class HardwareError(InstallerError):
    """Erreur liée à la détection ou l'interprétation du matériel (hardware/)."""


class RegistryError(InstallerError):
    """Erreur du Registry (registry/) : chargement, validation, lookup.

    N'apparaît pas dans la liste des 13 catégories de ÉTAPE 4.2 §31 (liste
    figée avant que Registry ne soit détaillé comme étape autonome), mais est
    explicitement mentionnée en toutes lettres à l'usage dans ÉTAPE 4.2 §9
    (« un registre absent lève `RegistryError` ») et explicitement autorisée
    par le brief ÉTAPE 5.2 §20. S'intègre à `InstallerError` en suivant
    exactement les mêmes conventions que les 13 catégories existantes
    (pas de champ supplémentaire, `code` explicite passé par l'appelant).

    Codes utilisés par `registry/` (ÉTAPE 5.2 §20, liste non exhaustive) :
    `REGISTRY_NOT_FOUND`, `REGISTRY_INVALID`, `REGISTRY_DUPLICATE_ID`,
    `REGISTRY_SCHEMA_ERROR`, `REGISTRY_SOURCE_INVALID`.
    """


class CompatibilityError(InstallerError):
    """Erreur du Compatibility Engine (compatibility/)."""


class DecisionError(InstallerError):
    """Erreur du Decision Engine (decision/), ex. `OverrideConstraintError`."""


class MemoryEngineError(InstallerError):
    """Erreur du Memory Engine (memory/).

    Nommée `MemoryEngineError` plutôt que `MemoryError` pour ne pas masquer
    l'exception native `builtins.MemoryError` (renommage explicite, ÉTAPE 4.2
    §31).
    """


class DownloadError(InstallerError):
    """Erreur du Download Manager (download/) : réseau, checksum, dépôt introuvable."""


class StorageError(InstallerError):
    """Erreur du Storage Manager (storage/) : espace disque, verrou.

    `code="LOCKED"` pour le cas du verrou (ÉTAPE 4.3 §3).
    """


class RuntimeInstallError(InstallerError):
    """Erreur d'installation/compilation d'un runtime d'inférence (runtime_manager/).

    Nommée `RuntimeInstallError` plutôt que `RuntimeError` pour ne pas masquer
    l'exception native `builtins.RuntimeError` — même logique de renommage que
    `MemoryEngineError` (ÉTAPE 4.2 §31).
    """


class ConfigurationError(InstallerError):
    """Erreur du Configuration Manager (configuration/)."""


class ValidationError(InstallerError):
    """Erreur du Validation Engine (validation/), niveaux 0-7."""


class BenchmarkError(InstallerError):
    """Erreur du Benchmark Manager (benchmark/)."""


class SecurityError(InstallerError):
    """Erreur du module Security (security/) : secrets, intégrité."""


class ReplayError(InstallerError):
    """Erreur du mécanisme de Replay (ÉTAPE 4.2 §28), ex. runtime devenu incompatible (G14)."""


class IllegalTransitionError(InstallerError):
    """Transition refusée par la State Machine (core/state_machine.py).

    Toujours levée avec `code="ILLEGAL_TRANSITION"` (déterministe, ÉTAPE 5.1
    §13) et porte en plus `current_state`/`target_state`, dupliqués dans
    `context` pour rester exploitables via `to_dict()`.
    """

    def __init__(
        self,
        message: str,
        *,
        current_state: str,
        target_state: str,
        cause: BaseException | None = None,
        context: dict[str, Any] | None = None,
        recommended_action: str = "",
    ) -> None:
        merged_context: dict[str, Any] = dict(context) if context is not None else {}
        merged_context.setdefault("current_state", current_state)
        merged_context.setdefault("target_state", target_state)
        super().__init__(
            message,
            code="ILLEGAL_TRANSITION",
            cause=cause,
            context=merged_context,
            recommended_action=recommended_action
            or "Vérifier la séquence d'états attendue (voir core.state_machine.TRANSITIONS).",
        )
        self.current_state = current_state
        self.target_state = target_state
