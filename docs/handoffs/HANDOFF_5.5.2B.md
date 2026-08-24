# HANDOFF — ÉTAPE 5.5.2B

## Projet

Qwen3.8-27B RunPod Intelligent Installer — Deployment Intelligence Engine.

## Étapes validées

ÉTAPE 1 à 5.5.1 : validées (voir `docs/handoffs/HANDOFF_5.5.1.md`).
ÉTAPE 5.5.2A (`DECISIONS_5.5.2A.md`, `DESIGN_5.5.2A.md`) : documents de
décision fournis en amont de cette étape, non commités dans ce dépôt (fournis
directement à la mission 5.5.2B). ÉTAPE 5.5.2B (celle-ci) : réalisée, voir
Verdict en fin de document.

## État initial (audit avant toute modification)

Dépôt cloné réellement depuis `https://github.com/Kinderheim512/Qwen38-runpod-installer`
(le zip fourni en pièce jointe à la mission était périmé — bloqué à
HANDOFF_5.5.0, sans `memory/types.py` — écarté au profit du clone réel).

```
branche       : main
HEAD          : feat(memory): add memory estimation schemas (ETAPE 5.5.1)
working tree  : propre
```

`qwen38_installer/memory/types.py` présent et conforme à ÉTAPE 4.3 §1
(vérifié avant toute modification). `docs/handoffs/HANDOFF_5.5.1.md` présent.
`qwen38_installer/memory/engine.py` absent (attendu — périmètre strict de
5.5.1, HANDOFF_5.5.0.md §16). Suite de tests avant modification : **335
passed**.

## Objectif de 5.5.2B

Implémenter `qwen38_installer/memory/engine.py` (`MemoryEngine`) à partir des
15 décisions verrouillées de `DECISIONS_5.5.2A.md` (R-5.5-1 à R-5.5-15), sans
rouvrir aucune décision LOCKED ni deviner aucune formule mémoire encore
BLOCKED.

## Décisions appliquées

- **R-5.5-1/R-5.5-2 (LOCKED)** : le graphe ÉTAPE 4.2 §3 (`memory ──▶
  registry`) prévaut sur le pseudocode illustratif §10. `MemoryEngine`
  n'importe que `core`, `memory.types`, `registry.*`. `estimate()` n'accepte
  pas de paramètre `hardware: HardwareProfile` — aucun import de
  `qwen38_installer.hardware.*`, même sous forme de schéma pur, même sous
  `TYPE_CHECKING`.
- **R-5.5-3 (DEFERRED à 5.6)** : `hardware_usable_vram` n'est ni importée, ni
  appelée, ni définie. `MemoryEngine` ne compare jamais son résultat à une
  VRAM disponible.
- **R-5.5-4 (LOCKED, refus explicite)** : `tensor_parallel_degree != 1` →
  `MemoryEngineError(code="MEMORY_TENSOR_PARALLEL_UNSUPPORTED")`. Aucune
  formule de répartition multi-GPU inventée.
- **R-5.5-5 (LOCKED)** : `MemoryEngineError` réservée aux violations de
  contrat d'appel (tensor_parallel, context_tokens, kv_dtype,
  capability mismatch) — jamais pour signaler une incertitude métier (les
  composants BLOCKED retournent `Confidence.UNKNOWN`, pas une exception).
- **R-5.5-6 (LOCKED)** : `vision=True`/`mtp=True` incohérent avec
  `model.capabilities` → `MEMORY_CAPABILITY_MISMATCH`. Le sens inverse
  (capacité disponible, non demandée) n'est jamais une erreur.
- **R-5.5-8/R-5.5-9/R-5.5-10 (BLOCKED)** : `_weights`, `_kv_cache`,
  `_vision`, `_mtp` retournent `ComponentEstimate(value_mib=None,
  confidence=Confidence.UNKNOWN, reason=...)` référençant explicitement la
  décision BLOCKED correspondante. Aucune formule numérique, aucune
  conversion d'unité, aucun coût VRAM tower/tête inventés.
- **R-5.5-11 (DEFERRED — voir section dédiée ci-dessous)**.
- **R-5.5-12 (discrétion opérateur explicitement accordée)** :
  `safety_margin_applied_mib` = `0`, placeholder documenté comme tel. Rôle
  du champ LOCKED : purement informatif, jamais consommé pour une décision
  de rejet.
- **R-5.5-14 (DEFERRED)** : aucun import de `benchmark.*`,
  `BenchmarkDatabase.get_calibrated` non intégré.
