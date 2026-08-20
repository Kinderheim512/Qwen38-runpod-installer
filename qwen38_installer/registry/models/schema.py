"""qwen38_installer.registry.models.schema — ModelDescriptor (ÉTAPE 4.2 §6).

Aucune donnée réelle n'est instanciée ici (§10 du brief ÉTAPE 5.2 : le
Registry reste générique, aucune URL Hugging Face / commit / hash / VRAM /
quantization / benchmark n'est inventé pour Qwen3.8-27B à cette étape).

Dépendances : uniquement `core.types` (`SchemaVersioned`) — aucun autre
sous-package métier (ÉTAPE 5.2 §21).
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from qwen38_installer.core.types import SchemaVersioned


class LayerLayout(BaseModel):
    """Structure des couches du modèle (ÉTAPE 4.2 §6)."""

    total: int
    full_attention_interval: int


class ContextSpec(BaseModel):
    """Longueur de contexte native/étendue (ÉTAPE 4.2 §6)."""

    native: int
    extended_max: int | None = None


class ModelCapabilities(BaseModel):
    """Capacités déclaratives du modèle (ÉTAPE 4.2 §6).

    Purement descriptif : le Registry ne juge jamais si une capacité est
    utilisable sur un hardware/runtime donné (§7 du brief — cela appartient
    à `compatibility/` et `decision/`).
    """

    vision: bool
    video: bool
    mtp: bool
    tool_calling: bool
    reasoning: bool


class FileGroup(BaseModel):
    """Groupe de fichiers du modèle à télécharger (ÉTAPE 4.2 §6).

    `files` contient des patterns/glob résolus au runtime depuis l'index HF
    par le Download Manager (hors périmètre ÉTAPE 5.2) — le Registry ne
    résout jamais ces patterns lui-même.
    """

    required_for: list[str] = Field(description='ex. ["multimodal"]')
    optional: bool = False
    backend_specific: str | None = Field(
        default=None, description='ex. "llama.cpp" pour mm_projector'
    )
    files: list[str]


class ModelDescriptor(SchemaVersioned):
    """Description déclarative d'un modèle (ÉTAPE 4.2 §6).

    `architecture_details` reste un dict optionnel générique : sa structure
    interne (spécificités d'architecture, ex. dimensions Gated DeltaNet pour
    qwen3_5) n'est interprétée que par `memory/engine.py` via un adaptateur
    de formule dédié — hors périmètre de ce module, qui ne fait que porter
    la donnée telle quelle (§7 du brief : Registry décrit, ne calcule rien).
    """

    model_id: str = Field(description='ex. "Qwen/Qwen3.8-27B"')
    revision: str | None = Field(
        description=(
            "commit HF épinglé — [INCONNU tant que non figé, ÉTAPE 2 §23]. "
            "Champ requis mais nullable (pas de défaut implicite, ÉTAPE 4.2 §6 : "
            "`Optional[str]` sans `= None`) — l'appelant doit explicitement "
            "fournir `None` plutôt que de l'omettre silencieusement."
        )
    )
    architecture: str
    parameter_count: int
    is_dense: bool
    layers: LayerLayout
    context: ContextSpec
    capabilities: ModelCapabilities
    vocab_size: int
    formats_available: list[str]
    file_groups: dict[str, FileGroup]
    dependencies: dict[str, str] = Field(description='ex. {"transformers_min": "5.8.0.dev0"}')
    architecture_details: dict | None = Field(
        default=None,
        description=(
            "spécificités d'architecture (ex. Gated DeltaNet pour qwen3_5) — "
            "versionné, jamais codé en dur ; structure interprétée uniquement "
            "par memory/engine.py, pas par le Registry lui-même."
        ),
    )
