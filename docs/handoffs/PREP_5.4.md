# PRÉPARATION ÉTAPE 5.4 — COMPATIBILITY ENGINE

## 1. État Git

**Réserve méthodologique importante, à lire avant le reste du rapport :**
cet audit a été réalisé dans un environnement sans accès réseau vers
GitHub. Il ne m'est donc pas possible d'exécuter `git fetch`/`git log`
contre `https://github.com/Kinderheim512/Qwen38-runpod-installer` pour
confirmer en direct que `HEAD = 408d140` et `origin/main = 408d140`, comme
demandé en §3 de la mission.

Ce qui a été fait à la place, pour rester honnête sur la méthode plutôt que
de simuler une vérification live impossible ici : mon environnement local
contient un commit `d8ae038` dont le **contenu** (arbre complet des
fichiers, pas le hash) a été vérifié bit-identique par `diff` aux fichiers
`docs/PROJECT_STATE.md` et `docs/handoffs/AUDIT_5.3A.md` que vous avez
effectivement poussés sous le hash `408d140` (confirmé par vous via
`git ls-remote origin refs/heads/main` dans l'échange précédent, résultat
`408d14057f3fdc3c1a0117f99bf5687842abb5b7`). Le commit `3c1b6e4` (Hardware
Detection) est, lui, strictement identique de part et d'autre — même hash
`3c1b6e4e35fcf8e592f856d16615fe12b399a4eb` — puisqu'il provient directement
du bundle Git fourni, vérifié par `git bundle verify`.

**Conclusion pour cette section** : le contenu analysé ci-dessous est
équivalent, fichier pour fichier, à l'état réel de `origin/main`
(`408d140`), mais ceci n'est **pas** une confirmation Git live du hash de
commit exact — seulement une équivalence de contenu vérifiée par diff.
Si une confirmation live est nécessaire, elle doit être faite sur votre
machine (`git status`, `git log --oneline --decorate -5`,
`git ls-remote origin refs/heads/main`) avant de commencer 5.4.1.

`git remote -v` (mon environnement) : `origin` pointe vers le fichier
bundle local, pas vers GitHub — cohérent avec l'absence d'accès réseau
signalée ci-dessus.

## 2. Documents analysés

Les 7 documents demandés ont été lus intégralement ou par sections ciblées
selon leur pertinence pour le Compatibility Engine :

1. `etape4_2-conception-technique-corrigee.md` — table des matières
   complète parcourue (39 sections) ; sections §4 (Core Types), §5
   (HardwareProfile), §6 (ModelDescriptor), §7 (QuantizationDescriptor),
   §8 (RuntimeDescriptor), §9 (Compatibility Engine), §10 (Memory Engine,
   survol), §11 (Decision Engine), §22 (Diagnostics), §31 (Error Model)
   lues intégralement.
2. `etape4_3-correction-coherence.md` — recherche ciblée de toute
   correction touchant Compatibility Engine (aucune trouvée — voir §5
   ci-dessous) + lecture des passages sur `COMPATIBILITY_CHECK` (state
   machine) et `ExplanationTrace`.
3. `docs/PROJECT_STATE.md` — lu intégralement (version post-clôture 5.3).
4. `docs/handoffs/HANDOFF_5.2.md` — section « Instructions précises pour
   5.3 » déjà connue de l'audit précédent, relue.
5. `docs/handoffs/HANDOFF_5.3.md` — section §23 « Instructions précises
   pour 5.4 » relue (déjà citée dans `AUDIT_5.3A.md` §20).
6. `docs/handoffs/AUDIT_5.3A.md` — mon propre rapport d'audit précédent,
   relu pour cohérence (réserves P2/P3 reprises ci-dessous, inchangées).
7. `docs/handoffs/ARCHITECTURE_DECISION_5.1A.md` — règle schémas
   purs/moteurs déjà appliquée à `hardware/` en 5.3, à étendre à
   `compatibility/`.

## 3. Architecture actuelle

Inspection directe du code (pas seulement des contrats) :

- **`core/`** : `types.py` (`Confidence` 5 valeurs, `EvidenceLevel`
  6 valeurs, `ValueWithConfidence[T]`, `SchemaVersioned`) ; `errors.py`
  (14 catégories d'erreur, dont **`CompatibilityError` déjà présente** —
  voir §9 ci-dessous) ; `events.py` (`EventBus`/`Event`) ;
  `state_machine.py` (`DeploymentState` 19 états, incluant
  `COMPATIBILITY_CHECK`) ; `deployment_plan.py`
  (`hardware_snapshot: HardwareProfile` retypé en 5.3,
  `backend_verdict: Any` toujours placeholder).
