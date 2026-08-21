# HANDOFF — ÉTAPE 5.3

## 1. Projet

Qwen3.8-27B RunPod Intelligent Installer — Deployment Intelligence Engine.

Repository officiel : https://github.com/Kinderheim512/Qwen38-runpod-installer

## 2. Base Git

Avant travail (vérifié avant tout code, conformément à la règle de départ §0) :

- remote `origin` → `https://github.com/Kinderheim512/Qwen38-runpod-installer.git`
- branche `main`, en avance sur rien, alignée sur `origin/main`
- `git status` : working tree propre
- `HEAD` : `ed77524` — `feat(registry): establish verified 5.2 baseline`

Après travail (avant commit) :

- `git status` : 8 fichiers modifiés, 6 nouveaux chemins non suivis
  (`qwen38_installer/hardware/{detector,probes,profile}.py`,
  `tests/golden/test_hardware_non_responsibility.py`,
  `tests/integration/hardware/`, `tests/unit/hardware/`)
- Aucun autre changement hors périmètre 5.3.

## 3. Étapes validées

| Étape | Sujet | Statut |
|---|---|---|
| 5.0 | Bootstrap `core/` | ✅ |
| 5.1 | `core/deployment_plan.py` (tension résolue en 5.1A) | ✅ |
| 5.2 | Registry (`models`, `quantizations`, `runtimes`, loader générique) | ✅ |
| **5.3** | **Hardware Detection** | ✅ **cette étape** |
| 5.4 | Compatibility Engine | ⬜ non démarrée |

## 4. Objectif

Répondre uniquement à « quel hardware est présent ? » (§45 du brief) via un
pipeline `probes → raw snapshot → interpretation → HardwareProfile`, sans
empiéter sur les responsabilités de 5.4 (Compatibility), 5.5 (Memory), 5.6
(Decision).

## 5. Architecture Hardware

```
qwen38_installer/hardware/
├── __init__.py     # API publique (re-exports)
├── profile.py       # schémas purs (Pydantic v2, aucune dépendance interne)
├── probes.py         # collecte (subprocess nvidia-smi + /proc + platform)
└── detector.py        # orchestration probes → raw → interpretation → profile
```

Aucun fichier hors périmètre créé. Structure conforme au §4 du brief 5.3.

## 6. Hardware Profile

`hardware/profile.py` implémente exactement les 7 types du contrat ÉTAPE
4.2 §5, avec les noms/types/nullable/defaults/enums du contrat :

- `StorageMount` (mount_point, filesystem, total_bytes, free_bytes)
- `GpuRaw` (index, model_name, vram_total_mib, vram_free_mib, driver_version
  requis ; cuda_runtime_version, compute_capability, pcie_generation,
  pcie_lane_width, nvlink_present optionnels)
- `HardwareRaw` (gpus, ram_total_mib, ram_available_mib, cpu_model,
  cpu_core_count, cpu_thread_count, storage, os_name, os_version,
  kernel_version, multi_gpu_topology_raw optionnel)
- `GpuArchitectureFamily` (AMPERE, ADA, HOPPER, BLACKWELL, UNKNOWN) — aucune
  valeur ajoutée
- `VramSafetyClass` (TIGHT, STANDARD, GENEROUS) — aucune valeur ajoutée
- `HardwareInterpreted` (gpu_architecture_family, fp8_native_support,
  nvfp4_capable, gpu_count, gpu_homogeneous, total_vram_available_mib,
  vram_safety_class)
- `HardwareProfile` (schema_version défaut `"1.0.0"`, detected_at, raw,
  interpreted)

Le module n'importe **rien** au sein du projet (vérifié par
`tests/golden/test_hardware_non_responsibility.py::test_hardware_profile_module_is_a_pure_schema`)
— ni `core`, ni `registry`, ni `hardware.detector`/`hardware.probes` (pas de
cycle).

`Confidence`/`EvidenceLevel`/`ValueWithConfidence[T]` ne sont **pas**
introduits pour ces 7 types : ÉTAPE 4.2 §5 ne les utilise pour aucun champ de
`GpuRaw`/`HardwareRaw`/`HardwareInterpreted`/`HardwareProfile`. L'absence
d'observation est représentée uniquement par `Optional[T] = None` (§8 : UNKNOWN
≠ 0/false/valeur arbitraire) — vérifié explicitement par
`test_contract_does_not_introduce_confidence_or_evidence_wrapper`.