- **R-5.5-15** : validation de `kv_dtype` non vide/`None` uniquement ;
  validation sémantique (dtype valide pour le runtime) explicitement hors
  périmètre, `MemoryEngine` n'ayant pas accès à `registry.runtimes.*`.

## Comportement réel de MemoryEngine (à date)

`estimate()` valide entièrement son entrée (LOCKED, 6 cas), puis retourne
**toujours** un `MemoryEstimate` structurellement valide — jamais
d'exception pour un appel dont l'entrée est valide. Composants :

| Composant          | Cas non demandé | Cas demandé / toujours calculé          |
|---------------------|------------------|------------------------------------------|
| `gdn_state`          | —                | toujours `UNKNOWN`/`None` (non calibré)  |
| `weights`            | —                | toujours `UNKNOWN`/`None` (R-5.5-8 BLOCKED) |
| `kv_cache`            | —                | toujours `UNKNOWN`/`None` (R-5.5-9 BLOCKED) |
| `vision_tower`        | `0`/`CONFIRMED`  | `UNKNOWN`/`None` (R-5.5-10 BLOCKED)      |
| `mtp_head`            | `0`/`CONFIRMED`  | `UNKNOWN`/`None` (R-5.5-10 BLOCKED)      |
| `runtime_overhead`    | —                | lu depuis `HardwareDefaultsConfig`, `ESTIMATED` |
| `activations`         | —                | lu depuis `HardwareDefaultsConfig`, `ESTIMATED` |

Conséquence : **avec les données actuellement disponibles, tout appel valide
à `estimate()` produit `total_value_mib=None`,
`total_confidence=Confidence.UNKNOWN`**, `unknown_components` listant au
minimum `["gdn_state", "weights", "kv_cache"]` (+ `vision_tower`/`mtp_head`
si demandés). C'est un résultat **structurellement complet, numériquement
incomplet** — attendu et documenté, pas une régression ni un échec du moteur.

## R-5.5-11 — statut et résolution

`DECISIONS_5.5.2A.md` contient une tension interne entre sa Synthèse §4 (qui
semblait vouloir des stubs levant une exception pour `_weights`/`_kv_cache`)
et sa propre section « Conséquences sur les tests » de R-5.5-11 (qui exige
qu'un appel nominal à `estimate()` avec des données réelles produise
`total_confidence=UNKNOWN` sans exception). **Signalée à l'opérateur en
cours de mission plutôt que résolue silencieusement.** Résolution explicite
de l'opérateur (prévaut) : distinction entre « formule numérique inconnue »
(attendu par le contrat, doit produire `Confidence.UNKNOWN`) et « `estimate()`
impossible à exécuter » (jamais attendu pour le chemin nominal). Implémentée
en conséquence.

Le volet réellement DEFERRED de R-5.5-11 est la branche `else` de
`_aggregate()` (aucun composant `UNKNOWN`) : elle lève
`MemoryEngineError(code="MEMORY_CONFIDENCE_RANK_UNDEFINED")` plutôt que
d'inventer un ordre total de `Confidence` pour trancher un `min(...)`. Ce
chemin reste **inatteignable avec des données réelles aujourd'hui**, puisque
`gdn_state` est toujours `UNKNOWN` par construction — vérifié par
`test_aggregate_with_no_unknown_component_raises_confidence_rank_undefined`
(entrée construite à la main, pas via `estimate()`, précisément parce que ce
chemin n'est pas atteignable par `estimate()` en l'état).

## Formules encore BLOCKED (aucune n'a été devinée)

- `_weights()` — R-5.5-8 : conversion d'unité de `quant.size.value_bytes` non
  confirmée par le contrat ; comportement si `value_bytes is None` non
  spécifié.
- `_kv_cache()` — R-5.5-9 : formule théorique référencée « ÉTAPE 2 §11 »,
  document non fourni à cette mission.
- `_vision()`/`_mtp()` — R-5.5-10 : aucune source (y compris
  `architecture_details`) ne documente le coût VRAM du vision tower / de la
  tête MTP pour cette architecture.
- `gdn_state` — non calibré, procédure expérimentale RunPod (V0/V1/V2 puis
  1K/4K/16K/64K/262K) non exécutée à ce jour.
- Répartition VRAM multi-GPU (`tensor_parallel_degree > 1`) — R-5.5-4,
  refusée explicitement plutôt que devinée.
- `safety_margin_applied_mib` — base de calcul exacte TBD ; `0` est un
  placeholder documenté (discrétion R-5.5-12), pas une marge réelle.

## Fichiers touchés (périmètre exact, vérifié par `git status --short`)

