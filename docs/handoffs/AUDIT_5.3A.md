# AUDIT ÉTAPE 5.3A — HARDWARE DETECTION

## 1. Objet

Audit de clôture de l'ÉTAPE 5.3 (Hardware Detection). Objectif : déterminer
si l'implémentation réelle du repository respecte les contrats ÉTAPE 4.2/4.3
et le périmètre défini pour 5.3, sans corriger quoi que ce soit. Aucun
fichier de code, de test, `pyproject.toml` ou `install.sh` n'a été modifié
pendant cet audit — seul `docs/handoffs/AUDIT_5.3A.md` a été créé.

**Note de contexte (à traiter comme une observation factuelle, pas un
problème de code) :** la consigne d'audit affirmait que
`docs/handoffs/HANDOFF_5.3.md` « n'existe pas actuellement ». C'est inexact
pour la livraison réellement auditée : ce fichier existe (396 lignes) et fait
partie du commit `3c1b6e4` (« feat(hardware): implement hardware
detection »). Il a été traité comme un document de contexte supplémentaire
(source 6, voir §4), pas comme une référence architecturale de rang égal à
4.2/4.3, conformément à la hiérarchie de sources demandée. Son contenu est
cité ponctuellement ci-dessous car il documente lui-même plusieurs des
points TBD identifiés indépendamment par cet audit.

## 2. Repository audité

Le repository n'a pas été fourni comme accès Git distant (pas de réseau
disponible dans cet environnement d'audit — voir §5). Il a été reconstitué
localement à partir du bundle Git fourni en pièce jointe
(`etape5_3-hardware-detection.bundle`, vérifié valide par
`git bundle verify`, historique complet) et cloné dans un espace de travail
isolé. `etape5_3-hardware-detection.patch` (diff `docs/PROJECT_STATE.md`
5.2→5.3 + le même contenu que le bundle) a été utilisé en confirmation
croisée, pas comme source primaire — le bundle est la source de vérité Git
retenue.

```
$ git bundle verify etape5_3-hardware-detection.bundle
... is okay
The bundle contains this ref:
3c1b6e4e35fcf8e592f856d16615fe12b399a4eb refs/heads/main
The bundle records a complete history.
```

Remarque : le bundle ne contient que 2 commits (`ed77524` « feat(registry):
establish verified 5.2 baseline » et `3c1b6e4` « feat(hardware): implement
hardware detection »), pas l'historique complet 5.0→5.1→5.1A. Ceci est
cohérent avec un export ciblé pour cet audit (baseline 5.2 + delta 5.3), pas
une anomalie du dépôt réel — mais signifie que cet audit n'a pas pu
inspecter l'historique de commit antérieur à 5.2 directement ; PROJECT_STATE
et les HANDOFFs fournis ont servi de source pour cet historique.