- **`registry/`** : `loader.py` (chargement YAML générique) ;
  `models/schema.py::ModelDescriptor` (avec `ModelCapabilities`,
  `ContextSpec`, `LayerLayout`, `FileGroup`) et
  `models/registry.py::ModelRegistry` ;
  `runtimes/schema.py::RuntimeDescriptor` (avec `SupportedFeatures`,
  `BrokenRange`, `InstallationMethod`) et
  `runtimes/registry.py::RuntimeRegistry` (méthode `get_runtime(name)`,
  lève `RegistryError(REGISTRY_NOT_FOUND)`) ;
  `quantizations/schema.py::QuantizationDescriptor` (avec
  `gpu_architecture_required: GpuArchitectureFamily | None`, retypé en
  5.3) et `quantizations/registry.py::QuantizationRegistry`. Aucune
  donnée de production instanciée dans les trois registries (confirmé,
  cohérent avec HANDOFF_5.2).
- **`hardware/`** : `profile.py` (schéma pur, 7 classes),
  `probes.py`/`detector.py` (moteur, jamais importable depuis
  `compatibility/` à venir — voir §9 ARCHITECTURE_DECISION_5.1A).

## 4. Entrées du Compatibility Engine

**Constat majeur, développé en détail en §5** : le contrat ÉTAPE 4.2 §9
définit `CompatibilityEngine.check()` avec une signature **beaucoup plus
étroite** que ce que suggère un intitulé général « compatibilité
matériel/modèle/quantization/runtime ». Le tableau ci-dessous distingue
donc les entrées **réellement consommées par Compatibility Engine selon le
contrat** de celles qui **existent dans le système mais sont consommées
ailleurs** (Decision Engine, Memory Engine).

| INPUT | SOURCE | CHAMPS UTILISABLES | UNKNOWN POSSIBLE | UTILISATION COMPATIBILITY (selon §9) |
|---|---|---|---|---|
| `RuntimeDescriptor` | `RuntimeRegistry.get_runtime(name)` | `min_known_good_commit`, `min_version`, `known_broken_ranges`, `supported_features.*` (chacun `ValueWithConfidence[bool]` sauf `kv_cache_quant`) | Oui — `ValueWithConfidence(confidence=UNKNOWN)` sur chaque feature | **Entrée directe et unique du Registry pour `check()`** — versions min, plages cassées, features demandées |
| `ModelDescriptor` | passé en paramètre à `check()` (pas via un Registry direct dans la signature) | `capabilities.*` (indirectement, pour vérifier que les `required_features` demandées ont un sens) | Non typé `Optional` dans le contrat pour les capacités elles-mêmes | Paramètre du contrat, usage exact dans le pseudo-code limité à sa présence (pas de champ précis déréférencé dans §9) |
| `required_features: list[str]` | construit par l'appelant (Decision Engine, `c.required_features` sur un candidat) | chaînes libres, comparées à `descriptor.supported_features` via `getattr` | — | Boucle PASSE 3 du pseudo-code |
| `HardwareProfile` | **ABSENT de la signature `check()`** | — | — | **Non consommé par Compatibility Engine selon le contrat** — voir §5 |
| `QuantizationDescriptor` | **ABSENT de la signature `check()`** | — | — | **Non consommé par Compatibility Engine selon le contrat** — voir §5 |

## 5. Règles de compatibilité

Recherche exhaustive dans 4.2/4.3 des règles GPU architecture / GPU count /
VRAM / CPU / RAM / OS / runtime / quantization / model requirements / CUDA
/ backend / compute capability / hardware constraints, avec leur section
source exacte :

