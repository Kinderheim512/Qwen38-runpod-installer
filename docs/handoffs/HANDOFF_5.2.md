# HANDOFF — ÉTAPE 5.2

## Projet

Qwen3.8-27B RunPod Intelligent Installer — Deployment Intelligence Engine.

## Étapes validées

ÉTAPE 1 à 4.3 (spécification → conception technique corrigée et validée),
ÉTAPE 5.0 (initialisation du repository), ÉTAPE 5.1 (Core Types + Schemas),
ÉTAPE 5.1A (décision architecturale — `DeploymentPlan` reste dans `core/`,
OPTION C).

## Étape réalisée

ÉTAPE 5.2 — REGISTRY : infrastructure Registry déclarative, versionnée et
validée (Model Registry, Runtime Registry, Quantization Registry,
Hardware Defaults).

## Objectif

Fournir une source de vérité déclarative pour les données consommées par
les futurs moteurs (5.3+), sans jamais prendre de décision de déploiement,
détecter le hardware, calculer la VRAM, choisir une configuration,
télécharger un modèle ou installer un runtime (§7 du brief).

## État initial

`git status` propre au départ de cette étape (après les commits `12548f8`
et `00f4975`, tous deux distincts de 5.2 — voir « Git commit » ci-dessous).
`registry/` existait déjà en squelette vide depuis ÉTAPE 5.0 :
`registry/__init__.py`, `registry/models/__init__.py`,
`registry/runtimes/__init__.py`, `registry/quantizations/__init__.py`
(tous vides), `registry/hardware_defaults.yaml` (contenu réel, correct,
inchangé — voir plus bas), `registry/{models,runtimes,quantizations}/data/.gitkeep`.

## Architecture Registry

Respecte l'arborescence ÉTAPE 4.2 §2 : une entrée = un fichier YAML sous
`registry/<domaine>/data/*.yaml`. Aucune sous-arborescence inventée.

```
registry/
├── __init__.py            # API publique (re-exports)
├── loader.py               # infrastructure générique (nouveau)
├── hardware_defaults.py    # HardwareDefaultsConfig + loader (nouveau)
├── hardware_defaults.yaml  # inchangé depuis 5.0
├── models/
│   ├── __init__.py         # API publique du sous-package
│   ├── schema.py           # ModelDescriptor + types associés (nouveau)
│   ├── registry.py         # ModelRegistry (lookup, nouveau)
│   └── data/.gitkeep       # vide — aucune donnée de production (§10/§23)
├── runtimes/                (même structure, RuntimeDescriptor/RuntimeRegistry)
└── quantizations/            (même structure, QuantizationDescriptor/QuantizationRegistry)
```

Dépendances réelles (vérifiées par `tests/golden/test_registry_non_responsibility.py`,
exécuté) : `registry/` → `core.types`, `core.errors`, `pydantic`, `yaml`
uniquement. Aucun import de `hardware`, `compatibility`, `memory`,
`decision`, `fallback`, `download`, `storage`, `runtime_manager`, etc.

## Fichiers créés

- `qwen38_installer/registry/loader.py`
- `qwen38_installer/registry/hardware_defaults.py`
- `qwen38_installer/registry/models/schema.py`
- `qwen38_installer/registry/models/registry.py`
- `qwen38_installer/registry/runtimes/schema.py`
- `qwen38_installer/registry/runtimes/registry.py`
- `qwen38_installer/registry/quantizations/schema.py`
- `qwen38_installer/registry/quantizations/registry.py`
- `tests/unit/registry/__init__.py`
- `tests/unit/registry/conftest.py`
- `tests/unit/registry/test_loader.py`
- `tests/unit/registry/test_model_registry.py`
- `tests/unit/registry/test_runtime_registry.py`
- `tests/unit/registry/test_quantization_registry.py`
- `tests/unit/registry/test_hardware_defaults.py`
- `tests/golden/test_registry_non_responsibility.py`
- `tests/golden/test_quantization_no_price_field.py`
- `docs/handoffs/HANDOFF_5.2.md` (ce document)

## Fichiers modifiés

