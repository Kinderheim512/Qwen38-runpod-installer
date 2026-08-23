# HANDOFF_5.5.0 — Préparation / Audit architectural du Memory Engine

## 1. État Git

**Non vérifiable directement** — le zip fourni (`Qwen38-runpod-installer-main__3_.zip`) ne contient pas de `.git` (`git status` échoue : `fatal: not a git repository`). Aucune des commandes demandées (`git log`, `git branch -a`, `git rev-parse HEAD/origin/main`, `git merge-base`) n'a donc pu être exécutée réellement.

**Vérification alternative effectuée** : comparaison de contenu intégrale (`diff -rq`) entre ce zip et l'état produit et poussé en `ff985e5` lors de la session précédente (clôture 5.4.4). **Résultat : aucune différence, fichier par fichier.** `docs/PROJECT_STATE.md` et `docs/handoffs/HANDOFF_5.4.md` sont identiques à la version poussée. Ceci constitue une preuve de contenu forte (pas une preuve Git) que ce zip correspond à `ff985e5`.

**À confirmer sur la machine avec accès au dépôt réel avant toute suite** :
```
git status
git log --oneline --decorate -10
git rev-parse HEAD
git rev-parse origin/main
```
Attendu : `HEAD == origin/main == ff985e5`, working tree propre.

## 2. Documents examinés

- `docs/PROJECT_STATE.md`, `docs/handoffs/HANDOFF_5.4.md` (repo réel, confirmés à jour).
- `docs/handoffs/PREP_5.4.md`, `ARCHITECTURE_DECISION_5.1A.md` (repo réel).
- **Aucun `PREP_5.5.md`, `DESIGN_5.5.*.md`, `HANDOFF_5.5*.md` n'existe** — recherche exhaustive (`find`, `grep -rl "5\.5"`) : seuls des *renvois* à une future ÉTAPE 5.5 apparaissent dans les documents déjà cités (ex. `PROJECT_STATE.md` § « Prochain objectif », `hardware/profile.py` docstring). **Aucun document de conception dédié à Memory Engine n'a encore été écrit.**
- `etape4_2-conception-technique-corrigee.md` — lu en ciblé : §3 (graphe de dépendances), §4 (Core Types), §6 (ModelDescriptor), §7 (QuantizationDescriptor), **§10 (Memory Engine, lu intégralement et littéralement)**, §11 (Decision Engine — points d'appel à Memory), §12 (DeploymentPlan), §37 (ordre d'implémentation), §38-39 (risques, TBD).
- `etape4_3-correction-coherence.md` — lu intégralement : **§1 (correction `UnknownComponentPolicy`/`UnknownPolicyStatus`) directement pertinente et prioritaire sur la version §10 de ÉTAPE 4.2**, remplace explicitement l'ancienne version.

## 3. État actuel de l'architecture (code réel inspecté)

| Élément | État réel |
|---|---|
| `qwen38_installer/memory/` | Existe comme package (`__init__.py`), **entièrement vide** (0 octet, aucun contenu). |
| `qwen38_installer/registry/hardware_defaults.py` + `.yaml` | **Déjà implémentés** (ÉTAPE 5.2) — `HardwareDefaultsConfig` (Pydantic) charge `runtime_overhead_mib`, `activations_mib`, `safety_margin_percent`, `unknown_widening_multiplier` (TBD, `null`), plus des champs Download/Fallback hors périmètre Memory. Exactement les champs attendus par `MemoryEngine.__init__(config: HardwareDefaultsConfig)` §10. |
| `qwen38_installer/core/errors.py` | `MemoryEngineError` **déjà défini** (ÉTAPE 5.1), avec sa docstring de renommage (`MemoryError` natif protégé). |
| `qwen38_installer/hardware/profile.py` | `HardwareProfile`/`HardwareInterpreted` (`total_vram_available_mib`, `vram_safety_class`) déjà implémentés. **Point d'attention majeur** : la docstring de `VramSafetyClass` affirme explicitement que « VRAM disponible pour inference, overhead, KV cache, activations, marge de sécurité, mémoire modèle... appartiennent à 5.5 (Memory Engine) » — à confronter au contrat littéral (§5, §7 ci-dessous). |
| `qwen38_installer/registry/quantizations/schema.py` | `QuantizationDescriptor.size: SizeInfo` (`value_bytes: Optional[int]`, `confidence: Confidence`) déjà implémenté — c'est la source de `_weights()`. |
| `qwen38_installer/registry/models/schema.py` | `ModelDescriptor` déjà implémenté avec `layers: LayerLayout`, `context: ContextSpec`, `architecture_details: Optional[dict]` — sources de `_kv_cache()`/`_gdn_state()`. |
| `qwen38_installer/compatibility/` | 5.4 clôturée (types + engine), utilisable comme référence de patron architectural pour 5.5. |
| `qwen38_installer/core/deployment_plan.py` | `DeploymentPlan.memory_estimate: Any` — **PLACEHOLDER confirmé**, avec commentaire explicite « sera `MemoryEstimate` (memory/) à partir de l'ÉTAPE 5.5 ». |
| `tests/golden/` | 6 fichiers existants (`test_core_dependency_isolation.py`, `test_hardware_non_responsibility.py`, `test_compatibility_non_responsibility.py`, `test_registry_non_responsibility.py`, `test_quantization_no_price_field.py`, `test_value_with_confidence_unknown.py`). **Aucun `test_memory_non_responsibility.py`.** |