| Règle | Section source | Donnée utilisée | Condition | Résultat | Moteur responsable (d'après le contrat) |
|---|---|---|---|---|---|
| Version minimale runtime (`min_version`/`min_known_good_commit`) | ÉTAPE 4.2 §9, PASSE 1 | `RuntimeDescriptor.min_version`/`min_known_good_commit` vs version/commit demandé | version installée < min | `UNSUPPORTED` | **Compatibility Engine** |
| Plage de commits cassée | ÉTAPE 4.2 §9, PASSE 2 | `RuntimeDescriptor.known_broken_ranges` | commit dans une plage connue défectueuse | `UNSUPPORTED` | **Compatibility Engine** |
| Feature demandée non supportée/inconnue | ÉTAPE 4.2 §9, PASSE 3 | `RuntimeDescriptor.supported_features.<feature>` | `confidence == UNKNOWN` → `UNKNOWN` ; `value is False` → `UNSUPPORTED` ; `confidence == ESTIMATED` → `SUPPORTED_UNVERIFIED` | selon cas | **Compatibility Engine** |
| Génération de candidats bornée par « GPU arch + backend compat structurel » | ÉTAPE 4.2 §11, `_generate_candidates` | `HardwareProfile.interpreted.gpu_architecture_family`, `QuantizationDescriptor.gpu_architecture_required`, `QuantizationDescriptor.backend_compatible` | filtrage avant énumération | candidat exclu ou retenu | **Decision Engine**, pas Compatibility |
| Contrainte VRAM (`vram_fits`) | ÉTAPE 4.2 §11, `_evaluate_memory_constraint` | `MemoryEstimate.total_value_mib` vs `hardware_usable_vram(hardware)` | dépassement → `HardConstraint(violated=True)` | exclu si violé | **Decision Engine**, pas Compatibility |
| Contrainte VRAM en cas d'UNKNOWN (marge élargie) | ÉTAPE 4.2 §11, `_evaluate_memory_constraint` (branche `else`) | `UnknownComponentPolicy`, `hardware_defaults.yaml` (`unknown_widening_multiplier`, TBD) | `mem.total_confidence == UNKNOWN` | jamais un rejet automatique ni une valeur inventée | **Decision Engine** |
| `gpu_homogeneous=False` + `gpu_count>1` = HARD CONSTRAINT | ÉTAPE 4.2 §5 (règle de validation), renvoi implicite vers §10 | `HardwareProfile.interpreted.gpu_homogeneous`/`gpu_count` | GPU hétérogènes multiples | doit être traité en aval comme contrainte dure | **Aval** (Decision Engine, non précisé plus finement) |
| CUDA requirements | `RuntimeDescriptor.cuda_requirements: dict[str,str]` (§8) | non exploité par le pseudo-code §9 fourni | — | — | **Non traité explicitement par aucun pseudo-code du contrat** — TBD (voir §15) |
| `backend_compatible` de la quantization | `QuantizationDescriptor.backend_compatible: list[str]` (§7) | non déréférencé dans le pseudo-code §9 | — | — | Vraisemblablement **Decision Engine** (filtrage structurel candidats), pas confirmé explicitement par un pseudo-code dédié — TBD |

**Aucun seuil n'a été inventé** — le tableau ci-dessus ne contient que des
règles et sections effectivement présentes dans 4.2/4.3.

### Constat central de cette préparation

Le contrat ÉTAPE 4.2 §9 définit un **Compatibility Engine au périmètre
délibérément étroit** : il vérifie uniquement la compatibilité **runtime
↔ version/commit ↔ features demandées**, à partir de `RuntimeRegistry` +
`ModelDescriptor` + `required_features`. Il **ne prend pas
`HardwareProfile` en paramètre**, et **ne prend pas `QuantizationDescriptor`
en paramètre**. Les vérifications GPU architecture, VRAM, et
`gpu_homogeneous` sont, d'après le pseudo-code `decision/engine.py` §11,
la responsabilité du **Decision Engine** (5.6), pas de Compatibility
Engine (5.4).

Ceci diverge de la formulation de la mission 5.4.0 elle-même (§5 : « Ce
matériel est-il compatible avec ce modèle, cette quantification et ce
runtime ? », §6 qui liste `HardwareProfile` comme entrée attendue de
Compatibility). Conformément à la consigne §2 (« si deux documents
semblent contradictoires : documenter précisément le conflit, ne pas
choisir arbitrairement »), ce point est documenté ici comme un **écart
entre le cadrage informel de la mission et le contrat de référence 4.2
§9/§11**, pas résolu ni corrigé — voir problème classé en §15
(AUDIT-PREP-5.4-01, P1).

## 6. CompatibilityVerdict

Contrat exact, ÉTAPE 4.2 §9 (`compatibility/types.py`) :

```python
class CompatibilityVerdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    SUPPORTED_UNVERIFIED = "SUPPORTED_UNVERIFIED"
    UNSUPPORTED = "UNSUPPORTED"
    UNKNOWN = "UNKNOWN"

class CompatibilityReason(BaseModel):
    pass_name: str          # "version_min" | "broken_range" | "feature"
    detail: str

class CompatibilityEvidence(BaseModel):
    evidence_level: EvidenceLevel
    source: Optional[str]
    missing: list[str] = []

class CompatibilityResult(BaseModel):
    verdict: CompatibilityVerdict
    reasons: list[CompatibilityReason]
    evidence: CompatibilityEvidence
    checked_at: str
```

**4 valeurs de verdict**, pas 3 : il n'existe pas de valeur distincte
`INSUFFICIENT_EVIDENCE` demandée en §8 de la mission — c'est `UNKNOWN` qui
en tient lieu (produit explicitement par la PASSE 3 quand une feature a
`confidence == Confidence.UNKNOWN`). `UNKNOWN` n'est **jamais** transformé
automatiquement ni en `SUPPORTED` ni en `UNSUPPORTED` par le pseudo-code —
confirmé par lecture directe : la PASSE 3 retourne `CompatibilityVerdict.UNKNOWN`
immédiatement dès qu'une feature demandée a une confiance `UNKNOWN`, sans
poursuivre les vérifications suivantes.

Aucun type `compatibility/types.py` n'existe encore dans le code
(`qwen38_installer/compatibility/__init__.py` est un fichier vide) — à
créer en 5.4.1 selon ce contrat exact, sans champ ajouté.

## 7. UNKNOWN / Confidence / Evidence

Le contrat §9 réutilise directement les types transversaux déjà
implémentés dans `core/types.py` (`Confidence`, `EvidenceLevel`) — aucun
nouveau système de confiance n'est introduit :
- `CompatibilityEvidence.evidence_level: EvidenceLevel` (6 valeurs déjà
  définies dans `core/types.py`).
- `RuntimeDescriptor.supported_features.*` sont typés
  `ValueWithConfidence[bool]` (déjà implémenté), donc la règle absolue
  « `confidence == UNKNOWN` ⟹ `value is None` » (appliquée par
  `model_post_init`) s'applique automatiquement, sans code supplémentaire
  à écrire dans Compatibility Engine pour cette invariante.
- Aucune trace d'un second système de représentation d'UNKNOWN dans le
  pseudo-code §9 — cohérent avec la consigne §15 de la mission.

`UnknownComponentPolicy` (mentionnée dans `PROJECT_STATE.md` comme
appartenant à `memory/`, ÉTAPE 4.3 §1) n'est **pas** utilisée par
Compatibility Engine dans le pseudo-code §9 — elle apparaît uniquement dans
`decision/engine.py::_evaluate_memory_constraint` (§11), donc hors
périmètre 5.4.

## 8. ExplanationTrace

**`ExplanationTrace` n'est PAS un contrat formalisé dans 4.2/4.3.**
Recherche exhaustive (`grep`) : les seules occurrences sont (a) une
mention en forward-reference non typée dans `DeploymentPlan.explanation:
"ExplanationTrace"` (§12), (b) un commentaire `# pour ExplanationTrace`
dans `DecisionOutcome.all_scored` (§11), et (c) sa présence explicite dans
la liste des points **« recommandés mais non bloquants, non résolus »**
de l'audit ÉTAPE 4.1 (P11-P17), reconduite telle quelle par ÉTAPE 4.3 §350
comme « restant non résolus, comme annoncé dès l'ÉTAPE 4.2 ».

**Conclusion pour 5.4** : Compatibility Engine ne doit **pas** inventer ou
formaliser `ExplanationTrace` — ce n'est le contrat d'aucune étape
actuellement planifiée avec précision. Ce que Compatibility Engine produit
réellement comme trace explicative, c'est `CompatibilityResult.reasons`
(`list[CompatibilityReason]`) et `CompatibilityResult.evidence` — ces deux
champs suffisent au contrat §9 tel qu'écrit. Le module `diagnostics/`
(§22, ÉTAPE 5.12) produit un `DiagnosticReport` distinct, qui consomme
`HardwareProfile`/`MemoryEstimate`/`DeploymentPlan` mais pas directement
`CompatibilityResult` d'après le pseudo-code fourni.

## 9. Dépendances

Dépendances **autorisées** pour `compatibility/` selon le contrat et le
principe déjà appliqué à `hardware/`/`registry/` (ARCHITECTURE_DECISION_5.1A,
OPTION C) :
- `core.types` (`Confidence`, `EvidenceLevel`, `ValueWithConfidence`,
  `SchemaVersioned`).
- `core.errors` — **`CompatibilityError` existe déjà** dans
  `core/errors.py` (confirmé par lecture directe, ligne 80), héritée
  d'`InstallerError`, une des 14 catégories déjà validées. Le contrat §9
  précise d'ailleurs explicitement : « `CompatibilityEngine` ne lève
  jamais d'exception métier — un registre absent lève `RegistryError` » —
  donc `CompatibilityError` existe dans la hiérarchie mais n'est **pas**
  censée être levée par le pipeline nominal de `check()` tel que décrit
  ici (son usage exact reste donc un TBD mineur, voir §15).
- `registry.runtimes` (`RuntimeRegistry`, lecture seule) — **seule
  dépendance Registry confirmée par le pseudo-code §9** (le paramètre
  `runtime_registry: "RuntimeRegistryReader"` du constructeur).
- `hardware.profile` (schéma pur) — **non confirmé comme nécessaire par
  le pseudo-code §9 lui-même** (`HardwareProfile` n'apparaît pas dans la
  signature de `check()`), mais probablement listé dans HANDOFF_5.3 §23
  point 5 par anticipation d'un usage futur (§13 de ce rapport le
  reprend tel quel, sans le confirmer indépendamment).

