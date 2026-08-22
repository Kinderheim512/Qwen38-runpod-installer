# PROJECT_STATE — état persistant du projet

*Dernière mise à jour : ÉTAPE 5.4.4 — clôture de 5.4 (22 août 2026)*

> Ce fichier est un résumé COURT et maintenable. Il ne remplace pas les documents
> de référence (ÉTAPE 2 à 4.3) ni les HANDOFFs détaillés dans `docs/handoffs/`.

## Où nous en sommes

Socle `core/` (ÉTAPE 5.1, tension architecturale résolue en 5.1A) +
`registry/` (ÉTAPE 5.2, infrastructure Registry déclarative complète) +
`hardware/` (ÉTAPE 5.3, premier MOTEUR métier implémenté : schémas, probes,
detector) + `compatibility/` (ÉTAPE 5.4, deuxième MOTEUR métier implémenté :
schémas + `CompatibilityEngine`) sont en place. **Aucun autre moteur métier**
(`memory/engine.py`, `decision/`, `fallback/`, `download/`,
`runtime_manager/`, etc.) **n'est implémenté.**

**ÉTAPE 5.3 auditée et officiellement clôturée avec réserves** (audit de
clôture ÉTAPE 5.3A, 🟡 AUDIT PASSED WITH ISSUES, aucun P0/P1 —
`docs/handoffs/AUDIT_5.3A.md`). Voir section dédiée « Clôture ÉTAPE 5.3A »
ci-dessous.

**ÉTAPE 5.4 (Compatibility Engine) terminée et clôturée** — 5.4.1 (schémas),
5.4.2B (moteur), 5.4.3B (retypage `PlanDecision.backend_verdict`), 5.4.4
(clôture documentaire, ce document). Voir section dédiée « Clôture ÉTAPE 5.4 »
ci-dessous et `docs/handoffs/HANDOFF_5.4.md` (synthèse complète). Prochaine
étape : **5.5 — Memory Engine**.

Depuis ÉTAPE 5.2, le sandbox a accès réseau : `pytest`/`ruff`/`mypy`
s'exécutent réellement (voir « Tests » ci-dessous).

## Étapes validées