## 4. Contrat existant

Le contrat le plus précis et le plus récent est **ÉTAPE 4.2 §10, tel qu'amendé par ÉTAPE 4.3 §1** (qui remplace explicitement `UnknownComponentPolicy` — la version ÉTAPE 4.2 §10 originale de cette classe est **obsolète**, ne pas s'y référer directement). Extrait décisif :

```python
# memory/engine.py (ÉTAPE 4.2 §10)
class MemoryEngine:
    def __init__(self, config: "HardwareDefaultsConfig"): ...
    def estimate(self, model: ModelDescriptor, quant: QuantizationDescriptor,
                  context_tokens: int, kv_dtype: str, mtp: bool, vision: bool,
                  hardware: HardwareProfile,
                  tensor_parallel_degree: int = 1) -> MemoryEstimate: ...
```

Point capital, confirmé par lecture **littérale** du corps de `estimate()` (§10) : **le paramètre `hardware: HardwareProfile` n'est jamais déréférencé dans le corps de la fonction montré.** Les 7 composants (`weights`, `kv_cache`, `gdn_state`, `vision_tower`, `mtp_head`, `runtime_overhead`, `activations`) sont calculés à partir de `model`/`quant`/`context_tokens`/`kv_dtype`/`mtp`/`vision`/`tensor_parallel_degree`/`self._config` — **jamais** à partir de `hardware`. La comparaison réelle « est-ce que ça tient dans le GPU ? » est faite **ailleurs**, dans `decision/engine.py::_evaluate_memory_constraint` (§11), qui appelle une fonction `hardware_usable_vram(hardware)` **jamais définie nulle part dans le pseudo-code fourni** (ni son module, ni son corps).

C'est exactement le même schéma que `model: ModelDescriptor` dans `CompatibilityEngine.check()` (PREP-5.4-01) : un paramètre présent dans la signature, réellement importé par le code (précédent confirmé : `compatibility/engine.py` importe `ModelDescriptor` pour de vrai), mais peu ou pas déréférencé dans le corps visible.

## 5. Objectif de Memory Engine

Réponses classées explicitement :

