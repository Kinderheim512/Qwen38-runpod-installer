# HANDOFF — ÉTAPE 5.0

## Projet

Qwen3.8-27B RunPod Intelligent Installer — Deployment Intelligence Engine.

## Étapes architecturales validées

ÉTAPE 1 (Spécification), ÉTAPE 2 (Validation technique), ÉTAPE 3 (Architecture),
ÉTAPE 4 (Conception technique), ÉTAPE 4.1 (Audit), ÉTAPE 4.2 (Corrections —
11 corrections obligatoires de l'audit 4.1 appliquées), ÉTAPE 4.3 (Validation
finale — 4 corrections de cohérence appliquées). Verdict cumulé : 🟢 PRÊTE POUR
ÉTAPE 5.

Documents de référence effectivement fournis pour cette étape :
`qwen38-27b-runpod-etape2.md`, `etape4_2-conception-technique-corrigee.md`,
`etape4_3-correction-coherence.md`. **Le document ÉTAPE 3 (architecture définitive)
n'a pas été fourni comme référence directe** — seules ses conclusions, citées dans
ÉTAPE 4.2/4.3, ont été utilisées. Voir `docs/adr/README.md`.

## Étape actuelle

ÉTAPE 5.0 — Initialisation du repository. **Terminée** (voir Verdict en fin de
document).

## Objectif de 5.0

Préparer un repository propre, reproductible, prêt à recevoir l'implémentation de
l'ÉTAPE 5.1 — Core Types + Schemas. Aucune logique métier.

## Repository initial state

Repository inexistant avant cette étape (sandbox vide, pas de Git, pas de fichiers
projet). État constaté en tout début d'ÉTAPE 5.0 : aucun fichier, aucun `.git`,
Python 3.12.3 disponible dans l'environnement d'exécution (`/usr/bin/python3`),
aucun environnement virtuel, aucune dépendance installée.

## Modifications réalisées

- Initialisation Git (`git init`) + `.gitignore` complet.
- Création de l'arborescence complète validée par ÉTAPE 4.2 §2 / confirmée par
  ÉTAPE 4.3 (package `qwen38_installer/` avec 19 sous-packages, `tests/`
  4 sous-dossiers, `docs/`, `docs/adr/`, `docs/handoffs/`, `scripts/`).
- `__init__.py` vides (marqueurs de package) dans tous les sous-packages —
  **aucune classe, aucune fonction, aucune logique métier**.
- `pyproject.toml` : métadonnées, dépendance runtime unique (`pydantic>=2.6,<3`,
  cohérente avec la décision ferme ÉTAPE 4.2 §1), dépendances de dev (pytest,
  pytest-mock, ruff, mypy), configuration pytest/ruff/mypy.
- `registry/hardware_defaults.yaml` créé avec les valeurs **déjà validées** dans
  ÉTAPE 4.2 §10 / ÉTAPE 4.3 §4 (`schema_version: "1.0.1"`) — aucune valeur inventée,
  toutes sourcées des documents de référence, y compris les champs `null` marqués
  `[TBD]`.