## 7. Raw Hardware

`HardwareRaw` représente fidèlement ce qui a été observé. `gpus == []` est un
état RAW valide (système réellement sans GPU) — mais le Detector ne produit
JAMAIS cet état à partir d'un échec de détection (`nvidia-smi` en erreur,
timeout, sortie malformée) : ces cas lèvent `HardwareError` (voir §10 ci-dessous).
Seul `nvidia-smi` absent (`NOT_FOUND`) produit `gpus=[]`, interprété comme
« environnement sans GPU NVIDIA » plutôt que comme une erreur bloquante —
décision de tooling documentée dans `hardware/detector.py`.

## 8. Interpretation

`HardwareInterpreted` est calculée exclusivement par
`hardware/detector.py::_interpret` :

- `gpu_architecture_family` : correspondance par sous-chaîne insensible à la
  casse sur `model_name` (table `_GPU_MODEL_ARCHITECTURE_HINTS`, non
  exhaustive) ; `UNKNOWN` si absence de correspondance OU familles
  hétérogènes au sein du profil.
- `fp8_native_support` : `True` pour ADA/HOPPER/BLACKWELL.
- `nvfp4_capable` : `True` pour BLACKWELL uniquement.
- `gpu_homogeneous` : `True` si tous les `model_name` sont identiques (ou
  ensemble vide → vacuously `True`).
- `total_vram_available_mib` : somme informative de `vram_free_mib` — jamais
  traitée comme un pool unique de mémoire (aucun calcul d'overhead/marge,
  §17).
- `vram_safety_class` : classification qualitative TIGHT/STANDARD/GENEROUS
  sur des seuils TBD grossiers, purement informative, non utilisée par le
  Decision Engine (§10).

Aucun calcul de mémoire nécessaire à l'inference, aucun benchmark, aucun
téléchargement (§17/§33).

## 9. Probes

`hardware/probes.py` centralise tous les appels `subprocess` du projet pour
la détection matérielle (§15) :

- `probe_nvidia_smi()` — `nvidia-smi --query-gpu=... --format=csv,noheader,nounits`,
  argv fixe, `shell=True` jamais utilisé, timeout 10s par défaut. Retourne
  `NvidiaSmiProbeResult(status, gpus, detail)` avec 6 statuts explicites :
  `OK`, `NOT_FOUND`, `COMMAND_FAILED`, `TIMEOUT`, `EMPTY_OUTPUT`,
  `MALFORMED_OUTPUT`. Résultat trié par `index` croissant (déterminisme, §32).