| Étape | Contenu | Statut |
|---|---|---|
| 1 | Spécification | ✅ Validée |
| 2 | Validation technique | ✅ Validée |
| 3 | Architecture définitive | ✅ Validée (document non fourni comme référence directe à 5.0/5.1 — voir `docs/adr/README.md`) |
| 4 / 4.1 | Conception technique + audit | ✅ Validée (corrigée en 4.2) |
| 4.2 | Conception technique corrigée (11 corrections de l'audit 4.1) | ✅ Validée |
| 4.3 | Correction finale de cohérence (4 corrections) | ✅ Validée — 🟢 PRÊTE POUR ÉTAPE 5 |
| 5.0 | Initialisation du repository | ✅ Réalisée — `docs/handoffs/HANDOFF_5.0.md` |
| 5.1 | Core Types + Schemas | ✅ Réalisée, réserves levées en 5.2 (validation réelle) — `docs/handoffs/HANDOFF_5.1.md` |
| 5.1A | Décision architecturale — placement de `DeploymentPlan` | ✅ **OPTION C retenue** — `docs/handoffs/ARCHITECTURE_DECISION_5.1A.md` |
| 5.2 | Registry | ✅ Réalisée — `docs/handoffs/HANDOFF_5.2.md` |
| 5.3 | Hardware Detection | ✅ Réalisée — `docs/handoffs/HANDOFF_5.3.md` — 🟡 **Clôturée avec réserves** (audit `docs/handoffs/AUDIT_5.3A.md`) |
| 5.4 | Compatibility Engine (5.4.1 schémas + 5.4.2B moteur + 5.4.3B retypage + 5.4.4 clôture) | ✅ **Réalisée et clôturée** — `docs/handoffs/HANDOFF_5.4.md` |

## Contrats figés (ÉTAPE 4.2 + 4.3, ne pas rouvrir sans justification)

- Arborescence du projet (ÉTAPE 4.2 §2, confirmée par ÉTAPE 4.3).
- Pydantic v2 pour tous les contrats sérialisables ; dataclasses pour les objets
  internes non sérialisés.
- `install.sh` = bootstrap Bash minimal uniquement (implémentation réelle
  différée à l'ÉTAPE 5.13).
- `Confidence` (5 valeurs) + `EvidenceLevel` (6 valeurs) + `ValueWithConfidence[T]`
  (règle UNKNOWN appliquée par `model_post_init`) + `SchemaVersioned`
  (ÉTAPE 4.2 §4) — **implémentés et validés réellement** (`pytest`/`mypy`,
  ÉTAPE 5.2).
- Hiérarchie `InstallerError` — **14 catégories** depuis ÉTAPE 5.2 : les 13 de
  ÉTAPE 4.2 §31 + `RegistryError` (absente de la liste figée §31 mais
  explicitement nommée en toutes lettres dans ÉTAPE 4.2 §9 et autorisée par
  le brief ÉTAPE 5.2 §20 — voir HANDOFF_5.2.md) + `IllegalTransitionError`,
  renommages `MemoryEngineError`/`RuntimeInstallError` pour ne pas masquer les
  builtins — **implémentée et validée réellement** (ÉTAPE 5.2).
- `EventBus` + `Event` (core/events.py) — **implémentés et validés réellement**.
  Décisions de tooling (ordre des abonnés, isolation des erreurs) documentées
  dans HANDOFF_5.1.md.
- `DeploymentState` — **19 états** (18 ÉTAPE 4.2 §13 + `DOWNLOAD_RETRYING`
  ajouté par ÉTAPE 4.3 §4). `TRANSITIONS` + `StateMachine` — **implémentés et
  validés réellement**, y compris la correction ÉTAPE 4.3 §4 (`DOWNLOADING`
  ne transite plus jamais vers `FALLBACK`).
- **`DeploymentPlan` reste dans `core/deployment_plan.py`** (décision 5.1A,
  OPTION C) — voir section dédiée ci-dessous.
- `UnknownComponentPolicy` avec `UnknownPolicyStatus` (`CALIBRATED` /
  `UNKNOWN_POLICY_UNRESOLVED`), construite via `.build()` (correction ÉTAPE
  4.3 §1) — pas encore implémentée (appartient à `memory/`, hors périmètre
  5.1/5.2).
- Graphe de dépendances entre modules et liste des dépendances interdites
  (ÉTAPE 4.2 §3) — vérifié réellement pour `core/` ET `registry/` (deux
  tests golden distincts, exécutés). À étendre aux autres modules au fur et
  à mesure de leur implémentation.
- `registry/hardware_defaults.yaml` (`schema_version: "1.0.1"`) comme source
  unique des constantes de configuration (ÉTAPE 4.3 §4/§7-A) — **chargé et
  validé réellement via `HardwareDefaultsConfig` (ÉTAPE 5.2)**, valeurs TBD
  confirmées `None` (pas `0`/`false`).
- `registry/models/schema.py::ModelDescriptor`, `registry/quantizations/schema.py::QuantizationDescriptor`,
  `registry/runtimes/schema.py::RuntimeDescriptor` (ÉTAPE 4.2 §6/§7/§8) —
  **implémentés et validés réellement (ÉTAPE 5.2)**, aucune donnée de
  production instanciée (Qwen3.8-27B, llama.cpp/vllm/sglang) — Registry
  générique uniquement.
- `hardware/profile.py::GpuRaw`, `HardwareRaw`, `StorageMount`,
  `GpuArchitectureFamily`, `VramSafetyClass`, `HardwareInterpreted`,
  `HardwareProfile` (ÉTAPE 4.2 §5) — **implémentés et validés réellement
  (ÉTAPE 5.3)**, schéma pur (aucune dépendance interne au projet).
  `hardware/probes.py` (collecte `nvidia-smi`/`/proc`) et
  `hardware/detector.py::HardwareDetector` (orchestration) — moteur complet,
  100 % testable offline (probes mockées/injectées).

## Décision architecturale 5.1A — RÉSOLUE

`docs/handoffs/ARCHITECTURE_DECISION_5.1A.md` — **OPTION C retenue** :
`DeploymentPlan` reste dans `core/deployment_plan.py` (aucun déplacement de
fichier), avec clarification explicite de la règle d'indépendance de
`core` :

> `core` **peut** dépendre des **schémas de données purs** des domaines
> métier (classes Pydantic sans logique). `core` **ne doit jamais** dépendre
> d'un **moteur** métier (`*/engine.py`, `*/detector.py`, `*/probes.py`,
> `*/manager.py`).

Cette règle s'applique désormais identiquement à `registry/` (ÉTAPE 5.2
§21/§22) : `registry/` peut dépendre de `core.types`/`core.errors`/schémas
métier purs, jamais d'un moteur métier. Vérifié par des tests golden dédiés
(`tests/golden/test_registry_non_responsibility.py`,
`tests/golden/test_hardware_non_responsibility.py`).