Dépendances **interdites**, confirmées par la même logique que
`test_hardware_non_responsibility.py`/`test_registry_non_responsibility.py`
déjà en place :
- `hardware.probes`, `hardware.detector` (moteurs, toujours interdits).
- `download`, `runtime_manager`, `benchmark` (étapes futures, hors
  périmètre).
- `decision` (futur, ne doit jamais être importé — Compatibility ne doit
  jamais devenir Decision, §12/§18 de la mission).
- `memory` (futur — `CompatibilityResult` ne référence aucun
  `MemoryEstimate`).

Aucun code `compatibility/` n'existe encore (`__init__.py` vide) — aucune
violation possible à ce stade, cette section prépare uniquement les futurs
tests golden de dépendance (5.4.1+), à écrire sur le même patron que
`test_core_dependency_isolation.py`/`test_registry_non_responsibility.py`
(liste blanche explicite, pas de règle générique).

## 10. Registry

Contraintes déjà représentées dans les registries existants, pertinentes
pour Compatibility :
- `RuntimeDescriptor` : `min_version`, `min_known_good_commit`,
  `known_broken_ranges`, `supported_features.*` — **tout ce dont
  Compatibility Engine a besoin selon le pseudo-code §9 est déjà présent**
  dans le schéma existant, aucun champ manquant identifié pour le
  périmètre strict de §9.