- `probe_nvidia_smi_topology()` — `nvidia-smi topo -m`, retourne `str | None`
  (jamais une chaîne inventée en cas d'échec).
- `probe_cpu()` — parsing `/proc/cpuinfo` (best-effort documenté : cœurs
  physiques via `cpu cores` par `physical id`, threads via comptage
  `processor`). Lève `HardwareError` si `/proc/cpuinfo` absent/malformé.
- `probe_ram()` — parsing `/proc/meminfo` (`MemTotal`/`MemAvailable`).
- `probe_os()` — module `platform` + `/etc/os-release` (`PRETTY_NAME`).
- `probe_storage()` — `shutil.disk_usage` par point de montage candidat
  (défaut `("/", "/workspace")`), filesystem lu via `/proc/mounts`
  (correspondance de préfixe la plus longue). Un point de montage absent du
  système est silencieusement omis (§19).

Aucune commande construite à partir d'une entrée utilisateur, d'un modèle
Registry, d'une URL, ou d'un texte non fiable (§15/§34) — uniquement des
argv fixes connus à l'écriture du code.

## 10. Detector

`hardware/detector.py::HardwareDetector.detect()` orchestre :

```
probe_nvidia_smi() ─┬─ OK              → gpus = résultat
                      ├─ NOT_FOUND       → gpus = [] (pas une erreur)
                      └─ autre statut    → raise HardwareError("HARDWARE_GPU_DETECTION_FAILED")
probe_nvidia_smi_topology()  (seulement si > 1 GPU, pour rester rapide, §33)
probe_cpu() / probe_ram() / probe_os() / probe_storage()
  ↓
HardwareRaw(...)
  ↓
_interpret(gpus) → HardwareInterpreted(...)
  ↓
HardwareProfile(detected_at=utcnow(), raw=..., interpreted=...)
```

N'appelle jamais Compatibility/Memory/Decision/Fallback/Download/Runtime
Manager (§20, vérifié structurellement par
`tests/golden/test_hardware_non_responsibility.py`). Résultat déterministe à
probes identiques (vérifié par `test_detection_is_deterministic_given_identical_probe_results`
et `test_multi_run_detection_is_deterministic`).

## 11. DeploymentPlan retyping

`qwen38_installer/core/deployment_plan.py::DeploymentPlan.hardware_snapshot` :
`Any` → `HardwareProfile`. Import unique ajouté :
`from qwen38_installer.hardware.profile import HardwareProfile`. Aucun
import de `hardware.detector`/`hardware.probes`. Les 3 autres champs
PLACEHOLDER (`memory_estimate`, `explanation` sur `DeploymentPlan`,
`backend_verdict` sur `PlanDecision`) restent `Any`, retypage prévu à 5.4/5.5/5.12
(voir ARCHITECTURE_DECISION_5.1A.md §13).

## 12. Quantization retyping

`qwen38_installer/registry/quantizations/schema.py::QuantizationDescriptor.gpu_architecture_required` :
`Any` → `GpuArchitectureFamily | None` (défaut `None`). Import unique ajouté :
`from qwen38_installer.hardware.profile import GpuArchitectureFamily`.
`None` signifie « aucune contrainte d'architecture déclarée », pas
« absence d'information » interprétée comme « toute architecture acceptée ».

## 13. Dependency rules

Règle clarifiée et vérifiée par 3 suites de tests golden distinctes :

- `core` PEUT importer `hardware.profile` (schéma pur). `core` NE PEUT
  JAMAIS importer `hardware.detector`/`hardware.probes` (moteur).
- `registry` PEUT importer `hardware.profile`. `registry` NE PEUT JAMAIS
  importer `hardware.detector`/`hardware.probes`.
- `hardware.profile` n'importe RIEN au sein du projet (ni `core`, ni
  `registry`, ni `hardware.detector`/`hardware.probes` — pas de cycle).
- `hardware.detector`/`hardware.probes` importent librement `hardware.profile`
  et `core.errors` (`HardwareError`), mais jamais `registry`, `compatibility`,
  `memory`, `decision`, `fallback`, `download`, `runtime_manager`.

Implémentation : liste blanche explicite `ALLOWED_BUSINESS_SCHEMA_MODULES =
{"hardware.profile"}` dans `test_core_dependency_isolation.py` et
`test_registry_non_responsibility.py` (pas une règle générique — conforme à
ARCHITECTURE_DECISION_5.1A.md §15 point 1, qui identifie ce risque de
dérive), plus `test_hardware_non_responsibility.py` pour le sens inverse.

## 14. Tests

- `tests/unit/hardware/test_profile.py` — 26 tests (profil valide/invalide,
  GPU valide/incomplet, hardware raw, storage, architecture, VRAM, unknown,
  schema_version, sérialisation/round-trip, multi-GPU).
- `tests/unit/hardware/test_probes.py` — 27 tests (les 9 catégories du §27 :
  nvidia-smi disponible, absent, échoué, timeout, sortie vide/invalide, GPU
  unique/multi, informations partielles ; + CPU/RAM/OS/storage/topology).
- `tests/unit/hardware/test_detector.py` — 15 tests (les catégories du §28 :
  toutes probes réussissent, une/plusieurs probes échouent, GPU absent,
  CPU/RAM/storage, informations inconnues, multi-GPU, déterminisme).
- `tests/integration/hardware/test_detection_pipeline.py` — 4 tests (pipeline
  bout-en-bout, intégration avec `DeploymentPlan` et
  `QuantizationDescriptor`, déterminisme multi-exécution).
- `tests/golden/test_hardware_non_responsibility.py` — 5 tests (périmètre de
  `hardware/`, `hardware.profile` schéma pur, API publique sans nom évoquant
  une décision).
- `tests/golden/test_core_dependency_isolation.py` et
  `test_registry_non_responsibility.py` — réécrits (5 tests chacun) pour la
  liste blanche schémas/moteurs.