- `qwen38_installer/core/errors.py` — ajout de `RegistryError` (14ᵉ
  catégorie, voir « Error Model »).
- `qwen38_installer/registry/__init__.py`,
  `qwen38_installer/registry/models/__init__.py`,
  `qwen38_installer/registry/runtimes/__init__.py`,
  `qwen38_installer/registry/quantizations/__init__.py` — peuplés (étaient
  vides depuis 5.0).
- `pyproject.toml` — ajout de la dépendance `PyYAML>=6.0,<7` (runtime) et
  `types-PyYAML` (dev, stubs mypy).
- `tests/unit/test_core_errors.py` — `RegistryError` ajoutée à la liste des
  catégories testées + un test dédié.
- `docs/PROJECT_STATE.md` — mis à jour (voir section dédiée).

**Modification distincte, hors périmètre strict de 5.2, faite dans un
commit séparé avant le début du code 5.2** (voir « Git commit ») :
correction de 35 erreurs `ruff check` pré-existantes dans les fichiers
5.0/5.1 (`core/*.py`, `tests/unit/test_core_*.py`, etc.), jamais détectées
faute d'exécution réelle en 5.0/5.1 (réseau indisponible). Aucun champ
`Any` de `DeploymentPlan` n'a été retypé à cette occasion (§33 respecté).

## Schemas

- `registry/models/schema.py` : `LayerLayout`, `ContextSpec`,
  `ModelCapabilities`, `FileGroup`, `ModelDescriptor(SchemaVersioned)` —
  ÉTAPE 4.2 §6, repris champ pour champ, y compris la distinction exacte
  entre champs *requis-mais-nullables* (`revision: str | None` sans
  défaut) et champs *optionnels-avec-défaut* (`extended_max`,
  `architecture_details`).
- `registry/quantizations/schema.py` : `QualityTier`, `SizeInfo`,
  `QuantizationDescriptor(SchemaVersioned)` — ÉTAPE 4.2 §7. Aucun champ
  prix (vérifié par un test golden dédié, G-price-absent).
- `registry/runtimes/schema.py` : `BrokenRange`, `SupportedFeatures`,
  `InstallationMethod`, `RuntimeDescriptor(SchemaVersioned)` — ÉTAPE 4.2 §8.
- `registry/hardware_defaults.py` : `HardwareDefaultsConfig(SchemaVersioned)`
  — ÉTAPE 4.2 §10 + ÉTAPE 4.3 §4 (8 champs, 3 restent `None`/TBD).

**PLACEHOLDER architectural (pas une nouvelle décision — extension directe
de 5.1A)** : `QuantizationDescriptor.gpu_architecture_required` est typé
`Any` au lieu de `GpuArchitectureFamily` (classe de `hardware/profile.py`,
§5), ce fichier n'existant pas encore et ÉTAPE 5.2 §32 interdisant
explicitement de le créer prématurément. Documenté dans le docstring du
module et dans `PROJECT_STATE.md`. Retypage prévu à l'ÉTAPE 5.3+.

## Loader

`registry/loader.py` — 3 fonctions, aucune classe (pas de sur-ingénierie) :

- `load_yaml_file(path)` → dict brut, gère fichier absent (`REGISTRY_NOT_FOUND`),
  YAML malformé (`REGISTRY_INVALID`), racine non-mapping (`REGISTRY_INVALID`).
- `load_and_validate_entry(path, model_cls)` → instance Pydantic validée,
  gère l'échec de validation (`REGISTRY_SCHEMA_ERROR`, cause Pydantic
  préservée).
- `load_registry_directory(directory, model_cls, id_field=...)` → `dict[str, M]`,
  parcours **trié** (déterminisme), doublons détectés
  (`REGISTRY_DUPLICATE_ID`, jamais « le dernier gagne »), dossier absent
  (`REGISTRY_SOURCE_INVALID`), dossier vide → dict vide (pas une erreur).

Réutilisé tel quel par `HardwareDefaultsConfig` (§29 : un seul mécanisme de
chargement YAML, pas de logique concurrente).

## Lookup API