- `QuantizationDescriptor.gpu_architecture_required`,
  `.backend_compatible` : présents, mais consommés par le **Decision
  Engine** (§11), pas par Compatibility selon le contrat §9 tel qu'écrit
  — voir §5.
- `ModelDescriptor.capabilities` (`vision`, `video`, `mtp`, `tool_calling`,
  `reasoning`) : existent, potentiellement la source des chaînes passées
  dans `required_features: list[str]` à `check()`, mais le contrat §9 ne
  précise pas explicitement ce mapping — TBD (voir §15).

Aucune donnée de production (Qwen3.8-27B, llama.cpp/vllm/sglang) n'a été
inventée pour ce rapport, conformément à la consigne §17 de la mission —
les trois registries restent vides de données réelles à ce stade du
projet (confirmé par lecture directe : `registry/*/data/.gitkeep`
uniquement).

## 11. DeploymentPlan

`qwen38_installer/core/deployment_plan.py` inspecté (lecture seule, non
modifié) :
- `PlanDecision.backend_verdict: Any` — le champ **destiné** à devenir
  `CompatibilityVerdict` (ou `CompatibilityResult` ? le contrat §12 ne
  précise pas lequel des deux types exactement — TBD, voir §15) reste
  `Any`, inchangé depuis 5.1/5.2/5.3.
- `DeploymentPlan.memory_estimate: Any` et `.explanation: Any` restent
  également `Any` — hors périmètre 5.4 (5.5 et 5.12 respectivement).
- Retypage `backend_verdict` : à documenter comme travail de sous-étape
  5.4.2/5.4.3 (une fois `compatibility/types.py::CompatibilityVerdict` ou
  `CompatibilityResult` validé et testé), en n'important que le schéma
  (jamais `compatibility/engine.py`) — même principe que le retypage
  `hardware_snapshot` en 5.3.

## 12. Limites de responsabilité

Chaîne confirmée par lecture directe du pseudo-code §9 et §11 :

```
RuntimeRegistry + ModelDescriptor + required_features
        ↓
Compatibility Engine (5.4)
        ↓
CompatibilityResult (verdict, reasons, evidence)
        ↓
   [consommé par Decision Engine, PAS retourné à Hardware]
```

En parallèle, **séparément** (pas en série après Compatibility comme le
schéma de la mission §12 le suggère) :

```
HardwareProfile + QuantizationDescriptor
        ↓
Decision Engine._generate_candidates (5.6) — filtrage GPU arch/backend
        ↓
Decision Engine._evaluate_memory_constraint (5.6) — VRAM, via Memory Engine
```

Le Decision Engine (5.6) est celui qui **appelle** `self._compat.check(...)`
pour chaque candidat déjà filtré par hardware — Compatibility Engine ne
reçoit donc jamais `HardwareProfile` directement, il est appelé **après**
un premier filtrage hardware fait ailleurs. Compatibility Engine ne
devient pas Decision Engine tant qu'il se limite au périmètre exact de
§9 (runtime/version/features) — le risque identifié par la mission §12/§18
est réel en pratique si l'implémentation 5.4 élargit silencieusement ce
périmètre pour « faire plus utile », ce qui violerait le contrat.

## 13. Interface attendue pour 5.5

D'après le contrat §11 (`decision/engine.py`), l'ordre réel des appels
dans le Decision Engine (5.6, pas 5.5) est :
1. `self._compat.check(...)` → `CompatibilityResult` (filtre `UNSUPPORTED`
   immédiatement).
