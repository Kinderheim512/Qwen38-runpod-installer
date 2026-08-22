# DESIGN ÉTAPE 5.4.3A — Intégration Compatibility → DeploymentPlan

## 1. État Git vérifié

**Réserve méthodologique — à lire en premier.**

Cet environnement d'analyse (sandbox Claude, sans accès réseau sortant) a
reçu un **zip sans répertoire `.git`** (export type « Download ZIP », pas
un clone). Aucune commande `git status`/`git log`/`git rev-parse`/`git
branch -a` n'a donc pu être exécutée réellement ici — je ne fabrique pas
leur résultat.

**Vérification alternative effectuée** : comparaison par diff/checksum de
ce zip avec l'état obtenu lors de la session de validation 5.4.2B
(déplacement des 3 livrables + corrections E501, avant `ruff format`).
Résultat : `docs/handoffs/HANDOFF_5.4.2B.md` identique (checksum), et les
diffs sur `qwen38_installer/compatibility/engine.py` /
`tests/unit/compatibility/test_engine.py` sont strictement des
repliements de f-strings/appels sur une ligne — cohérents à 100 % avec un
passage de `ruff format` sur exactement ces deux fichiers, comme rapporté
sur la session Windows (commit `edfe001`, `pytest` 292 passed, `ruff
check` clean, `mypy` clean, `ruff format --check` ne signalant plus que
les 3 documents historiques).

**Conclusion** : le **contenu** de ce zip est cohérent avec le commit
`edfe001`, mais son **état Git** (HEAD, hash, `origin/main`) n'est pas
vérifiable depuis cet environnement. **Avant d'utiliser ce document pour
commencer 5.4.3B**, exécuter sur la machine avec accès au dépôt réel :

```
git status
git log --oneline --decorate -10
git rev-parse HEAD
git rev-parse origin/main
```

et confirmer `HEAD == origin/main == edfe001`, branche `main`, working
tree propre. Si ce n'est pas le cas : **STOP**, revalider ce document
contre l'état réel avant toute implémentation.

---

## 2. Sources consultées

Lues intégralement dans cette session :

1. `DECISIONS_5.4.2A.md` (fourni en upload direct) — 12 décisions
   d'architecture pour `engine.py`, notamment **Décision 10 (§14)**
   directement pertinente pour 5.4.3.
2. `DESIGN_5.4.2A.md` (fourni en upload direct) — contrat `check()`,
   responsabilités, §20 (R6 : type de `backend_verdict`, classé P2/hors
   périmètre 5.4.2), §28 Décision 4.
3. `PREP_5.4.md` (fourni en upload direct au tout début de la session).
4. `docs/PROJECT_STATE.md` (présent dans le zip) — lu intégralement.
   **Non mis à jour depuis 5.3A** (ne mentionne ni 5.4.1 ni 5.4.2B) — voir
   §15 Risques.
5. `docs/handoffs/HANDOFF_5.4.2B.md` — présent dans le zip, checksum
   confirmé identique à la version produite lors de la session de
   validation.
6. Code réel du zip, lu directement (pas déduit d'un HANDOFF) :
   `qwen38_installer/core/deployment_plan.py`,
   `qwen38_installer/compatibility/types.py`,
   `qwen38_installer/compatibility/engine.py`,
   `qwen38_installer/compatibility/__init__.py`,
   `qwen38_installer/registry/runtimes/registry.py`,
   `qwen38_installer/registry/models/registry.py`,
   `qwen38_installer/core/errors.py` (hiérarchie complète).

**Non lus dans cette session** (absents du zip fourni ou non rouverts) :
`docs/handoffs/HANDOFF_5.4.1.md`, `docs/handoffs/AUDIT_5.3A.md`,
`docs/handoffs/PREP_5.4.md` version repository (une version a été fournie
en upload direct et est traitée comme équivalente, non re-diffée
octet-à-octet contre celle du zip). Contrats ÉTAPE 4.2/4.3 eux-mêmes
(`etape4_2-*.md`/`etape4_3-*.md`) non présents dans ce zip — leur contenu
est repris **via les citations déjà faites** par `DECISIONS_5.4.2A.md`/
`DESIGN_5.4.2A.md`, pas relu depuis la source primaire.

---

## 3. État actuel de `DeploymentPlan`

Fichier : `qwen38_installer/core/deployment_plan.py`.

```python
class PlanDecision(BaseModel):
    backend: DecisionField[str]
    backend_version_or_commit: DecisionField[str]
    backend_verdict: Any = Field(
        description="PLACEHOLDER — sera CompatibilityVerdict (compatibility/) à partir de l'ÉTAPE 5.2+."
    )
    model_id: str
    model_revision: str | None = None
    quantization_id: DecisionField[str]
    ...
```

- Le champ concerné est **`PlanDecision.backend_verdict`**, actuellement
  `Any` — **pas** `DeploymentPlan.backend_verdict` directement (le
  document de passation utilisait ce raccourci ; `PlanDecision` est
  imbriqué dans `DeploymentPlan.decision`).
- `DeploymentPlan` importe déjà `HardwareProfile`
  (`qwen38_installer.hardware.profile`) — seule dépendance métier
  actuelle, retypée en 5.3.
- 3 champs `Any` PLACEHOLDER restants confirmés dans le code : `.decision.
  backend_verdict` (→ 5.4), `.memory_estimate` (→ 5.5), `.explanation` (→
  5.12).
- Aucune méthode opérationnelle (`from_candidate`, `save`, `load`,
  `compare`, `export`) n'est implémentée — confirmé, hors périmètre
  déclaré explicitement dans la docstring du module.
- Le module ne contient **aucune** logique d'orchestration (pas d'appel à
  un moteur) — uniquement des `BaseModel` Pydantic.