## Premier retypage réel — ÉTAPE 5.3 — `hardware_snapshot` et `gpu_architecture_required`

`hardware/profile.py` a été implémenté à l'ÉTAPE 5.3 (schéma pur, sans
dépendance interne au projet). Conformément au plan de migration
d'ARCHITECTURE_DECISION_5.1A.md §13 :

- `DeploymentPlan.hardware_snapshot` : `Any` → `HardwareProfile`, en
  important exclusivement `qwen38_installer.hardware.profile`.
- `QuantizationDescriptor.gpu_architecture_required` : `Any` →
  `GpuArchitectureFamily | None`, même principe.

Les tests golden de dépendance (`test_core_dependency_isolation.py`,
`test_registry_non_responsibility.py`) ont été réécrits (pas simplement
assouplis) pour distinguer explicitement, via une liste blanche
(`ALLOWED_BUSINESS_SCHEMA_MODULES = {"hardware.profile"}`), les SCHÉMAS
autorisés des MOTEURS toujours interdits (`hardware.detector`,
`hardware.probes`) — les deux sens sont vérifiés : `core`/`registry`
peuvent importer `hardware.profile`, mais `hardware.profile` n'importe rien
en retour (pas de cycle, vérifié par
`tests/golden/test_hardware_non_responsibility.py`).

Deuxième retypage réel — ÉTAPE 5.4.3B — `PlanDecision.backend_verdict` :
`Any` → `CompatibilityVerdict`, en important exclusivement
`qwen38_installer.compatibility.types` (schéma pur), jamais
`compatibility.engine` (moteur) — même principe que ci-dessus. Décision
documentée dans `docs/handoffs/DECISIONS_5.4.2A.md` §14 (Décision 10) et
appliquée par `docs/handoffs/HANDOFF_5.4.3B.md`. La liste blanche
`ALLOWED_BUSINESS_SCHEMA_MODULES` (`tests/golden/test_core_dependency_isolation.py`)
inclut désormais `compatibility.types`, symétriquement à `hardware.profile`.

Les 2 autres champs PLACEHOLDER (`memory_estimate`, `explanation`) restent
`Any` — retypage prévu à 5.5 (`MemoryEstimate`), 5.12 (`ExplanationTrace`).

## TBD légitimes (ne jamais combler par une valeur inventée)

- Version Python plancher exacte de l'installateur (ÉTAPE 4.2 §1 : `[TBD]`) —
  valeur **provisoire** `>=3.11` retenue à l'ÉTAPE 5.0.
- `unknown_widening_multiplier`, `download_max_retries`,
  `download_retry_backoff_base_s` — `null` dans `hardware_defaults.yaml`,
  confirmé rester `None` par un test réel (ÉTAPE 5.2).
- Taille réelle de l'état Gated DeltaNet (ÉTAPE 2 §13).
- Formule exacte de répartition VRAM multi-GPU (`tensor_parallel_degree`).
- Poids définitifs du scoring, `context_floor`, seuils numériques du Replay.
- Version/commit SGLang minimale.
- ADR-001 à ADR-006 : contenu non recopié dans `docs/adr/` (document ÉTAPE 3
  non fourni comme référence à 5.0/5.1/5.2 — voir `docs/adr/README.md`).
