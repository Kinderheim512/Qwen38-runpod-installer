# HANDOFF_5.4 — Clôture de l'ÉTAPE 5.4 (Compatibility Engine)

## 1. Objectif de ce document

Synthèse de clôture de l'ÉTAPE 5.4, sur le modèle de `HANDOFF_5.3.md` +
`AUDIT_5.3A.md`. Ne réouvre aucune décision déjà tranchée par
`DECISIONS_5.4.2A.md`, `DESIGN_5.4.2A.md` ou `DESIGN_5.4.3A.md` — cite ces
documents plutôt que de les reformuler. Conforme à `PREP_5.4.md` §16
(sous-étape 5.4.4 : « documenter explicitement PREP-5.4-01 à 05 comme
résolues, différées, ou toujours TBD »).

## 2. État Git

**Non vérifiable directement dans l'environnement qui a produit ce
document** (zip sans répertoire `.git`, comme pour toutes les sous-étapes
précédentes de 5.4 — voir `DESIGN_5.4.2A.md` §1, `DESIGN_5.4.3A.md` §1).
Le contenu du zip a été vérifié cohérent avec l'état annoncé par
l'opérateur (`a3d4101`, post-5.4.3B) par lecture directe du code réel
(`core/deployment_plan.py`, `tests/unit/test_deployment_plan.py`,
`tests/golden/test_core_dependency_isolation.py`) — tous conformes à ce
que `HANDOFF_5.4.3B.md` annonce.

**À confirmer sur la machine avec accès au dépôt réel avant tout commit
de ce HANDOFF** :
```
git status
git log --oneline --decorate -10
git rev-parse HEAD
git rev-parse origin/main
```
et vérifier `HEAD == origin/main == a3d4101`.

## 3. Résumé — 5.4.1 → 5.4.3B

| Sous-étape | Contenu | Commit | Fichiers livrés |
|---|---|---|---|
| 5.4.1 | Schémas purs `CompatibilityVerdict`, `CompatibilityReason`, `CompatibilityEvidence`, `CompatibilityResult` | `71d80eb` | `compatibility/types.py`, `compatibility/__init__.py`, `tests/unit/compatibility/test_types.py`, `tests/golden/test_compatibility_non_responsibility.py` |
| 5.4.2A | Design/audit du contrat `check()` avant codage (aucun code) | — | `DESIGN_5.4.2A.md` |
| 5.4.2A (compl.) | 12 décisions d'architecture tranchant les ambiguïtés de 5.4.2A | — | `DECISIONS_5.4.2A.md` |
| 5.4.2B | `CompatibilityEngine.check()` implémenté selon les 12 décisions | `edfe001` | `compatibility/engine.py`, `tests/unit/compatibility/test_engine.py` |
| 5.4.3A | Design du retypage `PlanDecision.backend_verdict` avant codage (aucun code) | — | `DESIGN_5.4.3A.md` |
| 5.4.3B | Retypage effectif `Any` → `CompatibilityVerdict`, extension du golden test de dépendance | `a3d4101` | `core/deployment_plan.py`, `tests/unit/test_deployment_plan.py`, `tests/golden/test_core_dependency_isolation.py` |
| 5.4.4 | Clôture documentaire (ce document + `PROJECT_STATE.md`) | *(à committer)* | `docs/handoffs/HANDOFF_5.4.md`, `docs/PROJECT_STATE.md` |

`CompatibilityEngine.check(runtime_name, runtime_version_or_commit, model,
required_features) -> CompatibilityResult` respecte le contrat ÉTAPE 4.2
§9 (3 passes : version/commit minimum, plages cassées, features requises ;
4 verdicts : `SUPPORTED`, `SUPPORTED_UNVERIFIED`, `UNSUPPORTED`, `UNKNOWN`).
Aucune dépendance vers `hardware.*`, `decision.*`, `memory.*` —
strictement conforme au périmètre étroit identifié dès 5.4.2A.

## 4. PREP-5.4-01 → 05 — statut final

### PREP-5.4-01 — Périmètre plus étroit que supposé par la mission 5.4.0

**RÉSOLU.** Confirmé par lecture directe du code réel de
`compatibility/engine.py` : la signature de `check()` ne prend ni
`HardwareProfile` ni `QuantizationDescriptor`. Aucune de ces deux données
n'est importée par `compatibility/engine.py` (dépendances réelles
observées : `compatibility.types`, `core.errors.CompatibilityError`,
`core.types.{Confidence, EvidenceLevel, ValueWithConfidence}`,
`registry.models.schema.ModelDescriptor`,
`registry.runtimes.registry.RuntimeRegistry`,
`registry.runtimes.schema.{RuntimeDescriptor, SupportedFeatures}` —
`DESIGN_5.4.3A.md` §4). Le désaccord documentaire avec
`AUDIT_5.3A.md` §20 (qui suggérait `HardwareProfile` comme entrée
attendue) reste noté pour mémoire mais n'a jamais été suivi dans le code.

### PREP-5.4-02 — Type cible de `backend_verdict`

