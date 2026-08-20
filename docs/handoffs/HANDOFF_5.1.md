# HANDOFF — ÉTAPE 5.1

## Projet

Qwen3.8-27B RunPod Intelligent Installer — Deployment Intelligence Engine.

## Étapes validées

ÉTAPE 1 à 4.3 : validées (voir `docs/handoffs/HANDOFF_5.0.md` pour le détail).
ÉTAPE 5.0 : réalisée. ÉTAPE 5.1 (celle-ci) : réalisée avec réserves — voir
Verdict en fin de document.

## Étape réalisée

ÉTAPE 5.1 — Core Types + Schemas.

## Objectif

Implémenter le socle de types et de contrats du projet : `Confidence`,
`EvidenceLevel`, `ValueWithConfidence[T]`, `SchemaVersioned`, hiérarchie
`InstallerError`, `EventBus`, `DeploymentState`/State Machine, `DeploymentPlan`.
Aucun module métier au-dessus de `core/`.

## État initial

Repository ÉTAPE 5.0 intact et conforme à son propre HANDOFF (vérifié :
`git status` propre, un seul commit `chore(repo): initialize project
repository`, `qwen38_installer/core/` ne contenait que `__init__.py` vide).
`docs/PROJECT_STATE.md` et `docs/handoffs/HANDOFF_5.0.md` lus et cohérents
entre eux avant toute modification.

**Validation du socle 5.0 tentée en tout début d'étape (§6 du brief) :**
`pip install -e ".[dev]"` échoue — sandbox sans accès réseau sortant (déjà
signalé en ÉTAPE 5.0). Tentative additionnelle via `uv` : échoue également
(même cause — 403 sur `pypi.org`, confirmé par `curl -v`). Tentative via
`apt-get install python3-pydantic` : le paquet n'est ni en cache local ni
installable hors-ligne, et de toute façon la version disponible dans les
dépôts Ubuntu (`1.10.14`) est **Pydantic v1**, incompatible avec le contrat
`pydantic>=2.6,<3` (ÉTAPE 4.2 §1). **TESTS OUTILS 5.0 NON EXÉCUTABLES** — noté
conformément à ÉTAPE 5.1 §6, sans bloquer l'implémentation.

## Fichiers créés

```
qwen38_installer/core/types.py             # Confidence, EvidenceLevel, ValueWithConfidence[T], SchemaVersioned
qwen38_installer/core/errors.py            # InstallerError + 13 sous-classes
qwen38_installer/core/events.py            # Event, EventBus
qwen38_installer/core/state_machine.py     # DeploymentState (19 états), TRANSITIONS, StateMachine
qwen38_installer/core/deployment_plan.py   # DecisionField, PlanDecision, FallbackAttempt, DeploymentPlan
tests/unit/test_core_types.py
tests/unit/test_core_errors.py
tests/unit/test_core_events.py
tests/unit/test_state_machine.py
tests/unit/test_deployment_plan.py
tests/golden/test_value_with_confidence_unknown.py
tests/golden/test_core_dependency_isolation.py
docs/handoffs/ARCHITECTURE_ISSUE_5.1.md
docs/handoffs/HANDOFF_5.1.md               # ce fichier
```

## Fichiers modifiés

```
qwen38_installer/core/__init__.py   # vide (5.0) -> API publique du package core
docs/PROJECT_STATE.md               # mis à jour (5.0 -> 5.1)
```

Aucun autre fichier du repository 5.0 n'a été touché (README, pyproject.toml,
install.sh, .gitignore, .env.example, tests de sanité, etc. — inchangés).

## Contrats implémentés

- **`Confidence`** (5 valeurs exactes) et **`EvidenceLevel`** (6 valeurs
  exactes), conformes à ÉTAPE 4.2 §4, aucune valeur ajoutée/retirée.
- **`ValueWithConfidence[T]`** : `value`, `confidence`, `source`, `reason` ;
  règle UNKNOWN appliquée par `model_post_init` (comme prescrit par le
  HANDOFF_5.0.md et ÉTAPE 4.2 §4) — lève `ValueError` si
  `confidence == UNKNOWN and value is not None`, y compris pour les valeurs
  "falsy" (`0`, `False`, `""` — testé explicitement, voir golden test).
- **`SchemaVersioned`** : `schema_version: str`, validation de format semver
  simple (`Field(pattern=...)`), pas de migration (hors périmètre, ÉTAPE 5.1
  §11).