2. `self._memory.estimate(...)` → `MemoryEstimate` (5.5, Memory Engine) —
   **appelé après** Compatibility, mais indépendamment de son résultat
   détaillé (seul le fait de ne pas être `UNSUPPORTED` conditionne l'appel).

Donc **5.5 (Memory Engine) ne reçoit pas directement `CompatibilityResult`
comme entrée** d'après le pseudo-code disponible — les deux moteurs sont
appelés en séquence par le Decision Engine (5.6), mais Memory Engine
prend ses propres paramètres (`model`, `quant`, `context`, `kv_dtype`,
`mtp`, `vision`, `hardware`, `tensor_parallel_degree`), sans
`CompatibilityResult` parmi eux. Ceci contredit une hypothèse implicite de
la mission §19 (« 5.5 devra recevoir de 5.4 ... `CompatibilityVerdict` »)
— documenté ici comme écart, non résolu, conformément à la consigne §2.

## 14. Tests à implémenter (identifiés, non écrits)

D'après le pseudo-code §9 et les 14 cas demandés en §20 de la mission,
recoupés avec ce qui est réellement exprimable par ce contrat étroit :

- version runtime au-dessus du minimum → `SUPPORTED`.
- version runtime en dessous du minimum → `UNSUPPORTED` (PASSE 1).
- commit dans une plage `known_broken_ranges` → `UNSUPPORTED` (PASSE 2).
- feature demandée avec `confidence == UNKNOWN` → `UNKNOWN` (PASSE 3),
  arrêt immédiat (pas de vérification des features suivantes).
- feature demandée avec `value=False` → `UNSUPPORTED`.
- feature demandée avec `confidence == ESTIMATED` → `SUPPORTED_UNVERIFIED`.
- toutes features `CONFIRMED`/`True` → `SUPPORTED`.
- runtime absent du Registry → `RegistryError(REGISTRY_NOT_FOUND)`, pas
  une exception `CompatibilityError`.
- déterminisme : mêmes entrées → même `CompatibilityResult` (`checked_at`
  excepté).
- `reasons` accumule les passes précédentes même en cas d'échec précoce
  (vérifié dans le pseudo-code : `reasons.append(p1)` avant le `return`
  anticipé).

**Non applicables au périmètre §9 tel qu'écrit** (à ne PAS tester dans
`compatibility/`, contrairement à la liste §20 de la mission, qui les
mélange avec le périmètre Decision/Memory) : GPU compatible/incompatible,
architecture GPU inconnue, VRAM insuffisante/inconnue, multi-GPU, absence
de GPU — ces cas relèvent de `decision/`/`memory/` (5.5/5.6) d'après §5 et
§12 ci-dessus.

## 15. Problèmes P0/P1/P2/P3

### PREP-5.4-01 — Périmètre de Compatibility Engine plus étroit que celui supposé par la mission 5.4.0
- **Catégorie** : P1 — écart de contrat (pas un bug de code, un écart
  entre le cadrage de mission et le contrat de référence).
- **Preuve** : signature exacte `check(self, runtime_name, runtime_version_or_commit, model, required_features)` (ÉTAPE 4.2 §9) — ni `HardwareProfile` ni `QuantizationDescriptor` en paramètre.
- **Source** : ÉTAPE 4.2 §9 (Compatibility Engine) vs §11 (Decision Engine, qui fait le filtrage GPU/VRAM).
- **Conséquence** : si 5.4.1+ implémente un Compatibility Engine qui
  prend `HardwareProfile`/`QuantizationDescriptor` en entrée pour juger
  du GPU/de la VRAM, ce serait soit (a) une extension non prévue par le
  contrat §9, soit (b) une confusion avec les responsabilités du futur
  Decision Engine (5.6) — risque explicitement signalé comme à éviter par
  la mission elle-même (§12/§18).
- **Recommandation** : implémenter 5.4 strictement selon le pseudo-code
  §9 (runtime/version/commit/features uniquement). Ne pas ajouter de
  paramètre `hardware`/`quantization` à `CompatibilityEngine.check()`
  sans une décision architecturale documentée équivalente à 5.1A.

### PREP-5.4-02 — `backend_verdict` : type cible ambigu (`CompatibilityVerdict` seul ou `CompatibilityResult` complet ?)
- **Catégorie** : P2 — décision provisoire à trancher en 5.4.
- **Preuve** : `PlanDecision.backend_verdict` documenté dans le code comme
  « devrait être `CompatibilityVerdict` » (docstring `deployment_plan.py`),
  mais `CompatibilityVerdict` est un simple enum à 4 valeurs — porter
  uniquement l'enum perdrait `reasons`/`evidence`/`checked_at`, qui
  semblent utiles à un plan sérialisé pour audit/diagnostic ultérieur. Le
  contrat 4.2 §12 ne tranche pas explicitement lequel des deux types
  (`CompatibilityVerdict` vs `CompatibilityResult`) est attendu.
- **Recommandation** : trancher explicitement au moment du retypage
  (5.4.2/5.4.3), documenter le choix comme décision de sous-étape.