- Type définitif des 3 champs PLACEHOLDER restants de
  `DeploymentPlan`/`PlanDecision` (`memory_estimate`, `explanation`,
  `backend_verdict`) — retypage prévu au fur et à mesure de l'implémentation
  de `memory/` (5.5), `compatibility/` (5.4), `diagnostics/` (5.12) — voir
  plan de migration, ARCHITECTURE_DECISION_5.1A.md §13.
  **`hardware_snapshot` retypé en ÉTAPE 5.3** (voir section dédiée
  ci-dessus).
- **`QuantizationDescriptor.gpu_architecture_required` retypé en ÉTAPE 5.3**
  (`GpuArchitectureFamily | None`, voir section dédiée ci-dessus).
- `cuda_runtime_version` et `nvlink_present` de `GpuRaw` restent
  systématiquement `None` en sortie de `hardware/probes.py` : la version
  CUDA runtime nécessite un parsing distinct de l'en-tête `nvidia-smi -q`
  (non fait en 5.3), et la présence NVLink nécessite `nvidia-smi nvlink -s`
  (non implémenté en 5.3) — TBD explicite, pas une valeur devinée.
- Table de correspondance modèle GPU → `GpuArchitectureFamily`
  (`hardware/detector.py::_GPU_MODEL_ARCHITECTURE_HINTS`) — volontairement
  limitée aux modèles RunPod les plus courants (Ampere/Ada/Hopper/Blackwell),
  PAS exhaustive ; tout modèle absent de la table retourne `UNKNOWN` (jamais
  une famille devinée). À étendre au fur et à mesure des retours réels.
- Seuils `VramSafetyClass` (`_VRAM_SAFETY_TIGHT_MAX_MIB`/
  `_VRAM_SAFETY_STANDARD_MAX_MIB`, `hardware/detector.py`) — repère
  qualitatif TBD grossier, PAS une formule de marge (appartient à Memory
  Engine, 5.5). Champ purement informatif, non utilisé par le Decision
  Engine (ÉTAPE 4.2 §5).
- `DeploymentPlan` est-il `frozen` (Pydantic) ? Le contrat ÉTAPE 4.2 §12 ne
  le précise pas explicitement — non tranché.
- Les méthodes opérationnelles de `DeploymentPlan` (`from_candidate`,
  `save`, `load`, `compare`, `export`, ÉTAPE 4.2 §12) ne sont pas
  implémentées — dépendent de `StorageManager`/Decision Engine/Diagnostics,
  hors périmètre 5.1/5.2.
- Mécanisme exact de sérialisation « référencé, pas dupliqué » de
  `DeploymentPlan.hardware_snapshot` (ÉTAPE 4.2 §5) — à trancher au moment
  de `StorageManager` (5.8+).
- Données réelles de production des registries (`registry/models/data/qwen3.8-27b.yaml`,
  `registry/runtimes/data/{llama_cpp,vllm,sglang}.yaml`,
  `registry/quantizations/data/*.yaml`) — volontairement absentes (§10/§23
  du brief ÉTAPE 5.2 : ne jamais inventer de donnée technique réelle).
  L'infrastructure (schémas, loader, lookup) est prête à les recevoir.

## Tests

**Depuis ÉTAPE 5.2, `pytest`/`ruff`/`mypy` s'exécutent réellement** (réseau
disponible dans le sandbox — ce n'était pas le cas en 5.0/5.1, voir
HANDOFF_5.1.md § Tests non exécutables).

- `pytest` : **208/208 tests passent** (128 hérités de 5.0/5.1/5.2 sans
  régression + 29 unitaires `hardware/profile.py` + 27 unitaires
  `hardware/probes.py` + 15 unitaires `hardware/detector.py` + 4
  d'intégration bout-en-bout + 5 golden `test_hardware_non_responsibility.py`,
  golden de dépendance `core`/`registry` réécrits pour ÉTAPE 5.3).
- `ruff check .` : 0 erreur. `UP042` (`str, Enum` → `StrEnum`) ignoré
  intentionnellement et documenté dans `pyproject.toml` (le contrat ÉTAPE
  4.2 §4 fixe littéralement `class X(str, Enum)`).