- `ModelRegistry.get_model(model_id: str) -> ModelDescriptor`
- `RuntimeRegistry.get_runtime(name: str) -> RuntimeDescriptor` (clé `name`,
  pas de `runtime_id` inventé — absent du contrat ÉTAPE 4.2 §8)
- `QuantizationRegistry.get_quantization(quantization_id: str) -> QuantizationDescriptor`

Toutes lèvent `RegistryError(code="REGISTRY_NOT_FOUND")` sur un ID inconnu
— jamais `None` silencieux (§17). Toutes exposent `__contains__`,
`__len__`, `__iter__` en lecture seule ; le dict interne n'est jamais
exposé publiquement (§19, vérifié par un test explicite
`hasattr(registry, "entries")` → `False`).

## Provenance

ÉTAPE 4.2 ne définit pas de type `Provenance` séparé pour ces trois
descripteurs — seulement des champs `source`/`revision`/`source_repository`/
`source_revision` par descripteur, déjà repris tels quels. Aucun wrapper
supplémentaire n'a été inventé (§14 : ne pas construire un système de
provenance non prévu par le contrat).

## Versioning

Les trois descripteurs héritent de `SchemaVersioned` (`core.types`,
ÉTAPE 5.1) — aucun second système de versioning introduit (§15).
`HardwareDefaultsConfig` en hérite également.

## Error Model

`RegistryError(InstallerError)` ajoutée à `core/errors.py`. **Absente de la
liste figée des 13 catégories d'ÉTAPE 4.2 §31** (liste écrite avant que
Registry ne soit détaillé comme étape autonome), mais **explicitement
nommée en toutes lettres** dans ÉTAPE 4.2 §9 (« un registre absent lève
`RegistryError` ») et **explicitement autorisée** par le brief ÉTAPE 5.2
§20. Suit exactement les mêmes conventions que les 13 catégories
existantes (pas de champ supplémentaire, `code` passé par l'appelant, pas
de sous-classe par code). Codes utilisés : `REGISTRY_NOT_FOUND`,
`REGISTRY_INVALID`, `REGISTRY_SCHEMA_ERROR`, `REGISTRY_DUPLICATE_ID`,
`REGISTRY_SOURCE_INVALID` — les 5 exemples du brief, aucun code
supplémentaire inventé (§20 : « ne pas créer une centaine de codes
inutiles »).

## Tests créés

41 nouveaux tests :

- `tests/unit/registry/test_loader.py` (16 tests) — couvre les scénarios
  §25.1 à §25.9, §25.11, §25.12, §25.14 applicables au loader générique
  (entrée valide/invalide, champ manquant, mauvais type, doublons, dossier
  vide/inexistant, YAML invalide, lookup connu/inconnu, ordre déterministe,
  règle « pas de dernier qui gagne »).
- `tests/unit/registry/test_model_registry.py` (6 tests).
- `tests/unit/registry/test_runtime_registry.py` (4 tests) — inclut la
  vérification explicite que le lookup utilise `name`, pas un `runtime_id`
  inventé.
- `tests/unit/registry/test_quantization_registry.py` (4 tests) — inclut
  la vérification que `gpu_architecture_required` reste `None` (placeholder).
- `tests/unit/registry/test_hardware_defaults.py` (7 tests) — couvre §28 :
  chargement du vrai fichier, valeurs connues inchangées, TBD restent
  `None` (jamais `0`/`False`), fichier absent, champ requis manquant.
- `tests/golden/test_registry_non_responsibility.py` (5 tests, §26) —
  analyse statique des imports (AST) : `registry/` n'importe aucun module
  métier interdit, n'importe aucune bibliothèque réseau/sous-processus,
  l'API publique ne contient aucun nom suggérant détection/décision.
- `tests/golden/test_quantization_no_price_field.py` (2 tests, §27,
  G-price-absent) — aucun nom de champ n'évoque un prix ; un champ intrus
  `price_usd` fourni à la validation est silencieusement ignoré par
  Pydantic (comportement vérifié explicitement, pas supposé).
- `tests/unit/test_core_errors.py` — étendu (1 test dédié à `RegistryError`
  + ajout à la liste des 14 catégories).