- **`InstallerError`** + `HardwareError`, `CompatibilityError`,
  `DecisionError`, `MemoryEngineError`, `DownloadError`, `StorageError`,
  `RuntimeInstallError`, `ConfigurationError`, `ValidationError`,
  `BenchmarkError`, `SecurityError`, `ReplayError`, `IllegalTransitionError`
  (13 catégories, conformes à ÉTAPE 4.2 §31 — noms EXACTS du document de
  référence, PAS les noms paraphrasés dans le brief ÉTAPE 5.1 §12 qui
  utilisait à tort « MemoryError »/« RuntimeError » : le contrat ÉTAPE 4.2 les
  renomme explicitement en `MemoryEngineError`/`RuntimeInstallError` pour ne
  pas masquer les exceptions natives Python — l'ÉTAPE 4.2 fait foi, §4 du
  brief 5.1 lui-même le confirme). Chaque exception porte les 5 champs
  prescrits (`code`, `message`, `cause`, `context`, `recommended_action`) +
  `to_dict()`.
- **`EventBus`/`Event`** : `subscribe`, `subscribe_all`, `unsubscribe`,
  `emit(event_type, deployment_id=None, **payload)`. Décisions de tooling
  documentées dans le code et dans `PROJECT_STATE.md`.
- **`DeploymentState`** : **19 états** (correction du décompte, voir §
  Problèmes connus), **`TRANSITIONS`** conforme à ÉTAPE 4.2 §13 corrigé par
  ÉTAPE 4.3 §4 (`DOWNLOAD_RETRYING` ajouté, `DOWNLOADING` ne transite plus
  jamais vers `FALLBACK`), **`TERMINAL_STATES`** (`SUCCESS`, `ABORTED`,
  `FAILED`), **`StateMachine`** (`transition`, `can_transition`, `is_terminal`,
  `history`) — lève `IllegalTransitionError` sur transition refusée ou état
  terminal.
- **`DeploymentPlan`**/`PlanDecision`/`DecisionField[T]`/`FallbackAttempt` :
  implémentés avec **4 champs PLACEHOLDER `Any`** (`hardware_snapshot`,
  `memory_estimate`, `explanation`, `PlanDecision.backend_verdict`) — voir
  `docs/handoffs/ARCHITECTURE_ISSUE_5.1.md` pour la justification complète.
  Les méthodes opérationnelles (`from_candidate`, `save`, `load`, `compare`,
  `export`, ÉTAPE 4.2 §12) ne sont PAS implémentées (dépendent de
  `StorageManager`/Decision Engine/Diagnostics, hors périmètre §3/§45).

## API publique

`qwen38_installer.core.__init__` réexporte explicitement (pas de `import *`
implicite) : `Confidence`, `EvidenceLevel`, `SchemaVersioned`,
`ValueWithConfidence`, les 13 sous-classes d'`InstallerError` +
`InstallerError` lui-même, `Event`, `EventBus`, `EventHandler`,
`DeploymentState`, `TRANSITIONS`, `TERMINAL_STATES`, `StateMachine`,
`DecisionField`, `PlanDecision`, `FallbackAttempt`, `DeploymentPlan`.

## Tests créés

37 tests unitaires (`tests/unit/test_core_types.py`,
`test_core_errors.py`, `test_core_events.py`, `test_state_machine.py`,
`test_deployment_plan.py`) + 6 tests golden (`test_value_with_confidence_unknown.py` :
3 tests couvrant explicitement le cas positif UNKNOWN+None, le cas négatif
UNKNOWN+value pour plusieurs types, et le cas des valeurs "falsy" ;
`test_core_dependency_isolation.py` : 3 tests vérifiant que `core/` n'importe
aucun module métier).

## Tests exécutés