- `tests/unit/test_deployment_plan.py` et
  `tests/unit/registry/test_quantization_registry.py` — mis à jour pour
  utiliser de vraies instances `HardwareProfile`/`GpuArchitectureFamily`
  plutôt que des placeholders factices, + 1 test ajouté chacun.

Tous les tests sont offline (§29) : aucune dépendance à RunPod, un GPU réel,
Internet, Hugging Face, un téléchargement, ou un runtime CUDA obligatoire —
`subprocess.run` mocké, `/proc/*` injecté via fixtures `tmp_path`.

## 15. Validation réelle

Commandes réellement exécutées dans le sandbox (venv `.venv`, réseau
disponible) :

```
$ pytest -q
........................................................................ [ 34%]
........................................................................ [ 69%]
................................................................         [100%]
208 passed in 0.43s

$ ruff check .
All checks passed!

$ ruff format --check .
79 files already formatted

$ mypy
Success: no issues found in 43 source files
```

## 16. Résultats

- 208/208 tests passent (128 hérités de 5.0→5.2 sans régression + 80
  nouveaux/mis à jour pour 5.3).
- `ruff check .` : 0 erreur (`UP042` toujours ignoré intentionnellement, cf.
  `pyproject.toml`, contrat ÉTAPE 4.2 §4 imposant `class X(str, Enum)`).
- `ruff format --check .` : 0 écart.
- `mypy` : 0 erreur sur 43 fichiers source (+3 : `profile.py`, `probes.py`,
  `detector.py`).
- Aucune régression sur les 128 tests hérités (5.0→5.2), après mise à jour
  de `test_deployment_plan.py`/`test_quantization_registry.py` pour
  refléter le retypage (mise à jour légitime d'un test suite à un retypage
  documenté du contrat, pas une modification pour faire passer un test en
  échec — voir §36).

## 17. Git

Avant : `HEAD = ed77524`, working tree propre.

Après implémentation, avant commit :

```
$ git status
Changes not staged for commit:
  modified:   docs/PROJECT_STATE.md
  modified:   qwen38_installer/core/deployment_plan.py
  modified:   qwen38_installer/hardware/__init__.py
  modified:   qwen38_installer/registry/quantizations/schema.py
  modified:   tests/golden/test_core_dependency_isolation.py
  modified:   tests/golden/test_registry_non_responsibility.py
  modified:   tests/unit/registry/test_quantization_registry.py
  modified:   tests/unit/test_deployment_plan.py
Untracked files:
  qwen38_installer/hardware/detector.py
  qwen38_installer/hardware/probes.py
  qwen38_installer/hardware/profile.py
  tests/golden/test_hardware_non_responsibility.py
  tests/integration/hardware/
  tests/unit/hardware/
```

Commit unique prévu : `feat(hardware): implement hardware detection`, puis
push vers `origin/main`, puis vérification `git ls-remote origin
refs/heads/main` (hash distant = HEAD local).

## 18. Décisions prises

- Aucun wrapper `Confidence`/`EvidenceLevel`/`ValueWithConfidence[T]` pour
  les 7 types `hardware/profile.py` — absent du contrat ÉTAPE 4.2 §5 pour
  ces types précisément.
- `nvidia-smi` absent (`NOT_FOUND`) → `gpus=[]`, pas une erreur (permet un
  pipeline CPU-only/diagnostic) ; tout autre statut d'échec →
  `HardwareError("HARDWARE_GPU_DETECTION_FAILED")`.
- Reconnaissance `GpuArchitectureFamily` par sous-chaîne sur `model_name`,
  table non exhaustive, `UNKNOWN` par défaut (jamais une famille devinée).
- `probe_storage` omet silencieusement un mount candidat absent (pas une
  erreur).
- `cuda_runtime_version`/`nvlink_present` toujours `None` en 5.3 (nécessitent
  des commandes/parsing distincts, non implémentés — TBD).
- Golden tests de dépendance réécrits avec liste blanche explicite plutôt
  qu'une règle générique (`*/profile.py` toujours autorisé), pour éviter le
  risque de dérive identifié par ARCHITECTURE_DECISION_5.1A.md §15 point 1.
- Topologie multi-GPU interrogée uniquement si `gpu_count > 1` (évite un
  appel `subprocess` inutile pour rester rapide, §33).

## 19. Décisions non prises