---

## 4. État actuel de Compatibility

- `compatibility/types.py` : 4 types (`CompatibilityVerdict`,
  `CompatibilityReason`, `CompatibilityEvidence`, `CompatibilityResult`),
  inchangés depuis 5.4.1, dépendance unique `core.types.EvidenceLevel`.
- `compatibility/engine.py` : `CompatibilityEngine` implémenté
  (5.4.2B), constructeur `__init__(self, runtime_registry: RuntimeRegistry)
  -> None`, méthode `check(runtime_name: str, runtime_version_or_commit:
  str, model: ModelDescriptor, required_features: list[str]) ->
  CompatibilityResult`. Dépendances réelles observées dans le code :
  `compatibility.types`, `core.errors.CompatibilityError`,
  `core.types.{Confidence, EvidenceLevel, ValueWithConfidence}`,
  `registry.models.schema.ModelDescriptor`,
  `registry.runtimes.registry.RuntimeRegistry`,
  `registry.runtimes.schema.{RuntimeDescriptor, SupportedFeatures}`.
- **Constat non anticipé par le message de passation** :
  `compatibility/__init__.py` **n'a pas été mis à jour en 5.4.2B**. Il
  n'exporte toujours que les 4 types de 5.4.1 :

  ```python
  __all__ = [
      "CompatibilityEvidence",
      "CompatibilityReason",
      "CompatibilityResult",
      "CompatibilityVerdict",
  ]
  ```

  `CompatibilityEngine` n'y est ni importé ni exposé — alors que la
  docstring du même fichier annonce explicitement : « `CompatibilityEngine`
  (le moteur) sera implémenté et exposé ici en ÉTAPE 5.4.2 ». Voir §15
  (Risques) et §16 (Contradictions).
- `RuntimeRegistry.get_runtime(name: str) -> RuntimeDescriptor` — seule
  méthode de lookup, lève `RegistryError(REGISTRY_NOT_FOUND)`, confirmé
  dans le code réel.
- `ModelRegistry` existe (`registry/models/registry.py`), non consommé
  par `CompatibilityEngine` (le paramètre `model: ModelDescriptor` est
  fourni directement par l'appelant, pas récupéré via lookup interne au
  moteur).
- Hiérarchie `core/errors.py` confirmée : `RegistryError` et
  `CompatibilityError` sont deux catégories **distinctes** d'
  `InstallerError` — aucune ne hérite de l'autre.

---

## 5. Contrat cible de 5.4.3

D'après **DECISIONS_5.4.2A.md §14 (Décision 10)**, déjà tranché lors de
5.4.2A et confirmé cohérent avec le commentaire présent dans le code
actuel de `deployment_plan.py` :

> `PlanDecision.backend_verdict` devrait être retypé, à l'ÉTAPE 5.4.3,
> **`CompatibilityVerdict`** — et non `CompatibilityResult` complet.