**Réellement exécutés dans ce sandbox** (aucune dépendance à `pydantic`,
donc possible malgré l'absence de réseau) :

1. `py_compile` sur l'intégralité du repository — succès, 0 erreur de syntaxe.
2. `core/errors.py`, `core/state_machine.py`, `core/events.py` chargés et
   exécutés directement (contournement de `core/__init__.py`, qui lui importe
   `deployment_plan.py`/`types.py` — dépendants de `pydantic`), avec des
   assertions couvrant : renommage `MemoryEngineError`/`RuntimeInstallError`,
   `to_dict()`, 19 états, `DOWNLOAD_RETRYING`, protection des états terminaux,
   `FALLBACK` absent des transitions de `DOWNLOADING`, isolation des erreurs
   d'`EventBus`. Toutes les assertions passent.
3. `tests/golden/test_core_dependency_isolation.py` — les 3 fonctions de test
   ont été exécutées directement (module ne dépendant que d'`ast`/`pathlib`,
   pas de `pydantic`, pas besoin de `pytest`) : **succès réel, confirmé**.

**NON exécutés réellement** (nécessitent `pydantic>=2.6,<3` — absent, et
irrécupérable hors-ligne dans ce sandbox, voir § État initial) :

- `core/types.py`, `core/deployment_plan.py` eux-mêmes (import direct impossible).
- `tests/unit/test_core_types.py`, `test_core_errors.py` (utilise
  `pydantic.ValidationError` en toile de fond via les imports du module core),
  `test_core_events.py`, `test_state_machine.py`, `test_deployment_plan.py`
  via `pytest` (le collecteur pytest importerait `qwen38_installer.core`, donc
  `pydantic`).
- `tests/golden/test_value_with_confidence_unknown.py`.
- `ruff check .`, `ruff format --check .`, `mypy` — aucun des trois outils
  n'a pu être installé.

Tous ces fichiers ont été relus manuellement et vérifiés par compilation
syntaxique uniquement. **Ne jamais considérer cela comme équivalent à une
exécution pytest réelle.**

## Résultats

```
py_compile (tous les .py, repo entier)                          ✓
import qwen38_installer (racine, régression 5.0)                ✓
core/errors.py     (exécution directe, hors pytest)              ✓
core/state_machine.py (exécution directe, hors pytest)           ✓
core/events.py     (exécution directe, hors pytest)               ✓
tests/golden/test_core_dependency_isolation.py (exécution directe) ✓ (3/3)
core/types.py, core/deployment_plan.py (import direct)           ✗ NON EXÉCUTÉ — pydantic absent
pytest (suite complète)                                           ✗ NON EXÉCUTÉ — pydantic/pytest absents
ruff check . / ruff format --check .                              ✗ NON EXÉCUTÉ — ruff absent
mypy                                                               ✗ NON EXÉCUTÉ — mypy absent
```

## Git

```bash
git status   # propre avant modification (working tree clean, HEAD = 14349fa)
# ... modifications de cette étape ...
git add -A
git commit -m "feat(core): implement core types and schemas"
```

Un seul commit pour 5.1, comme prescrit (§40). Aucun secret, aucun `.venv`,
aucun cache commité (vérifié via `git status --short` avant commit).

## Décisions prises

Voir `docs/PROJECT_STATE.md` § Décisions prises à l'ÉTAPE 5.1 — résumé :
ordre/isolation des erreurs d'`EventBus`, format semver de `schema_version`,
4 champs `Any` PLACEHOLDER dans `DeploymentPlan`/`PlanDecision` (voir
`ARCHITECTURE_ISSUE_5.1.md`), `code="ILLEGAL_TRANSITION"` déterministe.

**Correction (pas une nouvelle décision) : `DeploymentState` compte 19 états,
pas 18.** HANDOFF_5.0.md et PROJECT_STATE.md (version 5.0) affirmaient « 18
états, incluant DOWNLOAD_RETRYING » — en recomptant précisément ÉTAPE 4.2 §13
(18 états listés) + l'ajout ÉTAPE 4.3 §4 (`DOWNLOAD_RETRYING`, un 19e état),
le total exact est 19. Aucune valeur n'a été inventée : c'est la correction
arithmétique d'un total déjà annoncé dans un HANDOFF antérieur, répercutée ici
et dans `PROJECT_STATE.md`.

## Décisions NON prises

- Forme finale de `HardwareProfile`/`MemoryEstimate`/`CompatibilityVerdict`/
  `ExplanationTrace` (types réels des 4 champs PLACEHOLDER).
- `DeploymentPlan` `frozen=True` ou non au niveau Pydantic — non tranché
  (contrat ÉTAPE 4.2 §12 muet sur ce point).
- Stratégie de résolution de la tension `core` vs `DeploymentPlan` — voir
  `ARCHITECTURE_ISSUE_5.1.md` § Décision requise (options a/b), à trancher à
  l'ÉTAPE 5.2+.
- Aucune valeur technique (VRAM, seuils, versions, scores) n'a été inventée.

## TBD

Voir `docs/PROJECT_STATE.md` § TBD légitimes (liste complète, hérités +
nouveaux TBD de l'ÉTAPE 5.1).

## Problèmes connus

1. **Sandbox sans accès réseau sortant** (confirmé par `curl -v` sur
   `pypi.org` : la connexion TCP/TLS aboutit mais le contenu attendu n'est
   pas servi — comportement cohérent avec un blocage d'egress au niveau
   infrastructure). `pip`/`uv` ne peuvent installer aucune dépendance.
   `apt-get` ne propose que Pydantic v1 (incompatible avec le contrat) et de
   toute façon non téléchargeable hors-ligne. Conséquence directe : `pytest`,
   `ruff`, `mypy`, et toute exécution de code import ant `pydantic`
   (`core/types.py`, `core/deployment_plan.py`, et tout test qui les importe)
   n'ont pas pu être validés par une exécution réelle dans cette session —
   uniquement par compilation syntaxique et relecture manuelle. **Action
   requise avant de considérer 5.1 définitivement clos** : exécuter
   `pip install -e ".[dev]" && pytest && ruff check . && ruff format --check .
   && mypy` dans un environnement avec accès réseau, et corriger tout écart.
2. **Décompte des états corrigé** (18 → 19) — voir § Décisions prises. Aucun
   comportement du code n'est affecté (le code de 5.1 a toujours implémenté
   les 19 états réels et corrects issus du contrat) ; seule la documentation
   antérieure (HANDOFF_5.0.md, PROJECT_STATE.md v5.0) était inexacte sur le
   total. HANDOFF_5.0.md n'a pas été modifié rétroactivement (les HANDOFFs
   sont des instantanés historiques) ; la correction vit dans ce document et
   dans PROJECT_STATE.md à jour.