- Méthode de mesure fiable de `cuda_runtime_version` (parsing `nvidia-smi
  -q` ou `nvcc --version`) — non tranchée, laissée à une étape future si
  jugée nécessaire.
- Méthode de détection NVLink (`nvidia-smi nvlink -s`, parsing par paire de
  GPU) — non implémentée.
- Extension/exhaustivité de la table modèle GPU → architecture — laissée
  ouverte, à enrichir au besoin.
- Seuils numériques définitifs de `VramSafetyClass` — TBD grossier, non
  validé contre un usage réel (champ purement informatif, non bloquant).

## 20. TBD

- `cuda_runtime_version`, `nvlink_present` (`GpuRaw`) : toujours `None`
  (méthode de collecte non implémentée en 5.3).
- Table `_GPU_MODEL_ARCHITECTURE_HINTS` : non exhaustive.
- Seuils `_VRAM_SAFETY_TIGHT_MAX_MIB`/`_VRAM_SAFETY_STANDARD_MAX_MIB` :
  repère qualitatif grossier.
- `DeploymentPlan` frozen ou non (hérité de 5.1, toujours TBD).
- Type définitif de `memory_estimate`, `explanation`, `backend_verdict`
  (hérité de 5.1/5.2, toujours PLACEHOLDER `Any`).

## 21. Problèmes connus

Aucun problème bloquant identifié. Aucune contradiction architecturale
rencontrée pendant l'implémentation — aucun
`docs/handoffs/ARCHITECTURE_ISSUE_5.3.md` n'a été nécessaire.

## 22. Éléments volontairement NON implémentés

Conformément à la règle absolue (§45) :

- Aucun choix de modèle, quantization, ou runtime.
- Aucun calcul de VRAM nécessaire à l'inference (overhead, KV cache,
  activations, marge de sécurité).
- Aucun appel à Compatibility Engine, Memory Engine, Decision Engine,
  Fallback Engine, Download Manager, Runtime Manager.
- Aucun benchmark GPU, aucune inference de test, aucune compilation CUDA.
- Aucun téléchargement de fichier.
- Retypage de `memory_estimate`, `explanation` (`DeploymentPlan`),
  `backend_verdict` (`PlanDecision`) — hors périmètre 5.3.
- Détection NVLink et version CUDA runtime précise (voir TBD).

## 23. Instructions précises pour 5.4

ÉTAPE 5.4 — Compatibility Engine, contrat de référence ÉTAPE 4.2 §9 (3
passes, 4 verdicts). Avant tout code :

1. Vérifier `git remote -v` / `git branch -vv` / `git status` / `git log`
   comme en §0 de ce document, avec `HEAD` attendu = commit `feat(hardware):
   implement hardware detection` (5.3) une fois poussé.
2. Lire intégralement ÉTAPE 4.2 §9 (Compatibility Engine) et ÉTAPE 4.3 pour
   les corrections associées.
3. Auditer `qwen38_installer/hardware/profile.py` (types disponibles :
   `HardwareProfile`, `GpuArchitectureFamily`) et
   `qwen38_installer/registry/runtimes/` (RuntimeRegistry, lecture seule) —
   ce sont les deux entrées attendues du Compatibility Engine.
4. Ne pas créer de nouveau système d'erreurs : `RuntimeError`/`HardwareError`
   existent déjà dans `core/errors.py` ; vérifier si un `CompatibilityError`
   est réellement nécessaire avant de le créer (même principe que §31 du
   brief 5.3).
5. Respecter la même discipline de dépendances : `compatibility/` pourra
   importer `hardware.profile`, `registry.runtimes` (schémas/registry en
   lecture seule), `core.types`/`core.errors` — jamais `hardware.detector`/
   `hardware.probes`, jamais `memory`/`decision`/`fallback`/`download`.
   Étendre `ALLOWED_BUSINESS_SCHEMA_MODULES` dans les tests golden de
   dépendance existants plutôt que de les dupliquer.
6. Une fois `compatibility/types.py::CompatibilityVerdict` validé, retyper
   `PlanDecision.backend_verdict` (`Any` → `CompatibilityVerdict`) en
   important uniquement le schéma, jamais `compatibility/engine.py`.
7. Ne pas commencer 5.5 (Memory) automatiquement à la fin de 5.4.