```
M  qwen38_installer/memory/__init__.py
M  tests/golden/test_memory_non_responsibility.py
?? qwen38_installer/memory/engine.py
?? tests/golden/test_memory_engine_current_state.py
?? tests/unit/memory/test_engine.py
```

Aucun autre fichier modifié. En particulier, **inchangés** (vérifiés par
`git diff --stat` ciblé) : `qwen38_installer/memory/types.py`,
`qwen38_installer/registry/hardware_defaults.py`,
`qwen38_installer/registry/hardware_defaults.yaml`,
`qwen38_installer/core/deployment_plan.py` (`DeploymentPlan.memory_estimate`
non retypé — reste `Any`, hors périmètre 5.5.2B), `hardware/`, `decision/`,
`compatibility/`, `benchmark/`, `download/`, `runtime_manager/`.

`memory/__init__.py` : passé de vide à l'export explicite de `MemoryEngine`
et des types de 5.5.1 (`ComponentEstimate`, `MemoryEstimate`,
`UnknownComponentPolicy`, `UnknownPolicyStatus`) — même pattern que
`compatibility/__init__.py`.

`tests/golden/test_memory_non_responsibility.py` : le test 5.5.1
`test_memory_engine_does_not_exist_yet` (qui échouait intentionnellement dès
que `engine.py` serait créé, conformément à sa propre docstring) a été
retiré et remplacé par 6 tests d'isolation structurelle pour `engine.py`
(imports limités à `{core, memory, registry}`, absence de `hardware.*` même
sous `TYPE_CHECKING`, absence de `benchmark.*`, absence textuelle de
`hardware_usable_vram` et de construction `UnknownComponentPolicy(`, absence
de division par `tensor_parallel_degree`).

## Tests ajoutés

- `tests/unit/memory/test_engine.py` — 31 tests : validation d'entrée (6 cas
  + tensor_parallel ×3), matrice vision/mtp × capability (8 cas), composants
  spécifiés isolés (`_gdn_state`, `_runtime_overhead`, `_activations`,
  `_vision_component`/`_mtp_component` pour `True`/`False`), formules BLOCKED
  (`_weights`/`_kv_cache`/`_vision`/`_mtp` → `UNKNOWN`), `_safety_margin`,
  agrégation (branche `unknowns` et branche `else`/DEFERRED), constructeur.
- `tests/golden/test_memory_engine_current_state.py` — 1 test : **appel réel**
  à `MemoryEngine.estimate()` avec fixtures standard (pas d'inspection
  statique du code source), vérifie `total_value_mib is None`,
  `total_confidence == Confidence.UNKNOWN`, et la présence de `gdn_state`/
  `weights`/`kv_cache` dans `unknown_components` — spec exécutable de
  R-5.5-11.
- `tests/golden/test_memory_non_responsibility.py` — 6 tests ajoutés (voir
  section Fichiers touchés).

Total : **372 tests** (335 hérités de 5.5.1 + 37 nouveaux). Compté deux fois
via `pytest -q` et `pytest --collect-only`.

## Validations réellement exécutées

```
python3 -m pytest -q          → 372 passed
ruff check .                   → All checks passed
ruff format --check .          → 4 fichiers signalés, TOUS préexistants et
                                  hors périmètre 5.5.2B (voir ci-dessous) ;
                                  les 5 fichiers 5.5.2B sont conformes
mypy .                          → 23 erreurs, TOUTES préexistantes et hors
                                  périmètre 5.5.2B (voir ci-dessous) ;
                                  mypy sur les 4 fichiers 5.5.2B seuls :
                                  0 erreur
```

Confirmation par `git stash`/`git stash pop` : les mêmes 23 erreurs mypy et
les mêmes 4 fichiers `ruff format` sont présents sur le HEAD non modifié —
rien n'a été introduit par cette étape.

### Erreurs mypy préexistantes (non introduites par 5.5.2B, non creusées sur
instruction explicite de l'opérateur)

23 erreurs dans 5 fichiers, toutes des tests antérieurs à 5.5.2B utilisant
des appels Pydantic positionnels ou des littéraux `str` non typés au lieu
des enums attendus :
`tests/integration/hardware/test_detection_pipeline.py` (2),
`tests/unit/test_state_machine.py` (2),
`tests/unit/registry/test_quantization_registry.py` (1),
`tests/unit/memory/test_types.py` (7, hérité de 5.5.1),
`tests/unit/compatibility/test_types.py` (11).

### `ruff format --check` — fichiers préexistants signalés (hors périmètre)