3. **Tension architecturale `DeploymentPlan` vs indépendance de `core`** — voir
   `docs/handoffs/ARCHITECTURE_ISSUE_5.1.md`. Résolue de façon pragmatique et
   non bloquante (4 champs `Any` PLACEHOLDER), mais nécessite une décision
   explicite avant/à l'ÉTAPE 5.2+.
4. Document ÉTAPE 3 (architecture définitive) toujours non fourni comme
   référence — `docs/adr/` reste vide (hérité de 5.0, inchangé).

## Contraintes importantes

- `core/` ne dépend d'aucun module métier — **vérifié par test réel exécuté**
  (`tests/golden/test_core_dependency_isolation.py`), pas seulement par
  relecture.
- Aucune donnée métier (VRAM, quantization, scores, seuils) n'a été ajoutée.
- Aucun des modules interdits (§3/§45) n'a été implémenté.
- Les noms de la hiérarchie d'erreurs suivent EXACTEMENT ÉTAPE 4.2 §31, pas la
  paraphrase du brief ÉTAPE 5.1 §12 (`MemoryEngineError`/`RuntimeInstallError`,
  pas `MemoryError`/`RuntimeError`) — conforme à la règle de priorité ÉTAPE
  5.1 §4 (« ÉTAPE 4.2/4.3 = référence architecturale »).

## Prochaine étape

ÉTAPE 5.2 — Registry (chargement YAML → objets validés, `models/`,
`runtimes/`, `quantizations/`).

## Instructions précises pour 5.2

1. **Avant tout**, dans un environnement avec accès réseau : exécuter
   `pip install -e ".[dev]" && pytest && ruff check . && ruff format --check .
   && mypy` pour valider réellement TOUT le travail cumulé de 5.0 et 5.1 (non
   fait ici — voir § Problèmes connus). Corriger tout écart avant de
   poursuivre, sans modifier silencieusement les contrats ÉTAPE 4.2/4.3.
2. Avant d'implémenter les schémas `ModelDescriptor`/`RuntimeDescriptor`/
   `QuantizationDescriptor` (ÉTAPE 4.2 §6-8), **trancher explicitement la
   tension documentée dans `docs/handoffs/ARCHITECTURE_ISSUE_5.1.md`** dès que
   `HardwareProfile`/`MemoryEstimate`/`CompatibilityVerdict` sont sur le point
   d'être codés (options a/b du fichier d'issue) — ne pas la contourner à
   nouveau silencieusement.
3. Respecter le contrat exact des registries (ÉTAPE 4.2 §6-9, chargement
   YAML → Pydantic, `schema_version` par fichier).
4. **Ne pas** ajouter de données Qwen/GPU/VRAM avant que le brief de l'étape
   correspondante l'autorise explicitement — même remarque que pour 5.0/5.1.
5. Mettre à jour `docs/PROJECT_STATE.md` et créer
   `docs/handoffs/HANDOFF_5.2.md` en fin d'étape, avec le même niveau de
   rigueur factuelle (ne jamais déclarer un test exécuté sans preuve).