1. **Entrée exacte** → **CONTRAT EXISTANT** (§10, citée ci-dessus).
2. **Sortie exacte** → **CONTRAT EXISTANT** : `MemoryEstimate`.
3. **Types existants à consommer** → **CONTRAT EXISTANT** : `ModelDescriptor`, `QuantizationDescriptor`, `HardwareProfile`, `HardwareDefaultsConfig` — tous **déjà implémentés dans le repo réel** (§3 ci-dessus).
4. **Doit-il recevoir `HardwareProfile` ?** → **CONTRAT EXISTANT** (paramètre nommé) — mais **DÉCISION À PRENDRE** sur ce qu'il doit en faire (voir §11 risque R-5.5-1).
5. **Doit-il recevoir `CompatibilityResult` ?** → **DÉDUCTION DIRECTE DU CODE/CONTRAT** : NON. Absent de la signature `estimate()`. Confirmé indépendamment par le pseudo-code Decision Engine §11 : Compatibility et Memory sont appelés **en séquence** par le Decision Engine, jamais chaînés entre eux (déjà établi pour 5.4, §23 de `DESIGN_5.4.2A.md`, reconfirmé ici côté Memory).
6. **Doit-il recevoir `QuantizationDescriptor` ?** → **CONTRAT EXISTANT** : OUI, explicitement (`quant: QuantizationDescriptor`).
7. **Doit-il recevoir `ModelDescriptor` ?** → **CONTRAT EXISTANT** : OUI.
8. **Doit-il lire directement le Registry ?** → **DÉDUCTION DIRECTE DU CODE/CONTRAT** : NON. `model`/`quant` sont déjà des objets résolus passés par l'appelant (Decision Engine) — contrairement à `CompatibilityEngine`, qui fait lui-même le lookup `RuntimeRegistry` (§9), rien de comparable n'apparaît pour `MemoryEngine` (pas de paramètre `registry` au constructeur, seulement `config: HardwareDefaultsConfig`).
9. **Doit-il modifier `DeploymentPlan` ?** → **DÉDUCTION DIRECTE DU CODE** : NON — même principe déjà établi et documenté pour Compatibility (`core/deployment_plan.py` docstring : « ne construisent ni n'appellent » le moteur métier). `DeploymentPlan.memory_estimate` reçoit une valeur déjà calculée par l'appelant.
10. **Qui est responsable du calcul final (fits/ne fits pas) ?** → **CONTRAT EXISTANT (ÉTAPE 4.3 §1)** : le Decision Engine (`_evaluate_memory_constraint`), via `UnknownComponentPolicy.build(...)`. Memory Engine ne fait que rapporter l'incertitude (`total_confidence=UNKNOWN`), jamais un rejet — règle ADR-004 citée textuellement au §10.
11. **« Memory estimate » signifie exactement quoi ?** → **CONTRAT EXISTANT** : une décomposition par composant (`dict[str, ComponentEstimate]`) avec confiance par composant, pas un simple total.
12. **VRAM, RAM, ou les deux ?** → **CONTRAT EXISTANT, mais incomplet** : tous les composants du pseudo-code (`weights`, `kv_cache`, `gdn_state`, `vision_tower`, `mtp_head`, `runtime_overhead`, `activations`) sont implicitement des grandeurs **VRAM** (usage GPU d'inférence) — le mot « RAM » n'apparaît nulle part dans §10. **DÉCISION À PRENDRE / TBD** : la RAM système (CPU) n'est mentionnée dans aucun composant de `MemoryEstimate` — absente du contrat, à confirmer explicitement hors périmètre plutôt que supposée implicitement incluse.
13. **Hypothèses contractuelles** → celles listées explicitement en §39 ÉTAPE 4.2 (Gated DeltaNet non mesuré, marge 10 % `ESTIMATED`, formule tensor-parallel `[TBD]`) — **CONTRAT EXISTANT** en tant que TBD nommés, pas des valeurs à inventer.
14. **Données inconnues** → `gdn_state` toujours `UNKNOWN` par construction dans le pseudo-code (`Confidence.UNKNOWN`, jamais calibré) — **CONTRAT EXISTANT**, littéral.
15. **Représentation de l'incertitude** → **CONTRAT EXISTANT** : `Confidence` par composant + `total_confidence = MIN(confidence des composants)` + `unknown_components: list[str]` + `assumptions: list[str]`.
16. **Comportement si donnée manquante** → **CONTRAT EXISTANT** : ne jamais inventer une valeur, marquer le composant `UNKNOWN`, `total_value_mib=None`, laisser la décision (rejet ou marge élargie) au Decision Engine.
17. **Ce qu'il ne doit explicitement PAS faire** → **CONTRAT EXISTANT (ADR-004, §10 dernier paragraphe)** : ne jamais décider d'un rejet ; ne jamais choisir un candidat ; ne jamais construire ou appliquer `UnknownComponentPolicy` lui-même (cette classe est **définie** dans `memory/types.py` mais **construite et utilisée exclusivement par `decision/engine.py`**, confirmé par ÉTAPE 4.3 §1 — nuance importante : type défini dans le domaine Memory, logique exécutée dans le domaine Decision, même patron que `CompatibilityVerdict`/`core`).

## 6. Entrées

| Paramètre | Type | Statut | Note |
|---|---|---|---|
| `model` | `ModelDescriptor` | CONTRAT EXISTANT | déjà implémenté dans le repo réel |
| `quant` | `QuantizationDescriptor` | CONTRAT EXISTANT | déjà implémenté |
| `context_tokens` | `int` | CONTRAT EXISTANT | — |
| `kv_dtype` | `str` | CONTRAT EXISTANT | pas un enum — même style que `runtime_version_or_commit: str` en 5.4, aucune contrainte de valeurs valides donnée |
| `mtp` | `bool` | CONTRAT EXISTANT | — |
| `vision` | `bool` | CONTRAT EXISTANT | — |
| `hardware` | `HardwareProfile` | CONTRAT EXISTANT (signature), **DÉCISION À PRENDRE (usage réel)** | jamais déréférencé dans le corps montré §10 — voir §4, §11 R-5.5-1 |
| `tensor_parallel_degree` | `int = 1` | CONTRAT EXISTANT | ajouté par la correction ÉTAPE 4.1 P6 ; formule de répartition par GPU **TBD explicite** |
| `config` (constructeur) | `HardwareDefaultsConfig` | CONTRAT EXISTANT, **déjà implémenté dans le repo réel** | `registry/hardware_defaults.py`, aucun travail supplémentaire requis pour ce type |

## 7. Sorties

`MemoryEstimate` (§10, citée intégralement plus haut) — **CONTRAT EXISTANT**. Composée de `ComponentEstimate` (par composant : `value_mib`, `confidence`, `source`, `formula_used`, `reason`). Remarque : ÉTAPE 4.3 §1 **remplace** `UnknownComponentPolicy` (un type auxiliaire, pas la sortie principale) mais ne touche pas la forme de `MemoryEstimate`/`ComponentEstimate` elles-mêmes — ces deux classes restent telles que définies en §10 ÉTAPE 4.2, sans correction ultérieure trouvée.

## 8. Responsabilités

**MEMORY RESPONSIBILITIES** (strictement ce que §10 couvre) :
1. Calculer une estimation VRAM par composant (`weights`, `kv_cache`, `gdn_state`, `vision_tower`, `mtp_head`, `runtime_overhead`, `activations`).
2. Attribuer un niveau `Confidence` par composant, honnêtement (jamais un `CONFIRMED`/`MEASURED` non justifié).
3. Agréger en `total_value_mib`/`total_confidence` selon la règle stricte (`None`/`UNKNOWN` si un composant requis est `UNKNOWN`).
4. Appliquer une marge de sécurité de base (`safety_margin_applied_mib`), lue depuis `HardwareDefaultsConfig`, jamais un littéral.
5. Documenter ses propres hypothèses (`assumptions`).
6. Offrir un point d'extension par composant vers une mesure réelle (`BenchmarkDatabase.get_calibrated`) sans changer l'orchestration.

**NON-MEMORY RESPONSIBILITIES** :

| Sujet | Dans le périmètre de Memory ? | Responsable réel | Preuve |
|---|---|---|---|
| Construire/appliquer `UnknownComponentPolicy` | NON | Decision Engine (`_evaluate_memory_constraint`) | ÉTAPE 4.3 §1, littéral : « Le `Decision Engine` construit désormais la politique via `.build(...)` » |
| Comparer l'estimation à la VRAM disponible (fits/ne fits pas) | NON | Decision Engine | `hardware_usable_vram(hardware)` appelé exclusivement dans `_evaluate_memory_constraint` §11 |
| Rejeter une configuration | NON | Decision Engine | ADR-004, citée textuellement §10 : « le Memory Engine ne décide toujours jamais s'il faut rejeter » |
| Choisir entre candidats / scoring | NON | Decision Engine (`compute_score`) | absent de §10 |
| Compatibilité runtime/version/feature | NON | Compatibility Engine | domaines déjà séparés en 5.4 |
| Lecture directe du Registry | NON (données déjà résolues fournies par l'appelant) | Decision Engine (résout `model`/`quant` avant l'appel) | absence de paramètre registre au constructeur |
| Détection matérielle | NON | Hardware Detector | `hardware: HardwareProfile` reçu déjà construit, jamais recalculé |
| `MarginProximity`/`stability_score_cap` | NON | Decision Engine (`decision/scoring.py`) | §11, module distinct, note explicite : ne pas surcharger `Confidence` |

## 9. Non-responsabilités

(Fusionnées avec §8 ci-dessus, tableau complet.) Point de vigilance supplémentaire, absent du contrat mais implicitement testable : Memory Engine ne doit **jamais** importer `decision.*` (règle absolue §3 : `memory → decision` figure explicitement dans la liste des **dépendances interdites**), ni `compatibility.*` (absent du graphe §3, aucune preuve d'usage), ni `hardware.detector`/`hardware.probes` (même principe que pour Compatibility — le moteur ne doit jamais redétecter le matériel lui-même).

## 10. Dépendances autorisées

D'après le graphe §3 (« `memory ──▶ registry` ») et la liste des dépendances interdites (« `memory → decision` ») :

| Dépendance | ALLOW / FORBIDDEN / **DÉCISION REQUISE** | Justification |
|---|---|---|
| `core.types` (`Confidence`) | ALLOW | déjà le patron établi pour `compatibility.types`/`hardware.profile` |
| `core.errors` (`MemoryEngineError`) | ALLOW | déjà défini dans le repo réel, usage réel à préciser (§14) |
| `registry.models.schema` (`ModelDescriptor`) | ALLOW | conforme au graphe §3, paramètre du contrat |
| `registry.quantizations.schema` (`QuantizationDescriptor`) | ALLOW | idem |
| `registry.hardware_defaults` (`HardwareDefaultsConfig`) | ALLOW | déjà implémenté, constructeur du contrat |
| `hardware.profile` (`HardwareProfile`, schéma pur) | **DÉCISION REQUISE** | absent du graphe §3 (« `memory ──▶ registry` » seul), mais **exigé par la signature littérale de `estimate()`** — contradiction directe, symétrique et inverse de PREP-5.4-01 (voir §11 R-5.5-1) |
| `hardware.detector`/`hardware.probes` | FORBIDDEN | même principe absolu que pour Compatibility (§19 mission 5.4.2A, jamais réouvert) |
| `decision.*` | **STRICTEMENT FORBIDDEN** | dépendance interdite explicite §3 (« `memory → decision` ») |
| `compatibility.*` | FORBIDDEN | absent du graphe, aucune preuve d'usage (`CompatibilityResult` confirmé absent de la signature, §5 point 5) |
| `download`, `runtime_manager`, `benchmark` (sauf `BenchmarkDatabase` en lecture, note §10) | **DÉCISION REQUISE** (benchmark uniquement) | §10 mentionne `BenchmarkDatabase.get_calibrated(...)` comme point d'extension **futur**, pas une dépendance du contrat de base — à confirmer hors périmètre de 5.5.1/5.5.2 initial |

## 11. Placeholders concernés

- `DeploymentPlan.memory_estimate: Any` → **candidat naturel au retypage** en `MemoryEstimate` (mécanisme déjà éprouvé deux fois : `hardware_snapshot` en 5.3, `backend_verdict` en 5.4.3). Confirmé par le commentaire du code réel lui-même (« sera `MemoryEstimate` (memory/) à partir de l'ÉTAPE 5.5 »).
- `DeploymentPlan.explanation: Any` → **NE DOIT PAS être retypé pendant 5.5** — relève de `ExplanationTrace` (diagnostics/, ÉTAPE 5.12), hors périmètre, confirmé explicitement par `core/deployment_plan.py` docstring et par `PROJECT_STATE.md`.
- Aucun autre placeholder `Any` identifié dans `core/deployment_plan.py` en dehors de ces deux-là (le troisième, `backend_verdict`, est déjà retypé depuis 5.4.3).

## 12. Matrice des cas

| # | Cas | Entrée (résumé) | Comportement attendu | Sortie | Confidence/evidence | Erreur ? | Responsable |
|---|---|---|---|---|---|---|---|
| A | Données complètes | tous composants calculables avec confiance ferme | calcul direct, agrégation | `total_confidence` ferme (ex. `ESTIMATED`/`CONFIRMED`), `total_value_mib` défini | par composant | non | Memory Engine |
| B | VRAM inconnue | `hardware.interpreted.total_vram_available_mib` non fiable/absent | **DÉCISION REQUISE** — Memory Engine ne compare jamais à la VRAM (§4/§10), donc ce cas ne le concerne peut-être pas du tout ; à clarifier si `hardware` doit être consulté | selon décision R-5.5-1 | — | non (Memory ne rejette jamais) | Memory Engine (calcul) / Decision Engine (comparaison) |
| C | RAM inconnue | — | **TBD** — la RAM système n'apparaît dans aucun composant du contrat (§5 point 12) ; ce cas n'a peut-être pas d'équivalent dans le périmètre actuel | — | — | — | non déterminé — TBD |
| D | Quantization connue | `quant.size.confidence != UNKNOWN` | `_weights()` calcule normalement | composant `weights` avec confiance ferme | `ESTIMATED`/`MEASURED` selon source | non | Memory Engine |
| E | Quantization inconnue | `quant.size.value_bytes is None`/`confidence == UNKNOWN` | composant `weights` → `UNKNOWN`, propage à `total_confidence` | `total_value_mib=None` | `UNKNOWN` | non | Memory Engine |
| F | Modèle connu | `model.layers`/`context`/`architecture_details` tous renseignés | `_kv_cache()`/`_gdn_state()` calculables selon formule | composants fermes (sauf `gdn_state`, toujours `UNKNOWN` par construction §10) | mixte | non | Memory Engine |
| G | Modèle partiellement connu | `architecture_details` absent (`Optional[dict] = None`) | **DÉCISION REQUISE** : formule dépendante de l'architecture (§6, adaptateur dédié) — comportement si l'adaptateur ne trouve pas les champs attendus non spécifié | probablement `UNKNOWN` pour les composants dépendants | `UNKNOWN` | possible (`MemoryEngineError` ? — TBD, §14) | Memory Engine |
| H | Hardware incomplet | `hardware` avec des champs partiels | dépend entièrement de R-5.5-1 : si `hardware` n'est jamais déréférencé, ce cas est **sans effet** sur `MemoryEngine.estimate()` | inchangé par rapport à un hardware complet | — | non | **TBD selon R-5.5-1** |
| I | Données contradictoires | ex. `vision=True` mais `model.capabilities.vision=False` | **DÉCISION REQUISE** — aucune règle de cohérence croisée `model.capabilities` vs paramètres `mtp`/`vision` n'est donnée par le contrat | non spécifié | — | possible | Memory Engine ou appelant (Decision Engine) — non tranché |
| J | Estimation impossible | plusieurs composants requis `UNKNOWN` simultanément | agrégation `total_confidence=UNKNOWN` unique (pas de distinction « un peu inconnu » vs « beaucoup inconnu » dans le contrat) | `total_value_mib=None` | `UNKNOWN` | non | Memory Engine |
| K | Estimation partiellement possible | `gdn_state` toujours `UNKNOWN` (structurel), reste ferme | même agrégation que J (`gdn_state` étant toujours `UNKNOWN` par construction, **tout appel réel produit `total_confidence=UNKNOWN`** — voir R-5.5-2 (Risques §15, R1), risque P1) | `total_value_mib=None` systématiquement tant que GDN non calibré | `UNKNOWN` | non | Memory Engine |

**Constat majeur issu de cette matrice (cas K)** : d'après le pseudo-code §10 tel qu'il est écrit littéralement, `gdn_state` est **toujours** construit avec `Confidence.UNKNOWN` (`value_mib=None`, aucune condition, aucun calcul, juste un `ComponentEstimate` fixe). Cela signifie que **tant que cette architecture spécifique (Gated DeltaNet) n'est pas calibrée**, absolument **tout appel** à `MemoryEngine.estimate()` pour Qwen3.8-27B produira `total_value_mib=None`/`total_confidence=UNKNOWN` — donc **tout candidat, systématiquement**, tombera dans le cas 2 ou 3 de `_evaluate_memory_constraint` (§11 ÉTAPE 4.3), jamais dans le cas 1 (« mémoire connue et compatible »). Et puisque `unknown_widening_multiplier` est également `null`/TBD dans `hardware_defaults.yaml` (confirmé, §3 ci-dessus), le cas 3 (« `UNKNOWN_POLICY_UNRESOLVED` ») s'applique systématiquement — **`violated=True` toujours**, en mode AUTO comme en mode SAFE. **Conséquence concrète et vérifiée par le code+contrat réels : tant que ces deux TBD (GDN, `unknown_widening_multiplier`) ne sont pas calibrés, aucune configuration Qwen3.8-27B ne peut jamais être retenue par le Decision Engine, quel que soit le GPU.** C'est déjà nommé comme Risque technique n°1 par ÉTAPE 4.2 §38 (« tout le Memory Engine repose sur ADR-004 tant que non résolu »), mais documenté ici avec sa conséquence bloquante précise, pas seulement comme un risque diffus.

## 13. Tests futurs (décrits, non créés)

- **Unit tests** : construction de chaque `ComponentEstimate`/`MemoryEstimate` valide/invalide (Pydantic), calcul `_weights`/`_kv_cache`/`_gdn_state`/`_vision`/`_mtp` isolément, agrégation `total_value_mib`/`total_confidence` (règle MIN), cas `unknowns` non vide, marge de sécurité lue depuis `HardwareDefaultsConfig` (jamais un littéral en dur — test dédié, même patron que pour `hardware_defaults` en 5.2), sérialisation JSON.
- **Golden tests** : `tests/golden/test_memory_non_responsibility.py` (nouveau, même patron AST que `test_compatibility_non_responsibility.py`) — vérifiant : (a) `memory/types.py` ne dépend que de `core.types` ; (b) `memory/engine.py` n'importe jamais `decision.*`/`compatibility.*`/`hardware.detector`/`hardware.probes`/`download`/`runtime_manager` (le statut de `hardware.profile` dépendant de R-5.5-1) ; (c) aucune fonction publique ne suggère `decide`/`select_best`/`download`/`install`/`check_compatibility` (garde-fou de nommage). Extension probable de `test_core_dependency_isolation.py` si/quand `DeploymentPlan.memory_estimate` est retypé (ajout de `"memory.types"` à `ALLOWED_BUSINESS_SCHEMA_MODULES`, `"memory": {"memory.engine"}` à `FORBIDDEN_ENGINE_MODULES_BY_PACKAGE`, retrait de `"memory"` de `FORBIDDEN_TOP_LEVEL_PACKAGES` — exactement le triple mécanisme déjà appliqué pour `compatibility` en 5.4.3B).
- **Dependency isolation** : couvert ci-dessus.
- **Tests d'absence explicite** (demandés par la mission 5.5.0 §9) : absence de logique de décision finale, d'installation, de téléchargement, de benchmark, de détection hardware propre au moteur — même patron de test négatif que `test_hardware_non_responsibility.py`/`test_compatibility_non_responsibility.py`.
- **Intégration éventuelle** : `MemoryEngine.estimate()` appelé avec un `HardwareProfile` réaliste issu du Hardware Simulator (§35 ÉTAPE 4.2, déjà prévu pour 5.6/5.7) — probablement hors périmètre de 5.5 elle-même, à confirmer au design 5.5.2A.

## 14. Décisions requises

| ID | Question | Options | Recommandation | Conséquence | Statut |
|---|---|---|---|---|---|
| R-5.5-1 | `hardware: HardwareProfile` (paramètre de `estimate()`) doit-il être réellement déréférencé par Memory Engine, ou seulement accepté pour la signature ? | (a) Import réel de `hardware.profile` (schéma pur), jamais déréférencé dans le corps actuel (comme `model: ModelDescriptor` en 5.4) — cohérent avec la signature littérale ; (b) import réel ET déréférencé pour un futur usage (ex. lire `gpu_count` pour la répartition tensor-parallel) ; (c) supprimer l'import réel, garder seulement un type non utilisé (rejeté — Pydantic/mypy exigeraient quand même le type) | (a), par symétrie stricte avec le précédent PREP-5.4-01/`ModelDescriptor` : importer réellement `hardware.profile` (ALLOW, schéma pur, jamais `hardware.detector`/`probes`), sans le déréférencer tant qu'aucun pseudo-code ne le justifie | Détermine si `hardware.profile` doit être ajouté à `ALLOWED_BUSINESS_SCHEMA_MODULES`-équivalent pour `memory/` dès 5.5.2 | **DECISION REQUIRED** |
| R-5.5-2 | Le graphe §3 (« `memory ──▶ registry` » seul) omet `hardware` — erreur du résumé de graphe, ou contrainte réelle à respecter (auquel cas `hardware` ne devrait même pas apparaître en type réel, seulement en `TYPE_CHECKING`) ? | (a) le graphe §3 est un résumé incomplet, pas une contrainte stricte (précédent : le même §3 disait aussi `compatibility → hardware` alors que le code réel n'importe jamais `hardware` — erreur documentaire déjà confirmée dans l'autre sens) ; (b) le graphe est correct et `hardware` doit être importé uniquement sous `TYPE_CHECKING` (aucun runtime dependency réel) | (a), car le précédent de 5.4 montre que ce résumé de graphe §3 contient déjà au moins une erreur confirmée (dans le sens inverse) — mais **ceci reste une recommandation, pas une décision tranchée ici** | Directement lié à R-5.5-1 | **DECISION REQUIRED** |
| R-5.5-3 | `hardware_usable_vram(hardware) -> int` (appelée par Decision Engine §11) : où ce helper doit-il être défini ? | (a) fonction pure dans `hardware/profile.py` (dérivée de `HardwareInterpreted.total_vram_available_mib`) ; (b) méthode/fonction de `memory/` ; (c) fonction locale interne à `decision/engine.py` | Aucune ne s'impose du contrat — **hors périmètre strict de 5.5 elle-même** (c'est Decision Engine, 5.6, qui l'appelle), mais impacte directement l'interprétation de la docstring `VramSafetyClass` (§3 ci-dessus, qui prétend que ces calculs « appartiennent à 5.5 ») | Si (b) est retenu, Memory Engine gagnerait une responsabilité supplémentaire non présente dans le pseudo-code littéral §10 — **risque de dérive de périmètre**, à trancher explicitement, pas par défaut | **DECISION REQUIRED**, mais peut être différée à 5.6 sans bloquer 5.5.1/5.5.2 |
| R-5.5-4 | Formule de répartition VRAM en tensor-parallel (`tensor_parallel_degree > 1`) | non définie par le contrat (`per_gpu: bool` par composant, sans formule) | ne pas l'implémenter en 5.5.2 initial — se limiter à `tensor_parallel_degree=1` correctement géré et documenter le TBD explicitement dans le code, comme fait pour `unknown_widening_multiplier` | limite le périmètre réel de la première implémentation | **RESOLVED BY EXISTING CONTRACT** (le TBD lui-même, pas la formule) — le contrat dit explicitement de ne rien graver ici |
| R-5.5-5 | Usage réel de `MemoryEngineError` | (a) réservé aux violations de contrat d'appel (ex. `model.architecture_details` absent alors que l'architecture le requiert), jamais à un résultat `UNKNOWN` normal — même politique que `CompatibilityError` (PREP-5.4-05) ; (b) autre usage | (a), par cohérence directe avec la politique déjà tranchée et documentée pour `CompatibilityError` en 5.4.2B (Décision 8, `DECISIONS_5.4.2A.md`) | Évite de réouvrir un débat déjà tranché pour un cas structurellement identique | **DECISION REQUIRED**, mais faible risque — précédent direct disponible |
| R-5.5-6 | Cohérence croisée `model.capabilities.vision`/`mtp` vs paramètres `vision`/`mtp` de `estimate()` (cas I de la matrice) | (a) Memory Engine fait confiance à l'appelant, aucune validation croisée ; (b) Memory Engine valide et lève `MemoryEngineError` en cas d'incohérence | Aucune preuve contractuelle pour (b) — ne pas l'inventer ; documenter (a) comme comportement par défaut sauf contre-indication | Périmètre de validation d'entrée à figer avant 5.5.2 | **DECISION REQUIRED** |
| R-5.5-7 | RAM système (CPU) — dans le périmètre de `MemoryEstimate` ou totalement hors sujet pour 5.5 ? | (a) hors périmètre total, `MemoryEstimate` ne concerne que la VRAM (déduction du contrat, aucun composant RAM listé) ; (b) prévoir une extension future non documentée | (a) — ne rien ajouter qui ne soit pas dans le contrat §10 | Clarifie le §12 de la mission (« VRAM, RAM, ou les deux ? ») sans ambiguïté résiduelle | **RESOLVED BY EXISTING CONTRACT** (absence = hors périmètre, pas un TBD à combler) |

## 15. Risques

| # | Constat | Catégorie |
|---|---|---|
| R1 | **Blocage fonctionnel systémique** (§12 cas K) : `gdn_state` toujours `UNKNOWN` + `unknown_widening_multiplier` toujours `null` ⟹ aucune configuration Qwen3.8-27B ne peut être retenue tant que ces deux calibrations n'existent pas, quel que soit le hardware. Déjà nommé comme risque diffus par ÉTAPE 4.2 §38-1, mais sa conséquence mécanique exacte (rejet systématique garanti, pas seulement probable) n'était pas quantifiée avant cet audit. | **P1** — n'empêche pas de coder 5.5 (le comportement est même le comportement *correct* et voulu tant que non calibré), mais doit être communiqué clairement pour éviter une surprise produit plus tard |
| R2 | Contradiction §3 (graphe : `memory ──▶ registry` seul) vs signature §10 (`hardware: HardwareProfile` requis) — symétrique et inverse de PREP-5.4-01 déjà rencontré pour Compatibility | **P1** — décision requise avant 5.5.2 (R-5.5-1/R-5.5-2), ne bloque pas 5.5.1 (types purs, sans dépendance hardware) |
| R3 | Docstring de `hardware/profile.py::VramSafetyClass` (écrite en 5.3) affirme que les calculs VRAM « appartiennent à 5.5 » de façon large — pourrait être lue comme une extension de périmètre au-delà du contrat littéral §10 si prise au pied de la lettre | **P2** — à ne pas suivre aveuglément, le contrat §10/§11 reste la source de vérité (Memory calcule les composants, Decision compare à la VRAM) |
| R4 | `hardware_usable_vram()` jamais définie nulle part (module, corps) — appelée uniquement par nom dans le pseudo-code Decision Engine | **P2** — hors périmètre strict de 5.5, mais à garder en tête pour ne pas la coder par erreur dans `memory/` sans décision explicite (R-5.5-3) |
| R5 | Aucun `PREP_5.5.md`/`DESIGN_5.5.md` n'existe — ce rapport 5.5.0 est le tout premier document de préparation pour cette étape, contrairement à 5.4 qui avait `PREP_5.4.md` en amont de `DESIGN_5.4.2A.md` | **P3** — pas un problème en soi, juste un constat ; ce document joue le rôle que jouait `PREP_5.4.md` |
| R6 | `ModelDescriptor.architecture_details` optionnel, sans règle contractuelle sur le comportement de l'adaptateur de formule si absent (§6 mission, cas G de la matrice) | **P2** |
| R7 | `docs/PROJECT_STATE.md` risque de redérive documentaire déjà identifiée trois fois pour 5.4 — à surveiller activement dès 5.5.1, ne pas attendre une clôture 5.5.4 pour la corriger | **P3**, préventif |

**Aucun P0.**

## 16. Proposition de découpage 5.5.x

Le contrat réel (§10 ÉTAPE 4.2 + correction §1 ÉTAPE 4.3) est **suffisamment déterminé pour justifier le même découpage** que celui utilisé avec succès pour 5.4 — aucune raison de forcer une structure différente, adapté légèrement pour refléter les décisions R-5.5-1 à R-5.5-7 identifiées ici :

- **5.5.0** — préparation / audit (ce document).
- **5.5.1** — `memory/types.py` : `ComponentEstimate`, `MemoryEstimate`, `UnknownComponentPolicy`/`UnknownPolicyStatus` (version **ÉTAPE 4.3 §1**, pas la version obsolète §10 ÉTAPE 4.2). Schémas purs, dépendance `core.types` uniquement — même patron que `compatibility/types.py` en 5.4.1. Tests unitaires + premier golden test `test_memory_non_responsibility.py` (partiel, côté types).
- **5.5.2A** — design/décisions du moteur (`memory/engine.py`), tranchant explicitement R-5.5-1, R-5.5-2, R-5.5-5, R-5.5-6 avant tout code — même format que `DECISIONS_5.4.2A.md`.
- **5.5.2B** — implémentation de `MemoryEngine.estimate()` selon les décisions de 5.5.2A. Extension du golden test de dépendance.
- **5.5.3A** — design du retypage `DeploymentPlan.memory_estimate: Any → MemoryEstimate` (même format que `DESIGN_5.4.3A.md`).
- **5.5.3B** — implémentation du retypage + extension de `test_core_dependency_isolation.py` (triple mécanisme déjà éprouvé en 5.4.3B).
- **5.5.4** — clôture documentaire (`HANDOFF_5.5.md` + `PROJECT_STATE.md`), sur le modèle exact de `HANDOFF_5.4.md`, avec statut final des 7 décisions R-5.5-1 à R-5.5-7.

## 17. Verdict

🟡 **READY WITH ISSUES**

Le contrat fonctionnel de Memory Engine est clair et déjà largement préparé côté infrastructure (`HardwareDefaultsConfig`, `MemoryEngineError`, `Confidence` : tous déjà implémentés et réutilisables sans modification). Aucune ambiguïté ne bloque le démarrage de **5.5.1** (types purs). En revanche, **7 décisions doivent être explicitement tranchées avant 5.5.2** (moteur), dont deux structurelles (R-5.5-1/R-5.5-2, dépendance `hardware.profile`) qui déterminent directement le contenu du futur golden test de non-responsabilité — ne pas les trancher silencieusement au moment de coder.

Aucun fichier n'a été modifié, créé ou supprimé dans le repository pendant cette étape 5.5.0. Validation de l'opérateur attendue avant de commencer 5.5.1.
