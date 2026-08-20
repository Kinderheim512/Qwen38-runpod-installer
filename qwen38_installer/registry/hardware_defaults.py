"""qwen38_installer.registry.hardware_defaults — HardwareDefaultsConfig.

Contrat de référence : ÉTAPE 4.2 §10 (fichier de configuration versionné,
correction obligatoire #4 de l'Audit ÉTAPE 4.1) et ÉTAPE 4.3 §4 (ajout de
`download_max_retries`/`download_retry_backoff_base_s`, schema_version
"1.0.1").

Ce module charge et valide `registry/hardware_defaults.yaml` (créé en
ÉTAPE 5.0, contenu inchangé — voir ÉTAPE 5.2 §13). Les valeurs `null`/TBD du
fichier de référence restent `None` après validation : ce module ne leur
substitue JAMAIS de valeur par défaut implicite (§13/§28 du brief 5.2).

Dépendances : uniquement `core.types` (`SchemaVersioned`) et `registry.loader`
— aucun autre sous-package métier (ÉTAPE 5.2 §21).
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field

from qwen38_installer.core.types import SchemaVersioned
from qwen38_installer.registry.loader import load_and_validate_entry

DEFAULT_HARDWARE_DEFAULTS_PATH = Path(__file__).resolve().parent / "hardware_defaults.yaml"


class HardwareDefaultsConfig(SchemaVersioned):
    """Constantes de configuration versionnées (ÉTAPE 4.2 §10, ÉTAPE 4.3 §4).

    Chaque champ documente le moteur qui le consomme, pour rester traçable
    jusqu'à son usage réel (aucun de ces moteurs n'est implémenté en ÉTAPE
    5.2 — ce module ne fait que porter la configuration, jamais la logique).
    """

    runtime_overhead_mib: int = Field(description="Memory Engine (ÉTAPE 4.2 §10) — [ESTIMATED]")
    activations_mib: int = Field(description="Memory Engine (ÉTAPE 4.2 §10) — [ESTIMATED]")
    safety_margin_percent: int = Field(description="Memory Engine (ÉTAPE 4.2 §10) — [ESTIMATED]")
    unknown_widening_multiplier: float | None = Field(
        description=(
            "Memory Engine — [TBD], ÉTAPE 3 ADR-004. Ne jamais lui substituer "
            "de valeur par défaut implicite (règle absolue, ÉTAPE 4.3 §1)."
        )
    )
    download_space_margin: float = Field(
        description="Download Manager (ÉTAPE 4.2 §15) — [ESTIMATED, non sourcé]"
    )
    max_fallback_attempts: int = Field(
        description=(
            "Fallback Engine (ÉTAPE 4.2 §14) — dégradations de configuration. "
            "Source unique depuis ÉTAPE 4.3 §2, jamais réutilisé pour les "
            "retries réseau (voir download_max_retries, compteur distinct)."
        )
    )
    download_max_retries: int | None = Field(
        description=(
            "Download Manager — [TBD], ÉTAPE 4.3 §4. Compteur DISTINCT de max_fallback_attempts."
        )
    )
    download_retry_backoff_base_s: float | None = Field(
        description="Download Manager — [TBD], ÉTAPE 4.3 §4. Stratégie exacte aussi TBD."
    )


def load_hardware_defaults(
    path: Path = DEFAULT_HARDWARE_DEFAULTS_PATH,
) -> HardwareDefaultsConfig:
    """Charge et valide `registry/hardware_defaults.yaml` (ou un chemin fourni).

    Réutilise le loader générique (`registry.loader.load_and_validate_entry`)
    plutôt que d'implémenter une seconde logique de parsing YAML (§29 du
    brief 5.2 : ne pas ajouter plusieurs parsers/mécanismes concurrents).
    """
    return load_and_validate_entry(path, HardwareDefaultsConfig)