### PREP-5.4-03 — Mapping `ModelDescriptor.capabilities` → `required_features: list[str]` non spécifié
- **Catégorie** : P2 — décision d'implémentation nécessaire, non fournie par le contrat.
- **Preuve** : `check()` reçoit `required_features: list[str]` en
  paramètre direct (fourni par l'appelant, cf. `c.required_features` dans
  `decision/engine.py`), sans qu'aucun pseudo-code ne montre comment ces
  chaînes sont dérivées de `ModelDescriptor.capabilities`
  (`vision`/`video`/`mtp`/`tool_calling`/`reasoning`).
- **Recommandation** : documenter comme TBD dans 5.4.1, ne pas inventer
  un mapping non écrit noir sur blanc dans 4.2/4.3.

### PREP-5.4-04 — `cuda_requirements`/`backend_compatible` non exploités par un pseudo-code explicite
- **Catégorie** : P3 — amélioration/clarification future, non bloquante.
- **Preuve** : `RuntimeDescriptor.cuda_requirements: dict[str,str]` (§8)
  et `QuantizationDescriptor.backend_compatible: list[str]` (§7) existent
  comme champs de schéma, mais aucun pseudo-code de §9 ou §11 ne montre
  explicitement leur utilisation dans une vérification.
- **Recommandation** : ne rien inventer ; à clarifier si un futur audit de
  clôture (5.4.xA) constate qu'ils restent inutilisés dans
  l'implémentation réelle.

### PREP-5.4-05 — `CompatibilityError` existe dans `core/errors.py` mais son usage réel n'est pas défini par §9
- **Catégorie** : P3 — clarification à apporter en 5.4.1, non bloquante.
- **Preuve** : contrat §9 : « `CompatibilityEngine` ne lève jamais
  d'exception métier ». `CompatibilityError` existe pourtant dans la
  hiérarchie (14 catégories §31). Son usage réel (erreurs de
  configuration interne du moteur, distinctes du pipeline nominal de
  `check()` ?) n'est précisé nulle part.
- **Recommandation** : documenter en 5.4.1 dans quels cas, s'il y en a,
  `CompatibilityError` est effectivement levée (probablement aucun cas
  nominal, seulement des erreurs de programmation/configuration).

### Aucun P0 identifié.
Aucun blocage architectural empêchant de commencer 5.4.1 n'a été trouvé —
le périmètre est clair une fois PREP-5.4-01 pris en compte, les schémas
d'entrée (`RuntimeDescriptor`) sont déjà complets et implémentés.

## 16. Sous-étapes proposées

### 5.4.1 — `compatibility/types.py` (schémas purs)
- **Objectif** : implémenter `CompatibilityVerdict`, `CompatibilityReason`,
  `CompatibilityEvidence`, `CompatibilityResult` exactement comme au
  contrat §9, sans champ ajouté.
- **Fichiers** : `qwen38_installer/compatibility/types.py`,
  `qwen38_installer/compatibility/__init__.py`.
- **Contrats utilisés** : ÉTAPE 4.2 §9 (types), `core.types`
  (`Confidence`, `EvidenceLevel`).
- **Dépendances** : `core.types` uniquement (schéma pur, aucune
  dépendance vers `registry`/`hardware`/`decision`/`memory` à ce stade).
- **Tests** : golden test de dépendance
  (`test_compatibility_non_responsibility.py`, même patron que
  `test_hardware_non_responsibility.py`), tests unitaires de construction
  Pydantic (validation des 4 valeurs d'enum, absence de champ prix/coût
  non prévu).
- **Critères de réussite** : schéma strictement fidèle au contrat, zéro
  dépendance interne au-delà de `core.types`.

### 5.4.2 — `compatibility/engine.py` (le moteur)
- **Objectif** : implémenter `CompatibilityEngine.check()` selon le
  pseudo-code exact §9 (3 passes), en résolvant PREP-5.4-03 (mapping
  features) et PREP-5.4-05 (usage de `CompatibilityError`) par une
  décision documentée, pas une improvisation silencieuse.
- **Fichiers** : `qwen38_installer/compatibility/engine.py`.
- **Contrats utilisés** : ÉTAPE 4.2 §9 (engine), §8 (RuntimeDescriptor,
  déjà implémenté).
- **Dépendances** : `compatibility.types` (5.4.1), `registry.runtimes`
  (`RuntimeRegistry`, lecture seule), `core.errors` (`RegistryError`).
  **Ne pas importer** `hardware.*`, `decision`, `memory`, `download`,
  `runtime_manager`, `benchmark` — conforme à PREP-5.4-01.
- **Tests** : les 10 cas listés en §14 de ce rapport, en unitaire (mock
  `RuntimeRegistry`), plus un test golden de dépendance dédié.