`git remote -v` : `origin` pointe vers le fichier bundle local (artefact de
la reconstruction pour cet audit) — aucun remote GitHub réel n'a été
contacté (pas d'accès réseau, voir §5).

## 3. Commit 5.3 audité

```
$ git log --oneline --decorate --max-count=10
3c1b6e4 (HEAD -> main, origin/main) feat(hardware): implement hardware detection
ed77524 feat(registry): establish verified 5.2 baseline
```

- Commit 5.2 (baseline) : `ed77524`
- Commit 5.3 (audité) : `3c1b6e4e35fcf8e592f856d16615fe12b399a4eb`
- `git status` sur le checkout : working tree propre, `up to date with
  'origin/main'` avant la création du fichier d'audit.

`git show --stat --oneline HEAD` (résumé) — 19 fichiers modifiés,
2831 insertions / 144 suppressions :

```
docs/PROJECT_STATE.md                              | 165 +++++---
docs/handoffs/HANDOFF_5.3.md                       | 396 +++++++++++++++++++
qwen38_installer/core/deployment_plan.py           |  77 ++--
qwen38_installer/hardware/__init__.py              |  36 ++
qwen38_installer/hardware/detector.py              | 222 +++++++++++
qwen38_installer/hardware/probes.py                | 430 +++++++++++++++++++++
qwen38_installer/hardware/profile.py               | 184 +++++++++
qwen38_installer/registry/quantizations/schema.py  |  37 +-
tests/golden/test_core_dependency_isolation.py     |  89 ++++-
tests/golden/test_hardware_non_responsibility.py   | 122 ++++++
tests/golden/test_registry_non_responsibility.py   |  72 +++-
tests/integration/hardware/__init__.py             |   0
tests/integration/hardware/test_detection_pipeline.py | 127 ++++++
tests/unit/hardware/__init__.py                    |   0
tests/unit/hardware/test_detector.py               | 267 +++++++++++++
tests/unit/hardware/test_probes.py                 | 327 ++++++++++++++++
tests/unit/hardware/test_profile.py                | 328 ++++++++++++++++
tests/unit/registry/test_quantization_registry.py  |  25 +-
tests/unit/test_deployment_plan.py                 |  71 +++-
```

Ce diff couvre exactement le périmètre annoncé par PROJECT_STATE (5.3 =
`hardware/probes.py`, `hardware/detector.py`, `hardware/profile.py`, plus les
deux retypages `Any` prévus). Aucun fichier hors périmètre
(`compatibility/`, `memory/`, `decision/`, `fallback/`, `download/`,
`runtime_manager/`, `install.sh`) n'apparaît dans le diff — vérifié
positivement (§10 et §13).

## 4. Documents de référence

1. `etape4_2-conception-technique-corrigee.md` — référence architecturale primaire.
2. `etape4_3-correction-coherence.md` — référence architecturale primaire (corrections).
3. `docs/PROJECT_STATE.md` (version fournie en amont, 5.2 ; comparée à la
   version 5.3 présente dans le commit audité).
4. `docs/handoffs/HANDOFF_5.2.md` — notamment la section « Instructions
   précises pour 5.3 ».
5. `docs/handoffs/ARCHITECTURE_DECISION_5.1A.md` — OPTION C, règle de
   dépendance schémas/moteurs.
6. `docs/handoffs/HANDOFF_5.3.md` (présent dans le commit audité — voir note
   de contexte §1) — utilisé uniquement comme document de contexte
   secondaire, jamais comme source d'exigence contractuelle.

## 5. Résultats des tests

**`pytest`, `ruff`, `mypy` : NOT AVAILABLE dans cet environnement d'audit.**

Raison : l'environnement d'audit n'a pas d'accès réseau sortant (confirmé :
`pip install pydantic pytest ruff mypy` échoue avec « Could not find a
version that satisfies the requirement », aucun miroir local configuré) et
aucun de ces outils, ni `pydantic`, ni `PyYAML`-dépendant du projet, n'est
préinstallé dans le conteneur d'audit (`pydantic` absent : `ModuleNotFoundError`).
Consigne §17/§26 appliquée à la lettre : ne pas installer/modifier le projet
pour obtenir des tests verts — documenté comme NOT AVAILABLE plutôt que
contourné.

Ceci diffère de l'environnement de développement original tel que décrit par
`HANDOFF_5.3.md` §15 (qui rapporte `pytest -q` → 208/208 passés, `ruff
check .` → 0 erreur, `ruff format --check .` → 0 écart, `mypy` → 0 erreur sur
43 fichiers, dans un sandbox avec réseau). Cet audit n'a **pas** pu
réexécuter ces commandes pour les vérifier indépendamment ; le contenu de
`HANDOFF_5.3.md` §15/§16 est donc rapporté ici comme déclaration non
revérifiée, pas comme un résultat de cet audit.

**Ce qui a été fait à la place : revue statique exhaustive** du code source
(`hardware/profile.py`, `hardware/probes.py`, `hardware/detector.py`,
`hardware/__init__.py`, `core/deployment_plan.py`,
`registry/quantizations/schema.py`) et des fichiers de tests associés,
lecture complète des noms de tests et de leurs assertions clés (voir §18 de
la consigne d'origine, couvert en §10 ci-dessous), et vérification manuelle
des règles de dépendance par lecture des imports (recoupée avec les tests
golden eux-mêmes, qui font la même vérification par `ast.parse` — donc
l'outillage golden est fiable indépendamment de l'exécution réelle de
`pytest`).

## 6. Audit GPU absent / non détectable

Chemin complet tracé : `probe_nvidia_smi()` (probes.py) → `NvidiaSmiProbeResult`
→ `HardwareDetector.detect()` (detector.py) → `HardwareRaw.gpus` /
`HardwareInterpreted`.

**Au niveau probe (`probes.py`)**, la distinction est explicite et complète :
`NvidiaSmiStatus` a 6 valeurs (`OK`, `NOT_FOUND`, `COMMAND_FAILED`,
`TIMEOUT`, `EMPTY_OUTPUT`, `MALFORMED_OUTPUT`). `NOT_FOUND` (binaire absent)
est structurellement distinct de `OK` — testé explicitement
(`test_nvidia_smi_not_found_is_distinct_from_zero_gpus`, ÉTAPE 5.3 §11 citée
dans le test).

**Au niveau detector (`detector.py::HardwareDetector.detect`)**, le
traitement diverge en deux groupes :
- `OK` → `gpus = gpu_probe_result.gpus` (liste réelle, non vide en pratique
  — voir ci-dessous).
- `NOT_FOUND` → `gpus = []`, traité comme « environnement sans GPU NVIDIA »,
  **pas une erreur**.
- Tout autre statut (`COMMAND_FAILED`, `TIMEOUT`, `EMPTY_OUTPUT`,
  `MALFORMED_OUTPUT`) → lève `HardwareError("HARDWARE_GPU_DETECTION_FAILED")`,
  ne produit **aucun** `HardwareProfile`.

**Au niveau du schéma final (`HardwareProfile`/`HardwareRaw`)**, aucun champ
ne conserve la distinction entre « `NOT_FOUND` » et un hypothétique « `OK`
avec 0 GPU » : les deux produiraient `gpus == []` de façon indiscernable.
En pratique, ce second cas n'est pas atteignable via le vrai
`probe_nvidia_smi()` : une sortie stdout vide avec code de retour 0 est
interceptée en amont et renvoie `EMPTY_OUTPUT` (qui lève une erreur), jamais
`OK`. Le test `test_gpu_absent_ok_status_empty_list_is_also_valid`
(`test_detector.py`) construit ce cas artificiellement en mockant
directement `NvidiaSmiProbeResult(status=OK, gpus=[])` — un état que le vrai
parseur CSV ne peut pas produire, mais que le Detector accepterait sans
distinction du cas `NOT_FOUND` si l'invariant du parseur venait à changer.

**Interprétation** : la distinction « GPU absent » vs « GPU non détectable »
existe donc à deux niveaux différents avec deux sémantiques différentes :
1. « échec de détection technique » (`COMMAND_FAILED`/`TIMEOUT`/
   `MALFORMED_OUTPUT`/`EMPTY_OUTPUT`) est bien distingué et **jamais**
   silencieusement résolu à une liste vide — il lève `HardwareError`. C'est
   le sens le plus strict de « GPU non détectable » et il est correctement
   traité comme un échec, pas comme une absence.
2. « `nvidia-smi` absent du PATH » (`NOT_FOUND`) est une politique
   délibérée assimilant ce cas à « pas de GPU NVIDIA » — documentée comme
   telle dans le code et dans `HANDOFF_5.3.md` §18 (« nvidia-smi absent
   (NOT_FOUND) → gpus=[], pas une erreur »). C'est un choix défendable pour
   la cible RunPod (§1 ÉTAPE 4.2 : Linux/RunPod uniquement — un pod
   réellement CPU-only n'a typiquement aucun pilote NVIDIA installé, donc
   `NOT_FOUND` et « pas de GPU physique » coïncident en pratique sur cette
   cible). Il reste néanmoins une hypothèse : un système avec GPU NVIDIA
   physiquement présent mais pilote/`nvidia-smi` non installé produirait le
   même résultat (`gpus=[]`) qu'un système réellement sans GPU — ces deux
   situations réelles distinctes convergent vers la même sortie observable.

## 7. Audit UNKNOWN

Vérifié champ par champ sur `hardware/profile.py`, `hardware/probes.py`,
`hardware/detector.py` :

- **GPU (champs optionnels de `GpuRaw`)** : `cuda_runtime_version`,
  `compute_capability`, `pcie_generation`, `pcie_lane_width`,
  `nvlink_present` → `None` si absent/non rapporté, jamais `0`/`False`
  inventé. `_parse_optional_int`/`_parse_optional_str` retournent `None`
  explicitement sur `\"[N/A]\"`/vide/non parsable.
- **Champs requis de `GpuRaw`** (`index`, `vram_total_mib`, `vram_free_mib`,
  `model_name`, `driver_version`) : `_parse_required_int` retourne `None` en
  cas d'échec, ce qui fait échouer **la ligne entière**
  (`_parse_nvidia_smi_csv_line` retourne `None`), remontée en
  `MALFORMED_OUTPUT` → `HardwareError`. Aucune valeur `0`/chaîne vide
  substituée pour un champ requis.
- **Architecture (`GpuArchitectureFamily`)** : `UNKNOWN` explicite si aucune
  correspondance dans la table de hints, ou si plusieurs GPU hétérogènes
  rapportent des architectures différentes (`len(architectures) != 1` →
  `UNKNOWN`, jamais une architecture arbitrairement choisie).
- **VRAM** : `total_vram_available_mib` est une somme réelle de valeurs
  observées (`vram_free_mib`), `0` uniquement si `gpu_count == 0` (cas
  légitime, pas une valeur inventée en présence de GPU).
- **CPU/RAM** : `probe_cpu()`/`probe_ram()` lèvent `HardwareError` si
  `/proc/cpuinfo`/`/proc/meminfo` absent ou sans champs exploitables — aucun
  `0`/valeur par défaut retournée silencieusement pour ces champs requis.
- **Stockage** : un point de montage absent est omis du résultat (liste plus
  courte), jamais représenté par une entrée `StorageMount` avec des valeurs
  inventées.
- **Compute capability** : `Optional[str]`, `None` si absent — cohérent avec
  le contrat (« ex. "8.6" — None si non détectable », ÉTAPE 4.2 §5).

Aucune violation de la règle UNKNOWN ≠ valeur arbitraire détectée.

## 8. Audit VramSafetyClass

Constantes trouvées dans `hardware/detector.py` :

```python
_VRAM_SAFETY_TIGHT_MAX_MIB = 16 * 1024      # 16 GiB
_VRAM_SAFETY_STANDARD_MAX_MIB = 48 * 1024   # 48 GiB
```

Recherche exhaustive (`grep -i`) de `VramSafetyClass`/`TIGHT`/`STANDARD`/
`GENEROUS`/`vram_safety` dans `etape4_2-conception-technique-corrigee.md` et
`etape4_3-correction-coherence.md` : les seules occurrences sont la
définition de l'énumération elle-même (3 valeurs `str, Enum`, ÉTAPE 4.2 §5)
avec l'annotation « classification informative, non utilisée par Decision
Engine » — **aucun seuil numérique n'apparaît nulle part** dans 4.2 ou 4.3.
`HANDOFF_5.2.md` et `ARCHITECTURE_DECISION_5.1A.md` ne mentionnent pas non
plus de seuils. `PROJECT_STATE.md` (version 5.2 fournie) ne liste pas ces
seuils dans sa section TBD — logique, puisque `hardware/` n'existait pas
encore à cette étape.

`registry/hardware_defaults.yaml` — désigné par PROJECT_STATE comme
« source unique des constantes de configuration » (ÉTAPE 4.3 §4/§7-A) et
utilisé pour d'autres constantes structurellement comparables (ex.
`unknown_widening_multiplier`, `download_max_retries` = `null`, TBD
explicite) — **ne contient aucune entrée pour les seuils VRAM**. Les deux
constantes sont des variables privées de module dans `detector.py`, non
exposées via le Registry.

`HANDOFF_5.3.md` §19/§20 (document de contexte, non contractuel) reconnaît
lui-même ces seuils comme « TBD grossier, non validé contre un usage réel »
et les liste explicitement dans sa propre section TBD — cohérent avec le
constat de cet audit.

## 9. Audit GPU → Architecture

Table `_GPU_MODEL_ARCHITECTURE_HINTS` (detector.py) : 16 entrées,
correspondance par sous-chaîne insensible à la casse sur `model_name`
(chaîne brute `nvidia-smi`), couvrant Hopper (H100/H200/H800), Blackwell
(B100/B200/RTX 50), Ada (RTX 40/L40/L4), Ampere (A100/A6000/A5000/A40/A30/
A10/RTX 30). Toute correspondance absente → `GpuArchitectureFamily.UNKNOWN`
(jamais une famille devinée par proximité ou heuristique implicite).

- Table explicitement documentée comme non exhaustive dans le code
  (« Table volontairement limitée aux modèles RunPod les plus courants ; ne
  PAS être traitée comme exhaustive ») et dans `HANDOFF_5.3.md` §18/§19/§20.
- Le contrat ÉTAPE 4.2 §5 définit l'énumération `GpuArchitectureFamily`
  (5 valeurs) mais ne fournit **aucune** table de correspondance
  modèle→famille et n'exige nulle part l'exhaustivité de cette table.
- Le mapping est codé en dur dans `hardware/detector.py` (le moteur), pas
  dans le Registry. Le contrat ne tranche pas explicitement cette question
  (le Registry, ÉTAPE 4.2 §2/§6-8, décrit `ModelDescriptor`/
  `QuantizationDescriptor`/`RuntimeDescriptor`, pas de descripteur GPU) —
  aucune obligation contractuelle de placer ce mapping en Registry n'a été
  trouvée.
- **Non bloquant pour 5.3** : `GpuArchitectureFamily.UNKNOWN` est un état de
  premher ordre du contrat, pas une erreur — un GPU non reconnu produit un
  résultat valide et explicite, pas un plantage ni une valeur fausse.

## 10. Audit des responsabilités 5.3

Recherche de logique de décision/mémoire/téléchargement/fallback/benchmark
dans `hardware/*.py` : aucune trouvée. Le pipeline s'arrête strictement à
`probe → raw → interpret → HardwareProfile`. `HardwareInterpreted` ne
contient que des champs déjà présents dans le contrat ÉTAPE 4.2 §5
(architecture, fp8/nvfp4, gpu_count, homogénéité, VRAM totale informative,
classe VRAM informative) — aucun champ métier supplémentaire ajouté (pas de
`recommended_quantization`, pas de `estimated_memory_required`, etc.).

Vérifié structurellement (pas seulement par lecture) par
`tests/golden/test_hardware_non_responsibility.py`, qui interdit par analyse
AST tout import de `registry`, `compatibility`, `memory`, `decision`,
`fallback`, `download`, `storage`, `runtime_manager`,
`configuration`/`validation`/`benchmark`/`diagnostics`/`profiles`/`logging`/
`security`/`cli` depuis `hardware/` — confirmé par lecture directe des
imports de `profile.py`/`probes.py`/`detector.py`/`__init__.py` : aucun de
ces paquets n'y apparaît. `hardware/__init__.py` interdit également, par
convention de nommage, toute fonction exposée contenant
`decide`/`decision`/`download`/`install`/`compute_memory`.

## 11. Audit DeploymentPlan

`DeploymentPlan.hardware_snapshot` : retypé `Any` → `HardwareProfile`,
important exclusivement `qwen38_installer.hardware.profile.HardwareProfile`
(schéma pur) — confirmé par lecture de `core/deployment_plan.py` ligne 47 et
124.

Les trois autres placeholders restent `Any`, non retypés prématurément,
conformément à ARCHITECTURE_DECISION_5.1A.md §13 :
- `PlanDecision.backend_verdict` — toujours `Any` (attend `compatibility/`,
  5.4).
- `DeploymentPlan.memory_estimate` — toujours `Any` (attend `memory/`, 5.5).
- `DeploymentPlan.explanation` — toujours `Any` (attend `diagnostics/`,
  5.12).

Aucun autre champ n'a été retypé ou ajouté. La question « `DeploymentPlan`
frozen ou non » reste explicitement non tranchée (docstring du module +
PROJECT_STATE) — cohérent, non résolu prématurément.

## 12. Audit QuantizationDescriptor

`QuantizationDescriptor.gpu_architecture_required` : retypé `Any` →
`GpuArchitectureFamily | None`, en important exclusivement
`qwen38_installer.hardware.profile.GpuArchitectureFamily`. Vérifié qu'aucun
import de `hardware.probes` ni `hardware.detector` n'apparaît dans
`registry/quantizations/schema.py` (import unique :
`from qwen38_installer.hardware.profile import GpuArchitectureFamily`).
`None` documenté explicitement comme « aucune contrainte déclarée », pas
« toute architecture acceptée » implicite — cohérent avec la règle UNKNOWN
(§7 ci-dessus).

## 13. Audit dépendances

| Sens | Statut | Preuve |
|---|---|---|
| `core` → `hardware.profile` | AUTORISÉ, confirmé utilisé | `core/deployment_plan.py` importe `hardware.profile.HardwareProfile` uniquement |
| `core` → `hardware.probes` | INTERDIT, absent | aucune occurrence ; vérifié par `test_core_dependency_isolation.py::test_core_never_imports_business_engine_modules` |
| `core` → `hardware.detector` | INTERDIT, absent | idem |
| `registry` → `hardware.probes` | INTERDIT, absent | aucune occurrence dans `registry/quantizations/schema.py` ni ailleurs dans `registry/` |
| `registry` → `hardware.detector` | INTERDIT, absent | idem |
| `hardware.profile` → tout le reste du projet | INTERDIT, absent | `hardware/profile.py` n'importe aucun module `qwen38_installer.*` (stdlib + Pydantic uniquement) ; vérifié par `test_hardware_non_responsibility.py::test_hardware_profile_module_is_a_pure_schema` |
| `hardware.detector`/`hardware.probes` → `hardware.profile` | AUTORISÉ, utilisé | seule direction interne au sous-package |

Les deux tests golden réécrits (`test_core_dependency_isolation.py`,
`test_registry_non_responsibility.py`) utilisent une **liste blanche
explicite** (`ALLOWED_BUSINESS_SCHEMA_MODULES = {"hardware.profile"}`) plutôt
qu'une règle générique « tout `*/profile.py` est autorisé » — conforme à
l'instruction précise de `HANDOFF_5.2.md` (point 3) et à la mise en garde de
`ARCHITECTURE_DECISION_5.1A.md` §15 point 1 contre le risque de dérive.

## 14. Audit sécurité

`hardware/probes.py`, seul point d'appel `subprocess` du module :
- `shell=True` : absent (recherche exhaustive, seule mention est dans un
  commentaire justificatif).
- Commandes : `argv` explicite en liste (`[nvidia_smi_path, "--query-gpu=...",
  "--format=csv,noheader,nounits"]` et `[nvidia_smi_path, "topo", "-m"]`),
  jamais de chaîne concaténée.
- Timeout : présent sur les deux appels (`DEFAULT_NVIDIA_SMI_TIMEOUT_S =
  10.0`, paramétrable), `subprocess.TimeoutExpired` capturé explicitement.
- Entrée non fiable : `nvidia_smi_path` a une valeur par défaut fixe
  (`"nvidia-smi"`) et n'est jamais construit depuis une donnée Registry, une
  URL, ou une entrée utilisateur — seul un appelant du code (pas un
  fichier de données) peut le surcharger via le constructeur de
  `HardwareDetector`.
- `# noqa: S603` documenté avec justification en commentaire adjacent (argv
  fixe, jamais shell=True) plutôt qu'un silence non expliqué.

Aucune violation trouvée.

## 15. Audit déterminisme

- `probe_nvidia_smi()` trie les GPU par `index` croissant avant retour
  (`gpus.sort(key=lambda g: g.index)`), indépendamment de l'ordre retourné
  par le driver — testé (`test_multi_gpu_result_sorted_by_index`,
  `test_multi_gpu_result_is_deterministic_across_calls`).
- `probe_storage()` itère sur `DEFAULT_STORAGE_MOUNT_POINTS`, un tuple figé
  à l'écriture du code (`("/", "/workspace")`) — ordre stable.
- Aucune collection non ordonnée (`set`, dict sans tri) n'est sérialisée
  directement dans un champ de liste du profil : `architectures`/
  `model_names` (dans `_interpret`) sont des `set` intermédiaires utilisés
  uniquement pour un test de cardinalité (`len(...) == 1`), jamais
  itérés/sérialisés dans un ordre non déterministe.
- `detected_at` (horodatage `datetime.now(UTC).isoformat()`) est la seule
  source de non-déterminisme du profil complet — attendue et non
  problématique (un timestamp d'exécution est nécessairement variable).

## 16. Problèmes classifiés

### AUDIT-5.3A-01 — Seuils `VramSafetyClass` non documentés dans les
sources de référence, et non centralisés dans `hardware_defaults.yaml`

- **Catégorie** : P2 — décision provisoire.
- **Preuve** : `_VRAM_SAFETY_TIGHT_MAX_MIB = 16 * 1024`,
  `_VRAM_SAFETY_STANDARD_MAX_MIB = 48 * 1024` (`hardware/detector.py`),
  absents de toute occurrence numérique dans 4.2/4.3, absents de
  `registry/hardware_defaults.yaml`.
- **Source** : ÉTAPE 4.2 §5 (énumération sans seuils) ; PROJECT_STATE
  (mécanisme `hardware_defaults.yaml` comme source unique de constantes,
  établi pour un besoin structurellement similaire — constantes numériques
  non spécifiées par le contrat).
- **Fichier** : `qwen38_installer/hardware/detector.py`.
- **Conséquence** : `VramSafetyClass` étant explicitement « informative, non
  utilisée par Decision Engine » (contrat), l'impact fonctionnel actuel est
  nul — aucune décision d'installation n'en dépend. Le risque est
  seulement une valeur affichée en diagnostic/CLI qui pourrait sembler plus
  autoritaire qu'elle ne l'est, et une incohérence de convention avec les
  autres constantes TBD du projet (qui vivent toutes dans
  `hardware_defaults.yaml` avec `null` explicite quand non calibrées,
  plutôt que comme constantes Python privées avec une valeur choisie).
- **Recommandation** (pour une éventuelle 5.3B, non exécutée ici) :
  envisager de déplacer ces deux seuils vers
  `registry/hardware_defaults.yaml` (potentiellement `null`/TBD comme
  `unknown_widening_multiplier`), pour cohérence avec le principe déjà
  établi « pas de constante métier codée en dur quand un TBD numérique est
  en jeu ». Ne pas changer les valeurs elles-mêmes sans nouvelle
  justification documentée.

### AUDIT-5.3A-02 — Convergence observable entre « `nvidia-smi` absent » et
« GPU physiquement absent »

- **Catégorie** : P3 — amélioration future (pas P1/P0 : voir §17 Q1, le
  contrat n'exige pas la distinction).
- **Preuve** : `HardwareDetector.detect()`, branche `NvidiaSmiStatus.NOT_FOUND`
  → `gpus = []`, identique en sortie à un `gpus=[]` provenant d'un autre
  statut `OK` hypothétique (non atteignable via le vrai parseur, voir §6).
- **Source** : aucune exigence contractuelle contraire trouvée dans 4.2/4.3.
- **Fichier** : `qwen38_installer/hardware/detector.py`, fonction `detect()`.
- **Conséquence** : sur la cible RunPod (§1, seule cible supportée), un pod
  réellement sans GPU n'a normalement pas de pilote NVIDIA — donc la
  convergence pratique est faible. Reste un angle mort théorique : un GPU
  physiquement présent mais avec pilote/`nvidia-smi` non installé serait
  rapporté de façon indiscernable d'un système réellement sans GPU, ce qui
  pourrait gêner un diagnostic futur (« pourquoi mon GPU n'est pas détecté »)
  sans qu'aucune information n'indique qu'il faut vérifier le pilote plutôt
  que le matériel.
- **Recommandation** : n'est pas un défaut de 5.3 au sens du contrat actuel
  (qui ne définit pas de champ pour porter cette information) ; à
  documenter comme limite connue plutôt qu'à corriger dans l'immédiat.
  Non bloquant.

### AUDIT-5.3A-03 — Table `_GPU_MODEL_ARCHITECTURE_HINTS` non exhaustive

- **Catégorie** : P4 — aucun problème (comportement conforme).
- **Preuve** : 16 entrées, `UNKNOWN` en repli explicite.
- **Source** : ÉTAPE 4.2 §5 ne définit ni ne requiert de table exhaustive.
- **Conséquence** : aucune — `UNKNOWN` est un état de premier ordre valide
  du contrat, pas une dégradation silencieuse.

### AUDIT-5.3A-04 — Champs `cuda_runtime_version`/`nvlink_present`
systématiquement `None` en 5.3

- **Catégorie** : P4 — aucun problème (comportement conforme, documenté
  comme TBD légitime, cohérent avec ÉTAPE 4.2 §5 qui type ces deux champs
  `Optional`).

## 17. Réponses aux questions principales

**QUESTION 1** — La distinction GPU absent / GPU non détectable est-elle
obligatoire ?
Réponse : **AMBIGU**. Le contrat 4.2/4.3 ne mentionne cette distinction nulle
part et ne prévoit aucun champ de schéma pour la porter (`HardwareRaw.gpus:
list[GpuRaw]`, sans champ de statut). L'implémentation distingue en réalité
deux niveaux — « échec technique de détection » (toujours signalé comme
`HardwareError`, jamais silencieusement absorbé) et « `nvidia-smi` absent »
(assimilé par politique documentée à « pas de GPU NVIDIA », cohérent avec la
cible RunPod mais avec un angle mort théorique — AUDIT-5.3A-02). Rien dans
4.2/4.3 n'impose ni n'interdit ce choix.

**QUESTION 2** — Les seuils VramSafetyClass sont-ils définis par le
contrat ?
Réponse : **TBD**. Seule l'énumération à 3 valeurs est définie ; aucun seuil
numérique n'apparaît dans 4.2, 4.3, HANDOFF_5.2, PROJECT_STATE, ou
ARCHITECTURE_DECISION_5.1A.

**QUESTION 3** — Les seuils actuels peuvent-ils rester ?
Réponse : **PROVISOIRE**. Le champ est explicitement informatif et non
utilisé par le Decision Engine — les valeurs actuelles (16 GiB / 48 GiB)
n'ont aucun impact fonctionnel bloquant, mais ne sont pas centralisées dans
`hardware_defaults.yaml` comme le sont les autres constantes TBD du projet
(AUDIT-5.3A-01).

**QUESTION 4** — Le mapping GPU → architecture est-il bloquant ?
Réponse : **NON**. Repli explicite sur `UNKNOWN`, non exhaustivité assumée
et documentée, aucune exigence contractuelle d'exhaustivité.

**QUESTION 5** — 5.3 respecte-t-elle son périmètre ?
Réponse : **OUI**. Aucune logique de choix de modèle/quantization/runtime,
calcul mémoire, décision, fallback, téléchargement, installation, benchmark
trouvée dans `hardware/`. Vérifié par lecture directe et par le test golden
dédié (`test_hardware_non_responsibility.py`).

**QUESTION 6** — Existe-t-il un P0 ?
Réponse : **NON**. Aucun blocage architectural identifié.

## 18. Conclusion

L'implémentation de l'ÉTAPE 5.3 correspond fidèlement au contrat ÉTAPE 4.2
§5 (schémas `GpuRaw`/`HardwareRaw`/`StorageMount`/`GpuArchitectureFamily`/
`VramSafetyClass`/`HardwareInterpreted`/`HardwareProfile` repris champ pour
champ) et respecte les deux retypages `Any` prévus
(`DeploymentPlan.hardware_snapshot`, `QuantizationDescriptor.
gpu_architecture_required`) sans en retyper prématurément d'autres. Les
règles de dépendance issues d'ARCHITECTURE_DECISION_5.1A (OPTION C) sont
respectées dans les deux sens (`core`/`registry` → schéma autorisé, moteur
interdit) et vérifiées structurellement par des tests golden dédiés basés
sur l'analyse AST, pas seulement une convention documentaire. La sécurité
`subprocess` (pas de `shell=True`, argv fixe, timeout systématique) est
conforme. La règle UNKNOWN ≠ valeur arbitraire est respectée sur tous les
champs vérifiés. Le déterminisme (tri par index GPU, ordre fixe des points
de montage) est assuré et testé.

Les deux points identifiés en amont de cet audit (Point A : absence vs non
détectable ; Point B : seuils VramSafetyClass) ne constituent ni l'un ni
l'autre une violation démontrable d'un contrat explicite : le premier est
une zone grise que 4.2/4.3 ne tranche pas (le schéma ne prévoit pas de champ
pour cette distinction) ; le second est un TBD numérique légitime sur un
champ explicitement non décisionnel, dont la seule réserve est une
incohérence de convention (constante codée en dur plutôt que centralisée
dans `hardware_defaults.yaml`) plutôt qu'une valeur fonctionnellement
incorrecte.

**Limite de cet audit à noter explicitement** : `pytest`/`ruff`/`mypy` n'ont
pas pu être exécutés dans cet environnement (pas d'accès réseau pour
installer les dépendances). La conclusion ci-dessus repose sur une revue
statique complète du code et des tests, recoupée avec les résultats
déclarés (non revérifiés) par `HANDOFF_5.3.md` §15/§16 (208/208 tests,
0 erreur ruff/mypy). Une réexécution réelle de la suite de tests dans un
environnement avec accès réseau reste recommandée avant toute clôture
formelle si cela n'a pas déjà été fait de façon indépendante.

## 19. Recommandation pour clôturer 5.3

Clôture possible **avec réserve documentée** (pas de P0, pas de P1) :
- Réserve 1 : centraliser ou justifier explicitement les seuils
  `VramSafetyClass` dans `hardware_defaults.yaml` (AUDIT-5.3A-01) — non
  bloquant, à traiter en 5.3B si jugé utile.
- Réserve 2 : documenter (pas nécessairement corriger) la convergence
  `NOT_FOUND` / « pas de GPU » comme limite connue (AUDIT-5.3A-02) — déjà
  en germe dans les docstrings du code, pourrait être explicité dans un
  HANDOFF ou un futur module Diagnostics.
- Aucune de ces deux réserves ne remet en cause la structure de données,
  les règles de dépendance, ou le périmètre fonctionnel de 5.3.

## 20. Recommandation pour 5.4

`HardwareProfile`/`GpuArchitectureFamily` (schémas purs, `hardware/
profile.py`) et `registry.runtimes` (lecture seule) sont les deux entrées
attendues du Compatibility Engine (ÉTAPE 4.2 §9), cohérent avec le plan déjà
documenté dans `HANDOFF_5.3.md` §23 (document de contexte, non vérifié
indépendamment par cet audit mais cohérent avec 4.2/4.3 et
ARCHITECTURE_DECISION_5.1A). Étendre `ALLOWED_BUSINESS_SCHEMA_MODULES` dans
les tests golden existants plutôt que les dupliquer, en respectant la même
discipline liste blanche que celle vérifiée en §13 de cet audit.

---

### VERDICT ÉTAPE 5.3A

🟡 **AUDIT PASSED WITH ISSUES**

(P2 sur les seuils `VramSafetyClass` + limite d'exécution des tests dans cet
environnement d'audit ; aucun P0, aucun P1 démontrable contre un contrat
explicite.)