`docs/handoffs/AUDIT_5.3A.md`, `docs/handoffs/HANDOFF_5.4.1.md`,
`docs/handoffs/HANDOFF_5.5.0.md`, `docs/handoffs/PREP_5.4.md` — blocs de code
Python cités à l'intérieur de documents Markdown historiques, non
reformatés par ruff au moment de leur rédaction. Aucun rapport avec
5.5.2B ; **non corrigés** ici, conformément à la consigne de ne pas profiter
d'une étape pour corriger massivement des erreurs préexistantes sans
rapport.

## Git

État à la fin de cette étape :

```bash
git status --short
#  M qwen38_installer/memory/__init__.py
#  M tests/golden/test_memory_non_responsibility.py
# ?? qwen38_installer/memory/engine.py
# ?? tests/golden/test_memory_engine_current_state.py
# ?? tests/unit/memory/test_engine.py
```

**Aucun commit créé, aucun push effectué** — validation opérateur en attente
avant clôture Git, sur instruction explicite.

## Risques / dette restante

1. **`MemoryEngine.estimate()` ne produit aujourd'hui aucune estimation
   numérique réelle** (`total_value_mib` toujours `None`) — attendu, mais
   signifie que `decision/engine.py` (5.6) ne pourra pas s'appuyer sur une
   VRAM totale tant que R-5.5-8/9/10 et la calibration GDN ne sont pas
   résolues. À anticiper explicitement dans le brief 5.6.
2. Document ÉTAPE 2 §11 (formule KV cache théorique) toujours non fourni —
   nécessaire pour lever le blocage R-5.5-9.
3. Aucune source ne documente le coût vision/MTP — blocage R-5.5-10 sans
   piste de résolution identifiée à ce jour.
4. La branche `else` de `_aggregate()` (`MEMORY_CONFIDENCE_RANK_UNDEFINED`)
   n'a jamais été exercée par un appel réel à `estimate()` — seulement par un
   `components` dict construit à la main dans les tests. À rouvrir
   explicitement (ordre total de `Confidence`) le jour où `gdn_state` (ou
   tout autre composant) cesse d'être structurellement `UNKNOWN`.
5. `DeploymentPlan.memory_estimate` reste typé `Any` (placeholder hérité de
   5.1, `ARCHITECTURE_ISSUE_5.1.md`) — non retypé ici, explicitement hors
   périmètre 5.5.2B (mission §4).
6. Les 23 erreurs mypy et les 4 signalements `ruff format` préexistants
   restent en l'état — non résolus, non aggravés.

## Décisions qu'il ne faut PAS rouvrir

- R-5.5-1 à R-5.5-15 (toutes, `DECISIONS_5.5.2A.md`) — LOCKED ou DEFERRED
  selon leur statut propre, aucune n'a été réinterprétée hors la résolution
  explicite opérateur de R-5.5-11 documentée ci-dessus.
- Le graphe de dépendances `memory ──▶ registry` (R-5.5-1/2) : ne jamais
  réintroduire `hardware.profile` dans `memory/engine.py`, même sous
  `TYPE_CHECKING`.
- Le statut UNKNOWN permanent de `gdn_state` : ne jamais lui substituer une
  valeur tant que la procédure expérimentale ÉTAPE 2 n'a pas été exécutée.
- `safety_margin_applied_mib = 0` : placeholder informatif, jamais à utiliser
  pour une décision de rejet dans `decision/engine.py` (5.6).

## Prochaine étape

ÉTAPE 5.6 — Decision Engine (comparaison de l'estimation à la VRAM
disponible, construction de `UnknownComponentPolicy`, décision finale
accept/reject/fallback). Devra composer explicitement avec un
`MemoryEstimate` structurellement valide mais `total_confidence=UNKNOWN`
dans la quasi-totalité des cas réels tant que les formules BLOCKED
identifiées ci-dessus ne sont pas résolues.

## Verdict

🟡 **ÉTAPE 5.5.2B STRUCTURELLEMENT COMPLÈTE, NUMÉRIQUEMENT INCOMPLETE —
CONFORME AU CONTRAT ATTENDU.** `MemoryEngine` est réellement implémenté,
respecte l'intégralité des décisions LOCKED de `DECISIONS_5.5.2A.md`,
n'invente aucune formule mémoire, isole correctement ses dépendances
(vérifié par golden tests structurels), et produit un résultat honnête
(`UNKNOWN`) plutôt qu'un chiffre halluciné. 372/372 tests passent, `ruff
check` propre, `mypy` propre sur le périmètre 5.5.2B. Aucune régression sur
l'existant. Limitation numérique du moteur = état du projet, pas un échec de
cette étape. En attente de validation opérateur avant commit/push.