- **Critères de réussite** : les 10 cas produisent le verdict attendu ;
  aucune exception métier levée par le pipeline nominal (conforme à la
  clause « ne lève jamais » du contrat) ; `RegistryError` propagée telle
  quelle si le runtime est absent.

### 5.4.3 — Golden tests de dépendance + retypage `backend_verdict`
- **Objectif** : étendre `ALLOWED_BUSINESS_SCHEMA_MODULES` (tests golden
  déjà en place pour `core`/`registry`) à `compatibility.types`, puis
  trancher PREP-5.4-02 (`CompatibilityVerdict` vs `CompatibilityResult`)
  et retyper `PlanDecision.backend_verdict` en conséquence, en n'important
  que le schéma retenu (jamais `compatibility.engine`).
- **Fichiers** : `tests/golden/test_core_dependency_isolation.py`
  (extension liste blanche), `qwen38_installer/core/deployment_plan.py`
  (retypage d'un seul champ), `tests/unit/test_deployment_plan.py` (mise
  à jour, même principe que le retypage `hardware_snapshot` en 5.3).
- **Contrats utilisés** : ARCHITECTURE_DECISION_5.1A.md (même règle
  schémas purs/moteurs), ÉTAPE 4.2 §12.
- **Dépendances** : aucune nouvelle — réutilise le patron 5.3.
- **Tests** : test de non-régression sur les tests golden existants +
  nouveau cas `backend_verdict` typé.
- **Critères de réussite** : un seul champ retypé, les 3 autres
  placeholders (`memory_estimate`, `explanation`) restent `Any`, aucune
  régression sur les tests hérités.

### 5.4.4 — Documentation de clôture (HANDOFF_5.4.md) + décisions non prises
- **Objectif** : documenter explicitement PREP-5.4-01 à 05 comme
  résolues, différées, ou toujours TBD dans le HANDOFF final de 5.4,
  suivant le même format que HANDOFF_5.3.md.
- **Fichiers** : `docs/handoffs/HANDOFF_5.4.md`, `docs/PROJECT_STATE.md`.
- **Contrats utilisés** : aucun nouveau, synthèse des précédents.
- **Dépendances** : aucune.
- **Tests** : validation réelle (`pytest`/`ruff`/`mypy`) si un environnement
  avec accès réseau est disponible au moment de cette sous-étape — sinon
  documenter `NOT AVAILABLE` comme pour 5.3A, sans contourner.
- **Critères de réussite** : document complet, cohérent avec le code
  réellement livré en 5.4.1-5.4.3, aucune conclusion inventée.

### 5.4.5 — Audit de clôture 5.4A (optionnel, recommandé)
- **Objectif** : reproduire la même démarche qu'AUDIT_5.3A.md — lecture
  seule, vérification structurelle des dépendances, classification
  P0-P4 des écarts restants, verdict final.
- **Fichiers** : `docs/handoffs/AUDIT_5.4A.md` (nouveau, aucun autre
  fichier touché).
- **Contrats utilisés** : ÉTAPE 4.2 §9, ce document (`PREP_5.4.md`) comme
  référence de ce qui était prévu.
- **Dépendances** : aucune (lecture seule).
- **Tests** : ré-exécution réelle de `pytest`/`ruff`/`mypy` si possible.
- **Critères de réussite** : verdict `AUDIT PASSED` ou `PASSED WITH
  ISSUES`, cohérent avec les critères déjà utilisés pour 5.3A (P0/P1
  bloquants, P2/P3 non bloquants).

## 17. Conclusion

Le Compatibility Engine tel que défini par le contrat ÉTAPE 4.2 §9 est un
composant **au périmètre net et déjà bien spécifié** (types, 3 passes,
4 verdicts, exceptions), et ses seules dépendances Registry
(`RuntimeDescriptor`) sont déjà entièrement implémentées et testées depuis
l'ÉTAPE 5.2 — aucun travail Registry supplémentaire n'est nécessaire avant
de commencer 5.4.1. Le point de vigilance principal, documenté en
PREP-5.4-01, est que ce périmètre est **plus étroit** que ce que la
formulation générale de la mission 5.4.0 (et sans doute l'intuition
naturelle du nom « Compatibility Engine ») pourrait laisser supposer : les
vérifications GPU/VRAM/architecture appartiennent au Decision Engine
(5.6), pas à 5.4. Aucun P0 n'a été trouvé ; les points P1-P3 identifiés
sont soit des clarifications à trancher explicitement en 5.4.1-5.4.3
(PREP-5.4-02, 03, 05), soit des observations non bloquantes
(PREP-5.4-04).

---

### VERDICT ÉTAPE 5.4.0

🟢 **READY FOR 5.4.1**

(sous réserve que PREP-5.4-01 soit lu et acté avant d'écrire le code de
5.4.1 — c'est un cadrage de périmètre, pas un blocage : le contrat lui-même
est complet et cohérent pour ce périmètre étroit.)
