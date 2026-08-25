# HANDOFF — ÉTAPE 5.5.3B

## Projet

Qwen3.8-27B RunPod Intelligent Installer — Deployment Intelligence Engine.

## Numérotation

**Proposition de numérotation, par analogie stricte avec 5.4.3A/5.4.3B**
(compatibility → DeploymentPlan). Aucune numérotation « 5.5.3 » n'était
officiellement présente dans le dépôt avant cette étape (vérifié par
`grep -rn "5\.5\.3" docs/` sur `28e35a2` : aucune occurrence). Confirmée
comme numérotation de travail par décision opérateur explicite avant le
lancement de cette étape.

- ÉTAPE 5.5.3A — DESIGN (non commité dans ce dépôt, présenté et validé en
  conversation ; contient notamment la décision d'optionalité §2 ci-dessous).
- ÉTAPE 5.5.3B (celle-ci) — implémentation minimale.

## Étapes validées

ÉTAPE 1 à 5.5.2B : validées (voir `docs/handoffs/HANDOFF_5.5.2B.md`).
ÉTAPE 5.5.3A (design) : validée par l'opérateur en conversation, non
commitée. ÉTAPE 5.5.3B (celle-ci) : réalisée, voir Verdict en fin de
document.

## État initial

Dépôt synchronisé sur `origin/main` (`28e35a2`, message identique à mon
commit local antérieur `4e49904` — contenu strictement identique, hash
réécrit lors du push par l'opérateur). Working tree propre avant toute
modification. 372 tests passants (état de clôture de 5.5.2B).

## Objectif de 5.5.3B

Retyper `DeploymentPlan.memory_estimate` de `Any` vers `MemoryEstimate`
(`qwen38_installer.memory.types`), selon le contrat tranché par le design
5.5.3A, sans toucher à `MemoryEngine`, aux formules mémoire, ni à aucun
module hors périmètre.

## Audit préalable (fait avant toute modification, sur demande explicite)

Recherche exhaustive de tous les sites de construction de `DeploymentPlan`/
`memory_estimate` dans le dépôt (`grep -rn "DeploymentPlan(\|memory_estimate"
--include="*.py" .`) — 3 sites trouvés, tous avec une valeur factice
(`{"placeholder": True}` ou `{}`), aucun autre :

1. `tests/unit/test_deployment_plan.py::_minimal_plan()` (helper réutilisé
   par la majorité des tests positifs du fichier).
2. `tests/unit/test_deployment_plan.py::test_deployment_plan_requires_schema_version`
   (construction directe, test négatif ciblant `schema_version`).
3. `tests/integration/hardware/test_detection_pipeline.py::test_detected_profile_embeds_into_deployment_plan`.

Aucun `conftest.py` ne construit `DeploymentPlan`. Aucun autre mock/fixture
indirect trouvé.

## Décisions appliquées (issues du design 5.5.3A validé)

1. **Type** : `memory_estimate: MemoryEstimate` — import
   `qwen38_installer.memory.types.MemoryEstimate` (schéma pur), jamais
   `qwen38_installer.memory.engine`.
2. **Optionalité** : champ **obligatoire**, aucun défaut, aucun
   `Optional`/`| None` — décision opérateur explicite (nouvelle, sans
   précédent documentaire équivalent à `DECISIONS_5.4.2A.md` §14 pour
   `backend_verdict`).
3. **Cas `total_confidence=UNKNOWN`** : accepté tel quel, sans traitement
   spécial. `memory/types.py` ne porte aucun validateur imposant une
   cohérence entre `total_value_mib`/`total_confidence` — comportement
   hérité, non modifié ici (fichier non touché, voir plus bas).
4. **Sérialisation** et **`frozen=True`** : explicitement laissés TBD, non
   résolus par cette étape — cohérence avec `hardware_snapshot` (même
   nuance non tranchée depuis l'ÉTAPE 5.3).
5. **Golden test d'isolation** : exactement les 3 modifications prescrites,
   ni plus ni moins (voir § Fichiers modifiés).

## Fichiers modifiés (périmètre exact, aucun fichier créé hors ce HANDOFF)

```
M  qwen38_installer/core/deployment_plan.py
M  tests/golden/test_core_dependency_isolation.py
M  tests/integration/hardware/test_detection_pipeline.py
M  tests/unit/test_deployment_plan.py
```

```
git diff --stat
 qwen38_installer/core/deployment_plan.py           | 42 ++++++++---
 tests/golden/test_core_dependency_isolation.py     | 11 ++-
 .../hardware/test_detection_pipeline.py            | 13 +++-
 tests/unit/test_deployment_plan.py                 | 85 ++++++++++++++++++++--
 4 files changed, 130 insertions(+), 21 deletions(-)
```

### `qwen38_installer/core/deployment_plan.py`
- Import ajouté : `from qwen38_installer.memory.types import MemoryEstimate`.
- `memory_estimate: Any = Field(description="PLACEHOLDER…")` →
  `memory_estimate: MemoryEstimate` (aucun défaut).
- Docstring de module et docstring de classe mises à jour (paragraphe
  « Troisième retypage… », liste des PLACEHOLDER restants réduite à
  `explanation` seul).

### `tests/golden/test_core_dependency_isolation.py`
Exactement les 3 changements prescrits :
1. `"memory"` retiré de `FORBIDDEN_TOP_LEVEL_PACKAGES`.
2. `"memory.types"` ajouté à `ALLOWED_BUSINESS_SCHEMA_MODULES`.
3. `"memory": {"memory.engine"}` ajouté à `FORBIDDEN_ENGINE_MODULES_BY_PACKAGE`.
Commentaires explicatifs mis à jour en conséquence (docstring de module +
commentaire au-dessus de la liste blanche).

### `tests/unit/test_deployment_plan.py`
- Nouveau helper `_minimal_memory_estimate()` — construit un `MemoryEstimate`
  reflétant le cas nominal réel actuel de `MemoryEngine.estimate()`
  (`total_value_mib=None`, `total_confidence=Confidence.UNKNOWN`,
  `unknown_components=["gdn_state"]`).
- `_minimal_plan()` et `test_deployment_plan_requires_schema_version`
  utilisent désormais `_minimal_memory_estimate()` au lieu d'un dict factice
  (`{"placeholder": True}` / `{}`).
- 3 tests ajoutés :
  - `test_memory_estimate_accepts_unknown_total_confidence` — confirme
    qu'un `MemoryEstimate` `UNKNOWN` est accepté sans erreur (décision
    opérateur §3).
  - `test_memory_estimate_is_mandatory` — omission du champ → `ValidationError`.
  - `test_memory_estimate_rejects_none` — `memory_estimate=None` → `ValidationError`.

### `tests/integration/hardware/test_detection_pipeline.py`
- Imports ajoutés : `Confidence` (core.types), `ComponentEstimate`,
  `MemoryEstimate` (memory.types).
- `memory_estimate={"placeholder": True}` remplacé par une instance réelle
  `MemoryEstimate(...)` (même forme que `_minimal_memory_estimate()`).
- Aucune autre ligne de ce fichier touchée (l'erreur mypy préexistante
  ligne 81, `backend_verdict="SUPPORTED"` au lieu de l'enum, n'a pas été
  corrigée — hors périmètre, confirmée préexistante avant modification par
  `git stash`).

## Fichiers strictement inchangés (vérifié par `git diff --stat` ciblé)

`qwen38_installer/memory/engine.py`, `qwen38_installer/memory/types.py` —
**0 ligne modifiée, confirmé par `git diff --stat -- <fichier>` vide sur
les deux**. Également inchangés : `hardware/`, `compatibility/`,
`registry/`, `decision/`, le champ `explanation` (reste `Any`),
`docs/PROJECT_STATE.md` (reste obsolète, signalé mais non corrigé, comme
lors des étapes précédentes).

## Vérification explicite : aucun import de `memory.engine` dans `core`

```
grep -rn "memory.engine" qwen38_installer/core/
→ 1 seule occurrence, dans un commentaire de docstring expliquant
  l'interdiction (« jamais `memory.engine` »), aucun import réel.
```

## Tests réellement exécutés

```
python3 -m pytest -q   → 375 passed (372 hérités de 5.5.2B + 3 nouveaux)
ruff check .             → All checks passed
ruff format --check .    → 4 fichiers touchés : "4 files already formatted"
                            (aucun reformatage nécessaire) ; les 4 anciens
                            documents .md non formatés (préexistants,
                            signalés depuis 5.5.2B) restent en l'état,
                            non touchés
mypy .                    → 23 erreurs, TOUTES préexistantes (confirmé par
                            git stash/pop) ; mypy ciblé sur les 3 fichiers
                            Python modifiés (deployment_plan.py,
                            test_core_dependency_isolation.py,
                            test_deployment_plan.py) : 0 erreur.
                            test_detection_pipeline.py conserve ses 2
                            erreurs préexistantes, mêmes causes
                            (backend_verdict, size) — lignes décalées
                            (+2 pour la première, +11 pour la seconde, à
                            cause des imports et de la construction
                            MemoryEstimate ajoutés), contenu identique —
                            confirmé par git stash/pop
git diff --check          → propre (0 erreur d'espace)
git status --short        → 4 fichiers modifiés, rien d'autre
```

## Décisions qu'il ne faut pas rouvrir

- Optionalité de `memory_estimate` (obligatoire, sans défaut) — décision
  opérateur explicite, §2 du design 5.5.3A.
- Sérialisation et `frozen=True` — restent TBD par choix assumé, pas un
  oubli.
- Toute formule mémoire (R-5.5-8/9/10, gdn_state) — non concernées par ce
  retypage, `memory/engine.py` intact.

## Risques / dette restante

1. `docs/PROJECT_STATE.md` reste désynchronisé (ne reflète ni 5.5.1, ni
   5.5.2B, ni 5.5.3A/B) — signalé de façon répétée depuis l'audit de
   démarrage 5.5.3A, toujours non corrigé (hors périmètre explicite de
   chaque étape jusqu'ici).
2. Sérialisation de `memory_estimate` (référencé vs dupliqué) reste
   ouverte, comme pour `hardware_snapshot` — à traiter globalement au
   niveau `StorageManager`, étape non encore atteinte.
3. `frozen=True` de `DeploymentPlan` reste TBD depuis l'ÉTAPE 5.1, non
   traité par aucun des 3 retypages successifs (`hardware_snapshot`,
   `backend_verdict`, `memory_estimate`).
4. `DECISIONS_5.5.2A.md`/`DESIGN_5.5.2A.md` (5.5.2B) et le design 5.5.3A
   lui-même ne sont toujours pas commités dans `docs/handoffs/` — écart de
   traçabilité documentaire qui s'accumule, non résolu par cette étape
   (hors mission stricte).
5. Les 23 erreurs mypy et les 4 signalements `ruff format` préexistants
   restent en l'état — non résolus, non aggravés.

## Prochaine étape

Non déterminée par ce document — à auditer explicitement le moment venu,
même méthode que pour 5.5.3A (vérification documentaire avant toute
supposition de numérotation).

## Verdict

🟢 **READY FOR COMMIT.** Périmètre exact respecté (4 fichiers, aucun de
plus). `memory/engine.py` et `memory/types.py` strictement inchangés.
Aucun import de `memory.engine` depuis `core`. 375/375 tests passent,
`ruff check` propre, `ruff format` propre sur les fichiers touchés, `mypy`
propre sur les 3 fichiers Python retypés/testés directement (les erreurs
restantes, toutes préexistantes, sont documentées et non aggravées).
Aucun commit, aucun push effectué — responsabilité de l'opérateur.
