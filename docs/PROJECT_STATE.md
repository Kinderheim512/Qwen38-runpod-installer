# PROJECT_STATE — état persistant du projet

*Dernière mise à jour : ÉTAPE 5.2 (16 août 2026)*

> Ce fichier est un résumé COURT et maintenable. Il ne remplace pas les documents
> de référence (ÉTAPE 2 à 4.3) ni les HANDOFFs détaillés dans `docs/handoffs/`.

## Où nous en sommes

Socle `core/` (ÉTAPE 5.1, tension architecturale résolue en 5.1A) +
`registry/` (ÉTAPE 5.2, infrastructure Registry déclarative complète)
implémentés. **Aucun moteur métier** (`hardware/detector.py`,
`compatibility/engine.py`, `memory/engine.py`, `decision/`, `fallback/`,
`download/`, `runtime_manager/`, etc.) **n'est implémenté.** Prochaine
étape : **5.3 — Hardware Detection**.

Depuis ÉTAPE 5.2, le sandbox a accès réseau : `pytest`/`ruff`/`mypy`
s'exécutent réellement (voir « Tests » ci-dessous) — ce n'était pas le cas
en 5.0/5.1.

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
| 5.3 | Hardware Detection | ⬜ Non démarrée |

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
§21/§22) : `registry/` peut dépendre de `core.types`/`core.errors`, jamais
d'un moteur métier. Vérifié par un test golden dédié
(`tests/golden/test_registry_non_responsibility.py`).

## Extension du principe 5.1A en ÉTAPE 5.2 — `QuantizationDescriptor`

`QuantizationDescriptor.gpu_architecture_required` (ÉTAPE 4.2 §7) est typé
`GpuArchitectureFamily`, une classe de `hardware/profile.py` (§5) — fichier
qui n'existe pas encore et que ÉTAPE 5.2 §32 interdit explicitement de créer
prématurément. Traité par le **même principe** que les 4 `Any` de
`DeploymentPlan` (placeholder documenté, pas de nouvelle décision
architecturale nécessaire) : le champ reste `Any` jusqu'à l'implémentation
réelle de `hardware/profile.py` (ÉTAPE 5.3+). Voir HANDOFF_5.2.md.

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
- Type définitif des 4 champs PLACEHOLDER de `DeploymentPlan`/`PlanDecision`
  (`hardware_snapshot`, `memory_estimate`, `explanation`, `backend_verdict`)
  — retypage prévu au fur et à mesure de l'implémentation de `hardware/`,
  `memory/`, `compatibility/`, `diagnostics/` (voir plan de migration,
  ARCHITECTURE_DECISION_5.1A.md §13). **Non touchés en ÉTAPE 5.2** (§33 du
  brief).
- Type définitif de `QuantizationDescriptor.gpu_architecture_required`
  (PLACEHOLDER `Any`, voir section dédiée ci-dessus) — retypage prévu à
  l'implémentation de `hardware/profile.py` (5.3+).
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

- `pytest` : **128/128 tests passent** (87 hérités de 5.0/5.1 sans
  régression + 41 nouveaux en 5.2 : loader générique, 3 registries,
  hardware_defaults, RegistryError, 2 tests golden dédiés).
- `ruff check .` : 0 erreur (35 erreurs pré-existantes de 5.0/5.1, jamais
  détectées faute d'exécution réelle, corrigées en ÉTAPE 5.2 dans un commit
  dédié — voir HANDOFF_5.2.md § Validation réelle). `UP042` (`str, Enum` →
  `StrEnum`) ignoré intentionnellement et documenté dans `pyproject.toml`
  (le contrat ÉTAPE 4.2 §4 fixe littéralement `class X(str, Enum)`).
- `ruff format --check .` : 0 écart.
- `mypy` : 0 erreur sur 40 fichiers source.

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

## Décisions NON prises

- Forme finale de `HardwareProfile`/`MemoryEstimate`/`CompatibilityVerdict`/
  `ExplanationTrace` — non anticipée, aucun stub métier créé.
- `DeploymentPlan` frozen ou non au niveau Pydantic — non tranché.
- Provenance : pas de wrapper `Provenance` séparé introduit — ÉTAPE 4.2 ne
  le définit pas pour `ModelDescriptor`/`QuantizationDescriptor`/`RuntimeDescriptor`
  (seulement des champs `source`/`revision` par descripteur) ; rien inventé.

## Prochain objectif

ÉTAPE 5.3 — Hardware Detection (`hardware/probes.py`, `hardware/detector.py`,
`hardware/profile.py`), en respectant le contrat ÉTAPE 4.2 §5. `hardware/profile.py`
devra exposer `HardwareProfile`/`GpuArchitectureFamily` comme des schémas
purs (pas de dépendance vers un moteur), pour permettre ensuite le retypage
de `DeploymentPlan.hardware_snapshot` (core) et
`QuantizationDescriptor.gpu_architecture_required` (registry) — voir
ARCHITECTURE_DECISION_5.1A.md §13 et HANDOFF_5.2.md § Instructions pour 5.3.
