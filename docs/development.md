# Conventions de développement

Ce document fixe les conventions de développement pour l'implémentation du projet
(ÉTAPE 5 et suivantes). Il doit rester cohérent avec les contrats définis en
ÉTAPE 4.2 / ÉTAPE 4.3 ; toute contradiction découverte doit être signalée dans
`docs/handoffs/ARCHITECTURE_ISSUE_<étape>.md`, jamais résolue silencieusement ici.

## Formatage et lint

- **Ruff** est l'outil unique retenu pour le lint et le formatage (pas de Black +
  isort + Flake8 séparés — une seule stratégie, ÉTAPE 5.0 §9).
- Ligne à 100 caractères maximum.
- `ruff check .` et `ruff format --check .` doivent passer avant tout commit
  touchant à `qwen38_installer/` ou `tests/`.

## Typage

- **mypy** est utilisé pour le type checking statique.
- Tous les contrats sérialisables (`HardwareProfile`, `DeploymentPlan`, registries,
  rapports) sont des modèles **Pydantic v2** (décision ferme, ÉTAPE 4.2 §1).
- Les objets internes non sérialisés (résultats intermédiaires de calcul, structures
  de pseudo-code) peuvent rester de simples `dataclasses` — pas de sur-validation
  inutile.
- `disallow_untyped_defs` est volontairement assoupli tant que les modules métier ne
  sont pas encore implémentés ; à resserrer au fur et à mesure de l'implémentation.

## Tests

- Structure : `tests/{unit,integration,golden,simulation}` (ÉTAPE 4.2 §1, reprise
  telle quelle).
- **Golden tests** (`tests/golden/`) : écrits *en même temps* que les modules
  `decision/` et `fallback/`, pas après — ils servent de spécification exécutable
  (ÉTAPE 4.2 §41, décision proposée #2).
- Chaque contrat utilisant `ValueWithConfidence` doit avoir au moins un test golden
  qui exerce explicitement le chemin `Confidence.UNKNOWN` (ÉTAPE 4.2 §41, décision
  proposée #3).
- `decision/`, `compatibility/`, `memory/` doivent rester testables à 100 % sans
  GPU (aucun appel `subprocess` direct dans ces modules — uniquement via les
  wrappers dédiés de `hardware/probes.py` / `runtime_manager/build.py`).

## Nomenclature et structure des modules

- Un module = une responsabilité, cohérente avec le graphe de dépendances de
  l'ÉTAPE 4.2 §3. Les dépendances interdites listées dans ce même paragraphe
  (ex. `decision → runtime_manager`, `compatibility → decision`, `registry → *`)
  doivent être vérifiées par un test statique d'import une fois les modules
  correspondants implémentés (non fait à l'ÉTAPE 5.0 — les modules n'existent pas
  encore).
- Les constantes de configuration (marges de sécurité, seuils, multiplicateurs)
  n'ont jamais de littéral en dur dans le code : elles sont lues depuis
  `registry/hardware_defaults.yaml` (correction obligatoire #4 de l'Audit ÉTAPE 4.1).
- Aucune valeur `Confidence.UNKNOWN` ne doit jamais recevoir de valeur par défaut
  implicite — la règle absolue du projet (`value` doit rester `None`) est vérifiée
  structurellement par `ValueWithConfidence.model_post_init` (ÉTAPE 4.2 §4).

## Règles Git

- Un commit par étape d'implémentation, autant que possible atomique :
  `feat(core): implement core types`, `feat(registry): implement registries`, etc.
- Pas de commits artificiels multiples pour une même étape.
- Aucun secret, aucun token, aucune donnée technique inventée (VRAM, seuils,
  versions runtime) n'est commité — ces valeurs restent `null`/`TBD` tant qu'elles
  ne sont pas confirmées par une mesure réelle ou un document de référence validé.

## Handoff entre sessions

Chaque étape d'implémentation peut être réalisée dans une nouvelle conversation
Claude, sans accès à la conversation précédente. En fin d'étape :

1. Mettre à jour `docs/PROJECT_STATE.md` (résumé persistant, court).
2. Créer `docs/handoffs/HANDOFF_<étape>.md` (factuel, ne jamais prétendre qu'une
   fonctionnalité existe si elle n'a pas été implémentée et testée).