**RÉSOLU et APPLIQUÉ.** `DECISIONS_5.4.2A.md` §14 (Décision 10) tranche en
faveur de `CompatibilityVerdict` (l'enum seul), pas `CompatibilityResult`
complet — la trace complète (`reasons`/`evidence`/`checked_at`) relève
d'`ExplanationTrace` (5.12), champ PLACEHOLDER distinct. Appliqué
effectivement en 5.4.3B : `PlanDecision.backend_verdict:
CompatibilityVerdict`, confirmé par lecture directe de
`core/deployment_plan.py` et `tests/unit/test_deployment_plan.py`
(`backend_verdict=CompatibilityVerdict.SUPPORTED`, vraie valeur d'enum).

### PREP-5.4-03 — Mapping `ModelDescriptor.capabilities` → `required_features`

**RÉSOLU — hors périmètre de `CompatibilityEngine` par décision
explicite.** `DECISIONS_5.4.2A.md` §10 (Décision 6) : aucun mapping
automatique n'est effectué par le moteur. `required_features: list[str]`
reste un paramètre d'entrée fourni tel quel par l'appelant ;
`model.capabilities` est accepté par la signature mais non déréférencé
pour le construire. Le mapping réel, s'il doit exister, est la
responsabilité du futur Decision Engine (5.6) — **non résolu pour ce
composant-là**, mais ce n'est pas un TBD de 5.4.

### PREP-5.4-04 — `cuda_requirements`/`backend_compatible` non exploités

**RÉSOLU — confirmé non-bloquant, non implémenté intentionnellement.**
`cuda_requirements: dict[str, str]` (`RuntimeDescriptor`) n'est déréférencé
par aucun pseudo-code explicite du contrat ÉTAPE 4.2 §9 ; non implémenté
par `compatibility/engine.py`, non inventé (`DECISIONS_5.4.2A.md` §23).

### PREP-5.4-05 — Usage réel de `CompatibilityError`

**RÉSOLU et APPLIQUÉ.** `DECISIONS_5.4.2A.md` §12 (Décision 8) réserve
`CompatibilityError` aux violations de contrat d'appel exclusivement :
`required_features` contenant un nom absent de `SupportedFeatures`
(`code="COMPATIBILITY_UNKNOWN_FEATURE"`), ou `runtime_version_or_commit`
vide/`None` alors que requis (`code="COMPATIBILITY_INVALID_INPUT"`).
Jamais utilisée pour une incompatibilité normale (`UNSUPPORTED`) ni une
indétermination (`UNKNOWN`), qui restent des `CompatibilityResult`
normaux — confirmé par le code réel de `compatibility/engine.py`
(dépendance `core.errors.CompatibilityError` observée, cohérente avec
cette politique). Un registre absent lève `RegistryError`, jamais
`CompatibilityError` — distinction confirmée.

## 5. Décisions A/B/C de `DESIGN_5.4.3A.md` — statut final

### Décision A — Mise à jour de `compatibility/__init__.py`

**REPORTÉE, toujours non résolue.** Confirmé par lecture directe du code
réel du zip : `compatibility/__init__.py` n'exporte toujours que les 4
types de 5.4.1 (`CompatibilityEvidence`, `CompatibilityReason`,
`CompatibilityResult`, `CompatibilityVerdict`) ; `CompatibilityEngine`
n'y est ni importé ni ajouté à `__all__`, malgré la docstring du même
fichier qui annonce littéralement « `CompatibilityEngine` (le moteur) sera
implémenté et exposé ici en ÉTAPE 5.4.2 ». `HANDOFF_5.4.3B.md` §7 confirme
explicitement cette décision comme « reportée/hors périmètre » pour
5.4.3B. **Non traitée non plus par 5.4.4** (périmètre strictement limité
à `HANDOFF_5.4.md`/`PROJECT_STATE.md`, aucun fichier Python touché). Reste
un écart documentaire mineur (P2, sans impact fonctionnel — `compatibility.
types` reste importable indépendamment de `__all__`), à traiter dans une
micro-étape dédiée si un consommateur externe l'exige un jour.

### Décision B — Coercition Pydantic string → enum sur `backend_verdict`

**Non vérifiée par un test dédié — ne pas prétendre le contraire.**
`tests/unit/test_deployment_plan.py` construit désormais
`PlanDecision(...)` avec `backend_verdict=CompatibilityVerdict.SUPPORTED`
(le membre d'enum réel), ce qui rend le test de construction existant
correct et indépendant de cette question — mais **aucun test explicite**
ne vérifie qu'une chaîne brute (`backend_verdict="SUPPORTED"`) est
effectivement acceptée (coercition Pydantic v2 vers l'enum `str`-based) ou
rejetée. `HANDOFF_5.4.3B.md` §5 le confirme explicitement : « non vérifié
empiriquement, `pydantic` non installé dans cet environnement ». La
validation réelle sur Windows (292 passed) a fait tourner les tests
*existants*, pas un test de coercition qui n'a jamais été écrit — les 292
tests passants ne constituent donc **pas** une preuve empirique de ce
comportement précis. Reste un point de couverture ouvert, pas un bug
connu.

### Décision C — Extension de `test_core_dependency_isolation.py`

**Confirmée comme appliquée.** Lecture directe du fichier réel :
`ALLOWED_BUSINESS_SCHEMA_MODULES = {"hardware.profile",
"compatibility.types"}`, `FORBIDDEN_ENGINE_MODULES_BY_PACKAGE = {"hardware":
{"hardware.detector", "hardware.probes"}, "compatibility":
{"compatibility.engine"}}`, et `"compatibility"` a bien été retiré de
`FORBIDDEN_TOP_LEVEL_PACKAGES` (même traitement que `"hardware"` depuis
5.3). Les 3 fonctions de test du fichier (`test_core_never_imports_
forbidden_top_level_packages`, `test_core_never_imports_business_engine_
modules`, `test_core_only_imports_from_itself_or_allowed_business_
schemas`) couvrent ce mécanisme dans les deux sens, cohérent avec le
principe déjà appliqué pour `hardware.profile`/`hardware.detector`.

## 6. Validations — à distinguer explicitement

### 6.1 Réellement exécutées sur machine Windows (par l'opérateur, hors de cette session)

- `pytest -q` → **292 passed**.
- `ruff check .` → **All checks passed**.
- `mypy` → **Success: no issues found**.
- `ruff format --check .` → **ne signale que 3 documents historiques non
  formatés** : `docs/handoffs/AUDIT_5.3A.md`, `docs/handoffs/HANDOFF_5.4.1.md`,
  `docs/handoffs/PREP_5.4.md`. Aucun fichier de code source concerné. Le
  périmètre fonctionnel de 5.4.2B a été formaté explicitement
  (`ruff format qwen38_installer/compatibility/engine.py
  tests/unit/compatibility/test_engine.py`) avant cette validation finale.
  **`ruff format --check .` n'est donc pas intégralement "clean" sur
  l'ensemble du dépôt** — seulement sur le code source, pas sur ces 3
  documents Markdown préexistants, qui restent un écart de formatage
  documentaire non corrigé par 5.4 (hors périmètre : ce sont des handoffs
  historiques, `HANDOFF_5.4.3B.md` §5/§7 le confirme déjà implicitement en
  ne les mentionnant pas comme touchés).

### 6.2 Vérifications statiques (effectuées dans les sessions d'audit sandbox, sans outils)

- Syntaxe Python des fichiers modifiés (`ast.parse`/`py_compile`) — sans
  erreur, à chaque sous-étape (5.4.1, 5.4.2B, 5.4.3B).
- Relecture manuelle champ par champ des contrats ÉTAPE 4.2 §9/§12 contre
  le code produit.
- Reproduction manuelle de la logique AST des tests golden concernés,
  appliquée mentalement à `deployment_plan.py` modifié — aucune violation
  détectée (`HANDOFF_5.4.3B.md` §5).
- Ces vérifications statiques **ne remplacent pas** une exécution réelle
  d'outils — elles ont précédé, pas confirmé indépendamment, les
  résultats Windows du §6.1.

### 6.3 Décisions volontairement reportées (pas des validations manquées)

- Décision A (`compatibility/__init__.py`) — voir §5.
- Test de coercition Pydantic dédié (Décision B) — voir §5.
- Tests de garde explicites pour `backend_verdict` invalide (valeurs hors
  des 4 littéraux) — mentionnés comme non écrits par
  `DESIGN_5.4.3A.md` §12 et `HANDOFF_5.4.3B.md` §7, toujours non écrits à
  la clôture de 5.4.

## 7. Réserves restantes à l'entrée de 5.5

- Décision A non tranchée (`compatibility/__init__.py`) — P2, sans impact
  fonctionnel.
- Couverture de test manquante sur la coercition Pydantic de
  `backend_verdict` (Décision B) — P3.
- Registries (`registry/*/data/`) toujours sans données de production
  (`llama.cpp`/`vllm`/`sglang`, `Qwen3.8-27B`) — confirmé vide
  (`.gitkeep` uniquement dans les 3 dossiers `data/`) — sans rapport
  direct avec 5.4, mais bloquant de facto pour tout test d'intégration
  réaliste de `CompatibilityEngine` avec des données réelles, à garder en
  tête pour 5.5+.
- `docs/PROJECT_STATE.md` était resté désynchronisé depuis 5.3A jusqu'à ce
  document (confirmé de façon répétée par `DESIGN_5.4.2A.md` R11,
  `DESIGN_5.4.3A.md` R-3A-3, et l'audit de préparation de 5.4.4) — corrigé
  par cette clôture ; à surveiller pour ne pas reproduire la même dérive
  après 5.5.

## 8. Verdict

🟢 **ÉTAPE 5.4 CLÔTURÉE**

Les 5 points PREP-5.4-01 à 05 sont tous explicitement tranchés (résolus ou
documentés comme délibérément hors périmètre), aucun P0/P1 ouvert. Les
réserves restantes (§7) sont toutes P2/P3, déjà connues, non bloquantes
pour démarrer 5.5 — Memory Engine.