Justification reprise du document source, vérifiée cohérente avec la
structure actuelle du code : `DeploymentPlan` persiste une **décision
retenue** (le verdict final), pas la totalité de la trace d'évidence
(`reasons`, `evidence`, `checked_at`), qui relève d'`ExplanationTrace`
(`DeploymentPlan.explanation`, champ PLACEHOLDER distinct, 5.12, hors
périmètre). Stocker `CompatibilityResult` complet dans `backend_verdict`
dupliquerait cette responsabilité entre deux champs PLACEHOLDER
différents.

**Contrat cible minimal de 5.4.3** :
```python
class PlanDecision(BaseModel):
    ...
    backend_verdict: CompatibilityVerdict
```
avec import `from qwen38_installer.compatibility.types import
CompatibilityVerdict` dans `core/deployment_plan.py`.

---

## 6. Fichiers qui devront être modifiés

1. `qwen38_installer/core/deployment_plan.py` — retypage
   `PlanDecision.backend_verdict: Any` → `CompatibilityVerdict`, import
   ajouté, docstring/commentaire du module mis à jour (le PLACEHOLDER
   n'existe plus pour ce champ).
2. `tests/unit/test_deployment_plan.py` — tests existants construisant
   `PlanDecision(...)` avec une valeur `Any` arbitraire pour
   `backend_verdict` devront passer une vraie valeur
   `CompatibilityVerdict.*` (sinon échec de validation Pydantic).
3. `tests/golden/test_core_dependency_isolation.py` — la liste blanche
   `ALLOWED_BUSINESS_SCHEMA_MODULES` (mécanisme déjà utilisé pour
   `hardware.profile`, ÉTAPE 5.3) devra très probablement inclure
   `compatibility.types` pour que `core` puisse importer
   `CompatibilityVerdict` sans faire échouer le test golden. **À
   confirmer en lisant le corps réel de ce test avant 5.4.3B** — non
   relu intégralement dans cette session (voir §17 TBD).

**Optionnel, hors du contrat strict de la Décision 10 mais découlant du
constat §4** : `qwen38_installer/compatibility/__init__.py` — exposer
`CompatibilityEngine` dans `__all__` pour tenir la promesse déjà écrite
dans sa propre docstring. Ne touche à aucune logique, mais sort
techniquement du périmètre strict « retypage `backend_verdict` » — à
trancher explicitement (§16, Décision requise).

---

## 7. Fichiers qui NE devront PAS être modifiés

- `qwen38_installer/compatibility/types.py` — aucun besoin, les 4 types
  sont déjà corrects et suffisants pour `CompatibilityVerdict`.
- `qwen38_installer/compatibility/engine.py` — implémentation déjà
  validée (292 tests, ruff/mypy clean), aucune raison de la rouvrir.
- `qwen38_installer/registry/**` — aucun changement de schéma requis par
  ce retypage.
- `qwen38_installer/hardware/**` — sans rapport avec 5.4.3.
- Tout module métier non encore implémenté (`memory/`, `decision/`,
  `fallback/`, `download/`, `storage/`, `runtime_manager/`,
  `benchmark/`, `diagnostics/`, `cli/`) — 5.4.3 ne doit orchestrer ni
  construire ni appeler `CompatibilityEngine` depuis `DeploymentPlan`
  (voir §9, §11 — c'est un retypage de champ, pas une intégration
  fonctionnelle).
- `pyproject.toml` — aucune nouvelle dépendance requise.

---

## 8. API proposée

**Aucune nouvelle API n'est proposée.** Le contrat cible (§5) est un
retypage de champ Pydantic pur — aucune méthode, classe ou fonction
nouvelle n'est justifiée par la Décision 10. Toute API supplémentaire
(ex. une méthode `DeploymentPlan.from_compatibility_result(...)`) sortirait
du périmètre documenté et serait une invention non couverte par un
contrat — non proposée ici.

---

## 9. Flux de données

**Constat architectural, pas une proposition** : la règle d'indépendance
de `core` (`ARCHITECTURE_DECISION_5.1A.md`, OPTION C, déjà appliquée par
le code actuel de `deployment_plan.py`) interdit catégoriquement que
`core/` importe un **moteur** métier (`*/engine.py`). Ceci répond
directement à la question F du message de passation :

> `DeploymentPlan` doit **seulement recevoir** le résultat
> (`CompatibilityVerdict`, une valeur déjà calculée) — il ne peut **en
> aucun cas** orchestrer lui-même le lookup Registry + l'appel à
> `CompatibilityEngine`, car cela introduirait une dépendance
> `core → compatibility.engine` (un moteur), explicitement interdite par
> OPTION C (même principe déjà appliqué : `core` importe
> `hardware.profile`, jamais `hardware.detector`).

Flux attendu (à construire réellement en 5.6 Decision Engine, **hors
périmètre 5.4.3**) :
```
Decision Engine (5.6, futur)
  → RuntimeRegistry.get_runtime(...)      [existant]
  → CompatibilityEngine(...).check(...)   [existant, 5.4.2B]
  → CompatibilityResult
  → extrait .verdict (CompatibilityVerdict)
  → construit PlanDecision(backend_verdict=résultat.verdict, ...)
```
5.4.3 ne construit **aucun** appelant réel de ce flux — seul le type du
champ récepteur change.

---

## 10. Dépendances autorisées

- `core/deployment_plan.py` → `qwen38_installer.compatibility.types`
  (schéma pur, `CompatibilityVerdict`) — **autorisé**, même principe que
  `hardware.profile` (OPTION C).
- `core/deployment_plan.py` → `qwen38_installer.compatibility.engine` —
  **interdit**, c'est un moteur.
- Aucune dépendance nouvelle vers `registry.*`, `hardware.*` (au-delà de
  l'existant), `memory.*`, `decision.*` n'est nécessaire ni autorisée
  pour ce retypage.

---

## 11. Invariants architecturaux

- `core` ne dépend jamais d'un moteur métier (`*/engine.py`,
  `*/detector.py`, `*/probes.py`, `*/manager.py`) — invariant OPTION C,
  déjà vérifié par `tests/golden/test_core_dependency_isolation.py` pour
  `hardware.detector`/`hardware.probes` ; devra couvrir symétriquement
  `compatibility.engine` après 5.4.3 (à vérifier/étendre, §17).
- `PlanDecision.backend_verdict` porte une **valeur décidée finale**
  (`CompatibilityVerdict`, 4 valeurs), jamais la trace complète
  (`CompatibilityResult`) — invariant explicite de la Décision 10, ne
  doit pas être réouvert sans nouvelle décision documentée.
- Aucune méthode opérationnelle de `DeploymentPlan` (`from_candidate`,
  `save`, etc.) n'est ajoutée par 5.4.3 — reste hors périmètre jusqu'à
  l'existence de `StorageManager`/Decision Engine.

---

## 12. Tests à écrire

- Test unitaire de construction : `PlanDecision(backend_verdict=
  CompatibilityVerdict.SUPPORTED, ...)` valide sans erreur Pydantic pour
  chacune des 4 valeurs de l'enum.
- Test négatif : `PlanDecision(backend_verdict="SUPPORTED", ...)` (chaîne
  brute au lieu de l'enum) — à clarifier si Pydantic v2 coerce
  automatiquement une chaîne valide vers l'enum `str`-based (probable vu
  `class CompatibilityVerdict(str, Enum)`) ou si ceci doit être testé
  explicitement comme acceptable/rejeté. **Comportement Pydantic à
  vérifier empiriquement en 5.4.3B, pas supposé ici.**
- Test négatif : valeur hors des 4 littéraux (ex.
  `"NOT_A_REAL_VERDICT"`) → doit lever une erreur de validation Pydantic.
- Mise à jour des tests existants de `tests/unit/test_deployment_plan.py`
  qui construisent déjà un `PlanDecision` complet — remplacer toute
  valeur `Any` factice de `backend_verdict` par un `CompatibilityVerdict.*`
  réel (nombre exact de tests à identifier en 5.4.3B, non compté ici).

---

## 13. Tests golden à écrire/modifier

- `tests/golden/test_core_dependency_isolation.py` : ajouter
  `compatibility.types` à la liste blanche des schémas autorisés pour
  `core` (mécanisme déjà existant, symétrique à l'ajout de
  `hardware.profile` en 5.3) — **le corps exact de ce test n'a pas été
  relu dans cette session**, à confirmer en 5.4.3B avant modification.
- Vérifier qu'aucun test golden existant n'énumère explicitement les
  « 3 champs PLACEHOLDER restants » de `DeploymentPlan` d'une façon qui
  casserait après le retypage (recherche ciblée à faire en 5.4.3B).

---

## 14. Risques

- **R-3A-1 (P2)** — `compatibility/__init__.py` n'exporte pas
  `CompatibilityEngine`, malgré sa propre docstring qui l'annonce depuis
  5.4.1. Pas bloquant pour le retypage de `backend_verdict`
  (`compatibility.types` est importable indépendamment de
  `compatibility.__init__.__all__`), mais laisse une promesse
  documentaire non tenue. Voir §16, Décision requise.
- **R-3A-2 (P2)** — Comportement exact de la coercition Pydantic v2 pour
  un enum `str`-based (`CompatibilityVerdict(str, Enum)`) recevant une
  chaîne brute au lieu du membre enum : non vérifié empiriquement dans
  cette session (pas d'environnement Python avec `pydantic` installé
  disponible ici). Impact direct sur les tests de garde à écrire (§12).
- **R-3A-3 (P3)** — `docs/PROJECT_STATE.md` n'a pas été mis à jour depuis
  5.3A (ne mentionne ni 5.4.1 ni 5.4.2B) — désynchronisation
  documentaire déjà signalée par `DESIGN_5.4.2A.md` R11, toujours vraie
  ici. Sans impact sur le code, mais source de confusion pour un futur
  Claude qui s'y fierait sans vérifier le code réel.
- **R-3A-4 (P3)** — Le corps exact de
  `tests/golden/test_core_dependency_isolation.py` (mécanisme de liste
  blanche) n'a pas été relu dans cette session — l'estimation §6/§13 est
  faite par analogie avec le précédent hardware.profile (5.3), pas par
  lecture directe du fichier. À confirmer avant toute modification.
- **R-3A-5 (P1, méthodologique)** — Tout ce document repose sur un zip
  sans `.git` (§1) — la revalidation de l'état Git réel reste un
  préalable non optionnel avant 5.4.3B.

---

## 15. Contradictions trouvées

- **Contradiction C1 (P3)** : `compatibility/__init__.py` docstring
  affirme « `CompatibilityEngine` sera implémenté et exposé ici en ÉTAPE
  5.4.2 » — mais 5.4.2B (le commit `edfe001` réellement audité) n'a pas
  mis à jour ce fichier. Ni `DECISIONS_5.4.2A.md` §24 ni
  `HANDOFF_5.4.2B.md` ne mentionnent explicitement cet export comme fait
  ou explicitement différé. **Non résolue ici** — ce n'est ni un bug de
  `engine.py` (qui fonctionne, 292 tests passent) ni un blocage pour
  5.4.3, juste un écart entre une promesse documentaire et le code livré.
  Voir §16 pour la décision requise.
- **Contradiction C2 (P3, déjà connue, non nouvelle)** : `PROJECT_STATE.md`
  reste désynchronisé (§14 R-3A-3), déjà signalée par
  `DESIGN_5.4.2A.md` R11 lors de 5.4.2A — toujours non corrigée à ce
  stade, confirmée par cette session.
- Aucune contradiction bloquante (P0/P1 fonctionnel) trouvée entre
  `DECISIONS_5.4.2A.md` §14 (Décision 10) et l'état réel du code
  (`deployment_plan.py` contient déjà le commentaire exact annonçant ce
  retypage — cohérence confirmée).

---

## 16. Décisions nécessaires

### DÉCISION A — `compatibility/__init__.py` doit-il être mis à jour dans
le cadre de 5.4.3, ou séparément ?
- **Contexte** : Contradiction C1 (§15). Pas de blocage technique
  (`compatibility.types` reste importable sans passer par `__all__`).
- **Options** : (a) inclure la mise à jour de `__init__.py` dans 5.4.3B,
  comme correction mineure de scope adjacent ; (b) la traiter comme une
  micro-étape séparée (5.4.2C ?) pour ne pas mélanger « retypage
  `backend_verdict` » et « exposition API `compatibility/` » dans le même
  commit ; (c) ne pas la corriger du tout tant qu'un consommateur externe
  ne l'exige pas.
- **Recommandation** : (a) — coût quasi nul (2 lignes), cohérent avec le
  principe « ne pas laisser une promesse documentaire non tenue » —
  **mais pas actée comme décision finale ici**, à valider explicitement.

### DÉCISION B — Coercition Pydantic pour `backend_verdict` (R-3A-2)
- **Question** : `PlanDecision(backend_verdict="SUPPORTED")` (chaîne
  brute) doit-il être accepté (coercition automatique Pydantic v2 vers
  l'enum `str`-based) ou explicitement testé comme comportement attendu
  documenté ?
- **Recommandation** : vérifier empiriquement en 5.4.3B (environnement
  avec `pydantic` installé), documenter le comportement observé plutôt
  que de le supposer.

### DÉCISION C — Extension du test golden `test_core_dependency_isolation.py`
- **Question** : le mécanisme de liste blanche existant
  (`ALLOWED_BUSINESS_SCHEMA_MODULES`, précédent `hardware.profile`)
  doit-il être étendu tel quel pour `compatibility.types`, ou existe-t-il
  une raison de traiter ce cas différemment ?
- **Recommandation** : lire le corps réel du fichier en tout début de
  5.4.3B avant de trancher — non fait dans cette session (R-3A-4).

---

## 17. TBD

- Comportement Pydantic exact pour la coercition string → enum sur
  `backend_verdict` (Décision B).
- Contenu exact du mécanisme de liste blanche dans
  `test_core_dependency_isolation.py` (Décision C) — fichier non relu
  intégralement dans cette session.
- Nombre exact de tests existants dans `tests/unit/test_deployment_plan.py`
  nécessitant une mise à jour de leur valeur `backend_verdict` factice —
  non compté ici (§12).
- Sort de `compatibility/__init__.py` (Décision A).

---

## 18. Critères d'acceptation

Pour que 5.4.3B soit considérée terminée, sur la seule base du contrat
retenu ici (retypage, pas d'intégration fonctionnelle) :

1. `PlanDecision.backend_verdict` est typé `CompatibilityVerdict` (plus
   `Any`), import explicite depuis `compatibility.types`.
2. `python -m pytest -q` : tous les tests passent, y compris les tests
   `deployment_plan` mis à jour avec de vraies valeurs
   `CompatibilityVerdict.*`.
3. `ruff check .` : clean sur le périmètre modifié.
4. `mypy` : clean, en particulier aucune régression sur
   `core/deployment_plan.py` (le typage strict `CompatibilityVerdict` au
   lieu d'`Any` doit réduire, pas augmenter, les erreurs potentielles).
5. `tests/golden/test_core_dependency_isolation.py` toujours vert après
   l'ajout éventuel de `compatibility.types` à la liste blanche —
   confirme qu'aucune dépendance interdite (`compatibility.engine`,
   `hardware.*`, etc.) n'a été introduite par erreur dans `core/`.
6. Aucun fichier de la liste §7 n'est touché.
7. Décisions A, B, C (§16) explicitement tranchées (pas laissées TBD dans
   le code final) avant le commit 5.4.3B.

---

## 19. Plan d'implémentation 5.4.3B (proposé, non exécuté ici)

1. Revalider l'état Git réel (§1) — bloquant.
2. Lire intégralement `tests/golden/test_core_dependency_isolation.py`
   pour trancher la Décision C.
3. Trancher les Décisions A, B, C explicitement (documentées dans
   `HANDOFF_5.4.3B.md`, pas décidées silencieusement pendant le codage).
4. Modifier `core/deployment_plan.py` : import +
   retypage `backend_verdict: CompatibilityVerdict`, mise à jour de la
   docstring du module (retirer ce champ de la liste des PLACEHOLDER).
5. Mettre à jour `tests/unit/test_deployment_plan.py` en conséquence.
6. Étendre `tests/golden/test_core_dependency_isolation.py` si la
   Décision C le confirme.
7. Si Décision A = (a) : mettre à jour `compatibility/__init__.py`
   (import + `__all__`).
8. Écrire les tests de §12.
9. Exécuter réellement `pytest`/`ruff check`/`ruff format --check`/`mypy`
   — ne rien fabriquer.
10. Produire `HANDOFF_5.4.3B.md` sur le modèle de `HANDOFF_5.4.2B.md`.
11. Ne pas committer/pousser sans validation explicite de l'opérateur.

---

## 20. Éléments explicitement hors périmètre

- Memory Engine, Decision Engine, Fallback Engine (5.5, 5.6, 5.7+) —
  aucune orchestration réelle de `CompatibilityEngine` depuis un
  appelant n'est créée par 5.4.3.
- Download/Storage/Runtime Manager, Benchmark/Diagnostics, CLI/install.sh
  — non touchés, sans rapport avec ce retypage.
- Détection matérielle supplémentaire — `hardware/` n'est pas concerné.
- `DeploymentPlan.memory_estimate` et `.explanation` — restent `Any`,
  retypage différé à 5.5/5.12 respectivement (hors périmètre).
- Toute méthode opérationnelle de `DeploymentPlan` (`from_candidate`,
  `save`, `load`, `compare`, `export`) — reste non implémentée.
- Décision de rendre `DeploymentPlan` `frozen` ou non (TBD déjà noté
  dans `PROJECT_STATE.md`, non réouvert ici).