- `ruff format --check .` : 0 écart.
- `mypy` : 0 erreur sur 43 fichiers source.

**Mise à jour ÉTAPE 5.4 (validation réelle exécutée sur machine Windows,
pas dans le sandbox d'audit)** : `pytest -q` → **292 passed** (couvre
`compatibility/types.py` 5.4.1, `compatibility/engine.py` 5.4.2B, et les
tests `deployment_plan`/golden mis à jour en 5.4.3B). `ruff check .` :
clean. `mypy` : clean. `ruff format --check .` : ne signale plus que 3
documents Markdown historiques non reformatés (`docs/handoffs/AUDIT_5.3A.md`,
`docs/handoffs/HANDOFF_5.4.1.md`, `docs/handoffs/PREP_5.4.md`) — pas de
code source concerné. Détail complet : `docs/handoffs/HANDOFF_5.4.md`.

## Décisions prises à l'ÉTAPE 5.1 (tooling, non architecturales)

- `EventBus` : ordre des abonnés = ordre d'abonnement ; erreurs des abonnés
  isolées (n'interrompent ni les autres abonnés ni l'appelant), avec callback
  `on_handler_error` optionnel ; pas de retry, pas de persistance.
- `SchemaVersioned.schema_version` : validation de format semver simple
  (`^\d+\.\d+\.\d+$`) via `Field(pattern=...)`.
- `IllegalTransitionError` : `code` toujours `"ILLEGAL_TRANSITION"` (déterministe).

## Décisions prises à l'ÉTAPE 5.2

- `DeploymentPlan` reste dans `core/` (5.1A, OPTION C) — voir section dédiée.
- `RegistryError` ajoutée à `core/errors.py` comme 14ᵉ catégorie (§20).
- Une entrée Registry = un fichier YAML (ÉTAPE 4.2 §2 : `data/*.yaml`),
  parcours trié pour un lookup déterministe.
- Dossier Registry inexistant → `RegistryError(REGISTRY_SOURCE_INVALID)` ;
  dossier existant mais vide → registre vide, PAS une erreur (§25.7/§25.8).
- Doublon d'ID → toujours une erreur (`REGISTRY_DUPLICATE_ID`), jamais
  « le dernier gagne » (§18).
- `RuntimeRegistry` utilise `name` comme clé de lookup (pas de `runtime_id`
  inventé — ÉTAPE 4.2 §8 ne définit que `name`).
- Pas de support JSON pour les registries (uniquement YAML, §29 : un seul
  parser) — noté comme volontairement non implémenté.
- Aucune donnée de production instanciée dans les registries (§10/§23).

## Décisions prises à l'ÉTAPE 5.3

- `hardware/profile.py` n'introduit ni `Confidence`, ni `EvidenceLevel`, ni
  `ValueWithConfidence[T]` — ÉTAPE 4.2 §5 n'en fait usage pour aucun des 7
  types du contrat ; l'absence d'observation est représentée uniquement par
  `Optional[T] = None` (ex. `cuda_runtime_version`), jamais par ces wrappers
  (§6 : ne pas ajouter de champ métier non prévu).
  Voir `test_contract_does_not_introduce_confidence_or_evidence_wrapper`.
  `HardwareDefaultsConfig` (registry/) reste le seul endroit à utiliser ces
  types transversaux pour l'instant.
- `nvidia-smi` absent (`NvidiaSmiStatus.NOT_FOUND`) est traité comme
  « environnement sans GPU NVIDIA » (`gpus=[]`), PAS comme une erreur —
  distinct de `COMMAND_FAILED`/`TIMEOUT`/`EMPTY_OUTPUT`/`MALFORMED_OUTPUT`,
  qui lèvent tous `HardwareError(code="HARDWARE_GPU_DETECTION_FAILED")`.
  Décision de tooling documentée dans `hardware/detector.py::HardwareDetector.detect`
  (permet un pipeline CPU-only/diagnostic sans bloquer).