- `install.sh` : placeholder minimal qui affiche un message et sort en erreur — ne
  contient AUCUNE des 5 étapes du contrat réel (différé à l'ÉTAPE 5.13).
- `.env.example` (jamais de vrai secret) préparant `HF_TOKEN` et variables RunPod.
- Tests de sanité (`tests/unit/test_sanity_import.py`,
  `tests/unit/test_sanity_structure.py`) — vérifient uniquement l'importabilité du
  package et la présence de la structure de dossiers, aucun composant métier.
- Documentation : `README.md`, `docs/development.md`, `docs/PROJECT_STATE.md`,
  `docs/adr/README.md` (placeholder expliquant l'absence de contenu ADR),
  `scripts/README.md`.
- Un commit Git unique : `chore(repo): initialize project repository`.

## Fichiers créés

```
.gitignore
.env.example
README.md
install.sh
pyproject.toml
docs/PROJECT_STATE.md
docs/development.md
docs/adr/README.md
docs/handoffs/HANDOFF_5.0.md
scripts/README.md
qwen38_installer/__init__.py
qwen38_installer/registry/hardware_defaults.yaml
qwen38_installer/{core,hardware,registry,registry/models,registry/runtimes,
  registry/quantizations,compatibility,memory,decision,fallback,download,storage,
  runtime_manager,runtime_manager/adapters,configuration,validation,benchmark,
  diagnostics,profiles,logging,security,cli}/__init__.py  (19 fichiers vides)
qwen38_installer/{registry/models,registry/runtimes,registry/quantizations,
  profiles}/data/.gitkeep  (4 fichiers)
tests/__init__.py
tests/{unit,integration,golden,simulation}/__init__.py
tests/unit/test_sanity_import.py
tests/unit/test_sanity_structure.py
```

Aucun fichier de logique métier (`types.py`, `errors.py`, `profile.py`,
`detector.py`, `engine.py`, `schema.py`, données YAML de modèles/runtimes/
quantizations, `cli/main.py`, etc.) n'a été créé — conformément à la règle absolue
§3.

## Fichiers modifiés

Aucun (repository initial vide — création uniquement).

## Dépendances ajoutées

- Runtime : `pydantic>=2.6,<3`.
- Dev (extra `[dev]`) : `pytest>=8.0`, `pytest-mock>=3.14`, `ruff>=0.6`,
  `mypy>=1.10`.

**Aucune dépendance n'a pu être réellement installée dans cet environnement
d'exécution** (voir Problèmes connus — sandbox sans accès réseau sortant).

## Commandes de validation exécutées

```bash
git init && git status
python3 --version                     # 3.12.3 (environnement d'exécution local ;
                                       # ne fixe PAS la version plancher du projet,
                                       # qui reste [TBD]/provisoire, voir Décisions)
find . -name "*.py" | xargs -n1 python3 -m py_compile   # compilation syntaxique
PYTHONPATH=. python3 -c "import qwen38_installer; ..."   # import manuel, tous les
                                                           # sous-packages
pip3 install --break-system-packages --quiet pytest      # ÉCHEC — pas d'accès réseau
git add -A && git commit -m "chore(repo): initialize project repository"
```

`pytest`, `ruff`, `mypy` **n'ont pas pu être exécutés réellement** dans ce
sandbox (pas d'accès réseau sortant pour installer les dépendances de dev). Une
vérification manuelle équivalente a été faite : compilation syntaxique de tous les
fichiers `.py` du repository (succès) et import manuel de `qwen38_installer` et de
ses 19 sous-packages sans dépendance externe (succès, car aucun module ne dépend
encore de `pydantic` à ce stade — les `__init__.py` sont vides).

## Résultats des tests

```
py_compile (tous les .py)             ✓ (0 erreur)
import manuel qwen38_installer + 19 sous-packages   ✓
pytest                                ✗ NON EXÉCUTÉ — pip indisponible hors-ligne
ruff check / ruff format --check      ✗ NON EXÉCUTÉ — pip indisponible hors-ligne
mypy                                  ✗ NON EXÉCUTÉ — pip indisponible hors-ligne
```

## Git

- Dépôt initialisé (`git init`), branche `master`.
- Un seul commit : `chore(repo): initialize project repository`.
- Aucun secret commité (`.env.example` seulement, `.gitignore` couvre `.env`).

## Décisions prises

Toutes non architecturales — choix d'outillage local à l'ÉTAPE 5.0, autorisés par
le brief (§7-§9 : signaler clairement, marquer provisoire si nécessaire) :

1. Version Python plancher : **`>=3.11`** — provisoire. Aucune version n'est fixée
   dans les documents de référence (ÉTAPE 4.2 §1 la marque explicitement `[TBD]`).
   Choisie car compatible avec Pydantic v2 et les fonctionnalités de typing
   utilisées (`Generic[T]`, `X | Y`), et raisonnablement disponible sur les images
   RunPod récentes. **À confirmer/reviser explicitement en ÉTAPE 5.1 ou plus tard.**
2. Build backend : `hatchling` (simple, standard, aucune dépendance système
   supplémentaire).
3. Outil de lint + formatage unique : `ruff` (au lieu de Black+isort+Flake8
   séparés), conformément à la consigne §9 « ne pas multiplier les outils ».
4. Type checker : `mypy`, assoupli (`disallow_untyped_defs = false`) tant que les
   modules métier ne sont pas implémentés.
5. `pydantic>=2.6,<3` ajoutée comme unique dépendance runtime du socle — cohérente
   avec la décision ferme (non provisoire) de l'ÉTAPE 4.2 §1 ; ce n'est pas une
   dépendance lourde au sens de l'interdiction §8 (qui vise torch/CUDA/vLLM/
   SGLang/llama.cpp/transformers/modèles).

## Décisions NON prises

- Aucune décision architecturale (structure des modules, contrats de types,
  algorithmes, State Machine, seuils, formules) n'a été prise ou modifiée. Les
  contrats de l'ÉTAPE 4.2/4.3 sont repris tels quels.
- Aucune valeur technique (VRAM, quantization, scores, seuils, GDN,
  `unknown_widening_multiplier`) n'a été inventée. `hardware_defaults.yaml` ne
  contient que des valeurs déjà validées dans les documents de référence ou
  explicitement `null`/`[TBD]` comme dans ces mêmes documents.
- Version Python plancher définitive : non tranchée (voir Décisions #1, provisoire).
- Stratégie de backoff du Download Manager (linéaire/exponentiel) : non tranchée,
  conforme au `[TBD]` explicite de l'ÉTAPE 4.3 §4.

## TBD

Voir `docs/PROJECT_STATE.md` § TBD légitimes pour la liste complète héritée des
documents de référence. Ajout propre à l'ÉTAPE 5.0 :

- Contenu de `docs/adr/` (ADR-001 à ADR-006) — à recopier depuis le document
  ÉTAPE 3 dès qu'il sera disponible comme référence.
- Validation réelle de `pytest`/`ruff`/`mypy` dans un environnement avec accès
  réseau (non exécutable dans le sandbox de cette session).
- `requirements-bootstrap.txt` (mentionné par le contrat `install.sh`, ÉTAPE 4.2
  §1) — non créé à l'ÉTAPE 5.0, différé à l'ÉTAPE 5.13 avec le reste du contrat
  `install.sh`.

## Problèmes connus

- **Sandbox sans accès réseau sortant.** `pip install` échoue systématiquement
  (`No matching distribution found`). Aucune des dépendances déclarées dans
  `pyproject.toml` (`pydantic`, `pytest`, `pytest-mock`, `ruff`, `mypy`) n'a pu être
  réellement installée ni exécutée dans cette session. La vérification effectuée
  (compilation syntaxique + import manuel sans dépendance) est un **substitut
  partiel**, pas une exécution réelle de la suite de tests. **Action requise avant
  de considérer 5.0 totalement clos** : exécuter `pip install -e ".[dev]" && pytest
  && ruff check . && mypy` dans un environnement avec accès réseau (poste de
  développement local ou pod RunPod), et corriger tout écart éventuel.
- Le document ÉTAPE 3 (architecture définitive) n'a pas été fourni comme référence
  à cette étape — seules ses conclusions citées dans ÉTAPE 4.2/4.3 ont pu être
  utilisées. `docs/adr/` reste vide en conséquence (voir `docs/adr/README.md`).

## Contraintes importantes

- Ne jamais implémenter de logique métier avant l'ÉTAPE 5.1+ (règle absolue §3 du
  brief 5.0, respectée ici : aucun `types.py`/`errors.py`/`profile.py`/`engine.py`/
  `schema.py` créé).
- Ne jamais inventer de constante numérique/technique non confirmée (§12) — respecté
  : `hardware_defaults.yaml` ne contient que des valeurs déjà validées ou `null`.
- `install.sh` ne doit contenir aucune logique métier (§14, §1 ÉTAPE 4.2) — le
  placeholder actuel ne fait qu'échouer explicitement avec un message.
- Toute contradiction architecturale découverte doit être signalée dans
  `docs/handoffs/ARCHITECTURE_ISSUE_5.0.md`, pas résolue silencieusement — **aucune
  contradiction n'a été détectée pendant cette étape**, ce fichier n'a donc pas été
  créé.

## Prochaine étape

ÉTAPE 5.1 — Core Types + Schemas.

## Instructions précises pour ÉTAPE 5.1

1. **Avant tout**, dans un environnement avec accès réseau : exécuter
   `pip install -e ".[dev]"` puis `pytest && ruff check . && mypy` pour valider
   réellement le socle créé en 5.0 (non fait ici, voir Problèmes connus). Si des
   écarts apparaissent, les corriger avant de commencer 5.1, et documenter la
   correction dans un HANDOFF dédié ou un amendement à celui-ci — ne pas modifier
   silencieusement les contrats de l'ÉTAPE 4.2/4.3 à cette occasion.
2. Implémenter `qwen38_installer/core/types.py` : `Confidence` (enum 5 valeurs),
   `EvidenceLevel` (enum 6 valeurs), `ValueWithConfidence[T]` (avec la validation
   `model_post_init` qui interdit `value is not None` quand
   `confidence == Confidence.UNKNOWN`), `SchemaVersioned`. Contrat exact : ÉTAPE 4.2
   §4.
3. Implémenter `core/errors.py` (hiérarchie `InstallerError`), `core/events.py`
   (`EventBus` + dataclasses d'événements), `core/state_machine.py`
   (`DeploymentState`, transitions explicites — 18 états, y compris
   `DOWNLOAD_RETRYING` ajouté en ÉTAPE 4.3 §4), `core/deployment_plan.py`
   (`DeploymentPlan` Pydantic).
4. Écrire les tests unitaires correspondants dans `tests/unit/`, y compris au moins
   un test golden exerçant explicitement `Confidence.UNKNOWN` pour
   `ValueWithConfidence` (convention fixée dans `docs/development.md`).
5. Recopier ADR-001 à ADR-006 dans `docs/adr/` si le document ÉTAPE 3 devient
   disponible comme référence pendant cette étape (sinon, laisser `docs/adr/README.md`
   tel quel et le signaler à nouveau dans le HANDOFF de 5.1).
6. Mettre à jour `docs/PROJECT_STATE.md` et créer `docs/handoffs/HANDOFF_5.1.md` en
   fin d'étape, avec le même niveau de rigueur factuelle que ce document.