Toutes les fixtures (`tests/unit/registry/conftest.py`) utilisent des
identifiants `example-*` synthétiques, 100 % hors-ligne, aucune donnée de
production (§23, §31).

## Tests réellement exécutés

**Tous.** Le sandbox dispose désormais d'un accès réseau (contrairement à
ÉTAPE 5.0/5.1) : `pip install -e ".[dev]"` a réellement installé
`pydantic`, `PyYAML`, `pytest`, `ruff`, `mypy`. Aucune commande n'a été
« considérée verte » sans exécution (§35).

## Résultats

```
pytest -q          → 128 passed (87 hérités de 5.0/5.1, aucune régression + 41 nouveaux)
ruff check .        → All checks passed! (0 erreur)
ruff format --check . → 0 écart
mypy                 → Success: no issues found in 40 source files
```

## Régression 5.0 / 5.1

Aucune. Les 87 tests hérités passent tous, sans modification de leur
logique (seuls des ajustements de style — imports triés, `Optional[X]` →
`X | None`, retours à la ligne — ont été appliqués dans le commit séparé
de nettoyage, voir « Git commit »). `tests/golden/test_core_dependency_isolation.py`
passe toujours : `core/` n'importe toujours aucun module métier, y compris
après l'ajout de `RegistryError`.

## Git

Avant 5.2 : `git status` propre (après `12548f8` et `00f4975`).

**Trois commits produits durant cette session**, dont seul le troisième
correspond au périmètre strict de 5.2 :

1. `12548f8` — `docs(architecture): ÉTAPE 5.1A — decision on DeploymentPlan placement (Option C)`
   (travail de l'étape précédente, resté non committé, commité séparément
   avant de commencer 5.2 pour ne pas le mélanger au commit 5.2).
2. `00f4975` — `chore(5.0/5.1): close deferred quality validation (pytest/ruff/mypy)`
   (validation réelle demandée explicitement par HANDOFF_5.1.md avant de
   commencer 5.2 ; correction des 35 erreurs ruff pré-existantes ; **hors
   périmètre strict de 5.2**, donc committé séparément).
3. **Commit 5.2** (unique, voir ci-dessous) — `feat(registry): implement declarative registries`.

`git status` final après le commit 5.2 : propre (vérifié).

## PROJECT_STATE

Mis à jour : tableau des étapes (5.1A ✅, 5.2 ✅, 5.3 à venir), décision
5.1A marquée résolue, section dédiée au placeholder
`gpu_architecture_required`, TBD légitimes actualisés (données de
production des registries listées comme volontairement absentes), section
Tests réécrite pour refléter l'exécution réelle, décisions prises à 5.2
listées séparément des décisions 5.1.

## HANDOFF

Ce document (`docs/handoffs/HANDOFF_5.2.md`).

## Décisions prises