- Reconnaissance de `GpuArchitectureFamily` par correspondance de
  sous-chaîne sur `model_name` (chaîne brute `nvidia-smi`), table non
  exhaustive, retour `UNKNOWN` en cas d'absence de correspondance ou de
  GPU hétérogènes (familles différentes au sein d'un même profil) — jamais
  une famille devinée.
- `probe_storage` omet silencieusement un point de montage candidat absent
  du système (ex. `/workspace` hors RunPod) — pas une erreur, cohérent avec
  §19 (ne pas transformer 5.3 en outil général d'inventaire).
- `cuda_runtime_version` et `nvlink_present` volontairement toujours `None`
  en 5.3 (nécessitent des commandes/parsing distincts, non implémentés) —
  voir TBD légitimes.
- Golden tests de dépendance (`core`, `registry`) réécrits avec liste
  blanche explicite `ALLOWED_BUSINESS_SCHEMA_MODULES` plutôt qu'une règle
  générique, conformément à ARCHITECTURE_DECISION_5.1A.md §15 point 1
  (risque de dérive identifié).

## Décisions prises à l'ÉTAPE 5.4

- Périmètre de `CompatibilityEngine.check()` confirmé strictement borné à
  runtime/version-commit/features requises — ne prend ni `HardwareProfile`
  ni `QuantizationDescriptor` en entrée (PREP-5.4-01, confirmé par la
  signature réelle du code, pas seulement par le contrat).
- `PlanDecision.backend_verdict` retypé `CompatibilityVerdict` (l'enum
  seul), pas `CompatibilityResult` complet — la trace complète
  (`reasons`/`evidence`/`checked_at`) relève d'`ExplanationTrace` (5.12),
  pas de ce champ (PREP-5.4-02, Décision 10).
- Mapping `ModelDescriptor.capabilities` → `required_features` : **non
  effectué par `CompatibilityEngine`** — reste la responsabilité de
  l'appelant (Decision Engine, 5.6). `required_features` est un paramètre
  d'entrée pris tel quel (PREP-5.4-03, Décision 6).
- `cuda_requirements` (`RuntimeDescriptor`) non déréférencé par
  `CompatibilityEngine` — non exploité par un pseudo-code explicite du
  contrat, non inventé (PREP-5.4-04).
- `CompatibilityError` réservée aux violations de contrat d'appel
  (`required_features` invalide, entrée requise vide) — jamais utilisée
  pour une incompatibilité normale (`UNSUPPORTED`) ni une indétermination
  (`UNKNOWN`), qui restent des `CompatibilityResult` normaux, pas des
  exceptions (PREP-5.4-05, Décision 8).
- Détail complet des 12 décisions d'architecture du moteur (comparaison
  version/commit, `known_broken_ranges`, agrégation multi-raisons/
  multi-évidence, `EvidenceLevel` par verdict, etc.) :
  `docs/handoffs/DECISIONS_5.4.2A.md`. Non résumé ici pour éviter la
  duplication — ce fichier reste un résumé court.
- `compatibility/__init__.py` **n'expose toujours pas**
  `CompatibilityEngine` dans son `__all__` (reste limité aux 4 types de
  5.4.1) — écart entre la docstring du module (qui annonçait cet export
  pour 5.4.2) et le code livré, tranché comme **reporté** plutôt que
  corrigé dans le périmètre resserré de 5.4.3B/5.4.4 (voir
  `docs/handoffs/HANDOFF_5.4.md`).

## Clôture ÉTAPE 5.3A — audit de clôture Hardware Detection

Audit de clôture réalisé (voir `docs/handoffs/AUDIT_5.3A.md`, rapport
complet). **Verdict : 🟡 AUDIT PASSED WITH ISSUES — aucun P0, aucun P1
démontrable contre un contrat explicite.** ÉTAPE 5.3 est donc considérée
**officiellement clôturée avec réserves** (pas de blocage architectural,
pas de correction de code effectuée dans le cadre de l'audit).

Réserves documentées (non corrigées — correction éventuelle différée à une
étape dédiée 5.3B si jugée utile) :

- **AUDIT-5.3A-01 (P2)** — Les seuils `VramSafetyClass`
  (`_VRAM_SAFETY_TIGHT_MAX_MIB`/`_VRAM_SAFETY_STANDARD_MAX_MIB`,
  `hardware/detector.py`) ne sont définis par aucun document de référence
  (4.2/4.3) et ne sont pas centralisés dans `registry/hardware_defaults.yaml`
  comme les autres constantes TBD du projet. Champ purement informatif, non
  utilisé par le Decision Engine — impact fonctionnel nul à ce stade.
- **AUDIT-5.3A-02 (P3)** — `nvidia-smi` absent (`NOT_FOUND`) et « GPU
  physiquement absent » convergent vers la même sortie observable
  (`gpus=[]`), sans champ de schéma pour les distinguer (le contrat 4.2/4.3
  n'exige pas cette distinction). Limite connue plutôt qu'un défaut,
  documentée pour un futur module Diagnostics.
- Limite de l'audit lui-même : `pytest`/`ruff`/`mypy` n'ont pas pu être
  réexécutés dans l'environnement d'audit (pas d'accès réseau) — l'audit
  s'appuie sur une revue statique complète, recoupée avec les résultats
  déclarés (non revérifiés indépendamment) par `HANDOFF_5.3.md` §15/§16.

## Clôture ÉTAPE 5.4 — Compatibility Engine

Sous-étapes réalisées : 5.4.1 (`compatibility/types.py`, commit `71d80eb`),
5.4.2A (design/décisions, non codé), 5.4.2B (`compatibility/engine.py`,
commit `edfe001`), 5.4.3A (design, non codé), 5.4.3B (retypage
`PlanDecision.backend_verdict`, commit `a3d4101`), 5.4.4 (clôture
documentaire, ce document + `docs/handoffs/HANDOFF_5.4.md`).

Validations réellement exécutées (machine Windows, cf. « Tests »
ci-dessus) : `pytest` 292 passed, `ruff check .` clean, `mypy` clean,
`ruff format --check .` signalant uniquement 3 documents historiques non
formatés (aucun code source).

Réserves documentées, non bloquantes (détail : `docs/handoffs/HANDOFF_5.4.md`) :
- `compatibility/__init__.py` n'expose pas `CompatibilityEngine` (reporté).
- Comportement de coercition Pydantic string → enum sur `backend_verdict`
  non vérifié par un test dédié (aucune régression connue, simple absence
  de couverture explicite).
- Registries (`registry/*/data/`) toujours sans données de production —
  sans rapport avec 5.4, à traiter en 5.5+.

## Décisions NON prises

- Forme finale de `MemoryEstimate`/`ExplanationTrace` — non anticipée, aucun
  stub métier créé (`HardwareProfile` et `CompatibilityVerdict` sont
  maintenant définitifs, voir ci-dessus).
- `DeploymentPlan` frozen ou non au niveau Pydantic — non tranché.
- Provenance : pas de wrapper `Provenance` séparé introduit — ÉTAPE 4.2 ne
  le définit pas pour `ModelDescriptor`/`QuantizationDescriptor`/`RuntimeDescriptor`
  (seulement des champs `source`/`revision` par descripteur) ; rien inventé.
- Table de correspondance modèle GPU → architecture non déclarée comme
  exhaustive/définitive — volontairement laissée extensible (voir TBD).

## Prochain objectif

ÉTAPE 5.5 — Memory Engine (`memory/engine.py`, `memory/types.py`), en
respectant le contrat ÉTAPE 4.2 §10 (`MemoryEstimate`,
`UnknownComponentPolicy`). Pourra consommer `HardwareProfile` (5.3),
`QuantizationDescriptor` (5.2) et `ModelDescriptor` (5.2, schémas). Permettra
ensuite le retypage de `DeploymentPlan.memory_estimate` (`Any` →
`MemoryEstimate`) — voir ARCHITECTURE_DECISION_5.1A.md §13.

Rappel explicite (pour ne pas répéter la confusion déjà signalée pour
Compatibility Engine) : Memory Engine ne prend pas `CompatibilityResult`/
`CompatibilityVerdict` en entrée directe — les deux moteurs sont appelés en
séquence par le futur Decision Engine (5.6), pas chaînés entre eux
(`docs/handoffs/PREP_5.4.md` §13, confirmé par le pseudo-code ÉTAPE 4.2 §11).
