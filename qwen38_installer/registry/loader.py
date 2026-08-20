"""qwen38_installer.registry.loader — chargement générique des registres YAML.

Contrat de référence : ÉTAPE 4.2 §2 (arborescence `registry/*/data/*.yaml`,
un fichier par entrée), ÉTAPE 5.2 §16 (« Registry Loader ») et §17-18
(lookup déterministe, doublons détectés).

Ce module ne fait AUCUNE décision de déploiement (§7 du brief 5.2) : il
localise des fichiers, les parse, les valide avec Pydantic, et retourne des
objets typés. Il ne détecte pas le GPU, ne fait pas de réseau, ne télécharge
rien, n'installe rien (§16).

Dépendances : uniquement `core.errors` (`RegistryError`), Pydantic, PyYAML
et la bibliothèque standard — jamais `hardware.detector`, `compatibility.engine`,
`memory.engine`, `decision.engine`, `fallback`, `download`, `runtime_manager`
(ÉTAPE 5.2 §21).
"""

from __future__ import annotations

from pathlib import Path
from typing import TypeVar

import yaml
from pydantic import BaseModel, ValidationError

from qwen38_installer.core.errors import RegistryError

M = TypeVar("M", bound=BaseModel)


def load_yaml_file(path: Path) -> dict:
    """Charge un unique fichier YAML et retourne son contenu brut (dict).

    Lève `RegistryError(code="REGISTRY_NOT_FOUND")` si le fichier n'existe
    pas, `RegistryError(code="REGISTRY_INVALID")` si le YAML est malformé ou
    si le document racine n'est pas un mapping (les schémas Registry sont
    tous des objets, jamais des scalaires/listes au premier niveau).
    """
    if not path.is_file():
        raise RegistryError(
            f"fichier Registry introuvable : {path}",
            code="REGISTRY_NOT_FOUND",
            context={"path": str(path)},
            recommended_action="Vérifier le chemin et l'existence du fichier.",
        )
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise RegistryError(
            f"YAML invalide dans {path} : {exc}",
            code="REGISTRY_INVALID",
            cause=exc,
            context={"path": str(path)},
            recommended_action="Corriger la syntaxe YAML du fichier.",
        ) from exc
    if not isinstance(raw, dict):
        raise RegistryError(
            f"le document racine de {path} doit être un mapping YAML, reçu {type(raw).__name__}",
            code="REGISTRY_INVALID",
            context={"path": str(path)},
            recommended_action=(
                "Chaque entrée Registry est un objet YAML (mapping), pas une liste/scalaire."
            ),
        )
    return raw


def load_and_validate_entry(path: Path, model_cls: type[M]) -> M:
    """Charge un fichier YAML et le valide contre `model_cls` (Pydantic v2).

    Lève `RegistryError(code="REGISTRY_SCHEMA_ERROR")` si la validation
    Pydantic échoue (champ manquant, mauvais type, `schema_version` invalide,
    etc.) — l'erreur Pydantic d'origine est préservée dans `cause`.
    """
    raw = load_yaml_file(path)
    try:
        return model_cls.model_validate(raw)
    except ValidationError as exc:
        raise RegistryError(
            f"entrée Registry invalide dans {path} : {exc}",
            code="REGISTRY_SCHEMA_ERROR",
            cause=exc,
            context={"path": str(path), "model": model_cls.__name__},
            recommended_action="Corriger l'entrée pour respecter le schéma attendu.",
        ) from exc


def load_registry_directory(
    directory: Path,
    model_cls: type[M],
    *,
    id_field: str,
) -> dict[str, M]:
    """Charge toutes les entrées `*.yaml` d'un dossier Registry.

    Une entrée par fichier (ÉTAPE 4.2 §2 : `models/data/qwen3.8-27b.yaml`,
    `runtimes/data/{llama_cpp,vllm,sglang}.yaml`, `quantizations/data/*.yaml`).

    Comportement (ÉTAPE 5.2 §25.7/§25.8) :
    - dossier inexistant → `RegistryError(code="REGISTRY_SOURCE_INVALID")` ;
      un chemin Registry mal configuré est un problème de source, pas un
      registre simplement vide ;
    - dossier existant mais sans fichier `*.yaml` → dict vide, PAS une
      erreur (un registre vide est un état valide, ex. avant que les données
      de production ne soient ajoutées) ;
    - deux fichiers déclarant le même `id_field` → `RegistryError`
      (`code="REGISTRY_DUPLICATE_ID"`), jamais « le dernier gagne » (§18).

    Les fichiers sont parcourus dans un ordre trié (`sorted`) pour un
    comportement déterministe (§17) indépendant de l'ordre du système de
    fichiers.
    """
    if not directory.is_dir():
        raise RegistryError(
            f"dossier Registry introuvable : {directory}",
            code="REGISTRY_SOURCE_INVALID",
            context={"directory": str(directory)},
            recommended_action="Vérifier le chemin configuré pour ce Registry.",
        )

    entries: dict[str, M] = {}
    sources: dict[str, Path] = {}
    for yaml_path in sorted(directory.glob("*.yaml")):
        entry = load_and_validate_entry(yaml_path, model_cls)
        entry_id = getattr(entry, id_field)
        if entry_id in entries:
            raise RegistryError(
                f"identifiant dupliqué {entry_id!r} ({id_field}) : "
                f"{sources[entry_id]} et {yaml_path}",
                code="REGISTRY_DUPLICATE_ID",
                context={
                    "id": entry_id,
                    "id_field": id_field,
                    "first_source": str(sources[entry_id]),
                    "duplicate_source": str(yaml_path),
                },
                recommended_action=(
                    f"Chaque {id_field!r} doit être unique dans {directory} — "
                    "renommer ou fusionner les fichiers en conflit."
                ),
            )
        entries[entry_id] = entry
        sources[entry_id] = yaml_path
    return entries