- `DeploymentPlan` reste dans `core/` (5.1A, OPTION C — rappel, décidé à
  l'étape précédente, pas re-décidé ici).
- `RegistryError` ajoutée à `core/errors.py`, 14ᵉ catégorie.
- Une entrée Registry = un fichier YAML (ÉTAPE 4.2 §2).
- Parcours trié des fichiers → lookup déterministe.
- Dossier absent = erreur (`REGISTRY_SOURCE_INVALID`) ; dossier vide =
  registre vide valide (§25.7/§25.8, deux cas distincts).
- Doublon d'ID = toujours une erreur, jamais « le dernier gagne » (§18).
- `RuntimeRegistry` : clé de lookup = `name` (pas de `runtime_id` inventé).
- Registries immuables après chargement : pas d'accès public au dict
  interne (§19).
- Pas de support JSON pour les registries (uniquement YAML, §29).
- `gpu_architecture_required` : `Any` PLACEHOLDER (extension du principe
  5.1A, pas une nouvelle décision architecturale).
- `UP042` (ruff) ignoré et documenté dans `pyproject.toml` — le contrat
  ÉTAPE 4.2 §4 fixe littéralement `class X(str, Enum)`.

## Décisions NON prises

- Forme finale de `HardwareProfile`/`MemoryEstimate`/`CompatibilityVerdict`/
  `ExplanationTrace` — non anticipée, aucun stub métier créé (§32).
- `DeploymentPlan` frozen ou non — non tranché (hérité de 5.1).
- Aucun wrapper `Provenance` séparé — non inventé, absent du contrat.
- Stratégie de sérialisation « référencé, pas dupliqué » de
  `hardware_snapshot` — non tranchée (appartient à `StorageManager`, 5.8+).

## TBD

Voir `docs/PROJECT_STATE.md` § TBD légitimes (liste consolidée). Nouveaux
TBD introduits par 5.2 : type définitif de `gpu_architecture_required` ;
données de production des trois registries (volontairement absentes).

## Problèmes connus

- Aucun bloquant. Les 35 erreurs `ruff` pré-existantes de 5.0/5.1 (jamais
  détectées faute de réseau) ont été corrigées dans un commit dédié avant
  le début du code 5.2 — voir « Git ».
- `ExplanationTrace` (un des 4 placeholders de `DeploymentPlan`) reste
  totalement non défini dans ÉTAPE 4.2 (P13 de l'audit 4.1, « recommandé
  non bloquant ») — hérité de 5.1A, non aggravé ni résolu par 5.2.

## Éléments volontairement NON implémentés

- Hardware Detection, Hardware Probe (5.3).
- Compatibility Engine, Memory Engine, Decision Engine, Fallback Engine
  (5.4-5.7).
- Download Manager, Storage Manager, Runtime Manager, Validation Engine,
  Benchmark Engine, Diagnostics Engine (5.8-5.12).
- CLI finale, `install.sh` fonctionnel (5.13).
- Données de production des registries (`qwen3.8-27b.yaml`,
  `llama_cpp.yaml`, `vllm.yaml`, `sglang.yaml`, fichiers de quantization) —
  Registry générique uniquement, comme demandé (§10/§23).
- Support JSON pour le loader Registry (uniquement YAML — §29 : un seul
  parser).
- Retypage des 4 `Any` de `DeploymentPlan` (§33 — explicitement hors
  périmètre 5.2).
- Système de signature cryptographique / checksum pour la provenance (§14 —
  appartient à `security/`, étape future).

## Instructions précises pour 5.3

1. `hardware/profile.py` doit être écrit comme un **module de schémas
   purs** (`GpuRaw`, `HardwareRaw`, `StorageMount`, `GpuArchitectureFamily`,
   `VramSafetyClass`, `HardwareInterpreted`, `HardwareProfile` — ÉTAPE 4.2
   §5), sans importer `core.deployment_plan` ni `registry.*` en retour (pas
   de cycle). `hardware/detector.py` et `hardware/probes.py` (le *moteur*)
   peuvent importer `hardware/profile.py` librement, mais restent
   strictement interdits d'import depuis `core/` ou `registry/`.
2. Dès que `hardware/profile.py` existe : retyper
   `core/deployment_plan.py::DeploymentPlan.hardware_snapshot` (`Any` →
   `HardwareProfile`) ET
   `registry/quantizations/schema.py::QuantizationDescriptor.gpu_architecture_required`
   (`Any` → `GpuArchitectureFamily`) — deux retypages indépendants, mêmes
   principes (voir ARCHITECTURE_DECISION_5.1A.md §13).
3. Réécrire `tests/golden/test_core_dependency_isolation.py` et
   `tests/golden/test_registry_non_responsibility.py` pour distinguer
   explicitement schémas (désormais autorisés depuis `core/`/`registry/`)
   et moteurs (toujours interdits) — ne pas simplement retirer `hardware`
   de la liste interdite en bloc.
4. Ne pas créer `compatibility/`, `memory/`, `decision/` prématurément —
   seul `hardware/` est dans le périmètre de 5.3.
5. `ModelRegistry`/`RuntimeRegistry`/`QuantizationRegistry` sont prêts à
   être consommés en lecture seule par le futur `HardwareDetector` ou
   `CompatibilityEngine` — aucune modification de `registry/` n'est
   attendue pour 5.3.
