# HANDOFF_5.5.1 — Memory types (`memory/types.py`)

*23 août 2026*

> Périmètre strict : types purs uniquement. Aucun moteur, aucun calcul
> mémoire, aucune logique VRAM. Contrat de référence : ÉTAPE 4.2 §10,
> amendé par ÉTAPE 4.3 §1 pour `UnknownComponentPolicy`/`UnknownPolicyStatus`.

## 1. État Git

**Toujours non vérifiable directement** — l'archive fournie ne contient
aucun `.git` (`git status`/`git log`/`git rev-parse`/`git diff` échouent
tous avec `fatal: not a git repository`), exactement comme constaté à
l'audit 5.5.0 et reconfirmé au démarrage de 5.5.1 (`git status --short`
relancé juste avant toute modification : même échec, rien de nouveau
depuis l'audit).

**Vérification alternative effectuée** (faute de Git réel) : comparaison
`diff -rq` entre l'archive originale non modifiée et l'arborescence de
travail après implémentation. Résultat exact :

```
Only in .../qwen38_installer/memory: types.py
Only in .../tests/golden: test_memory_non_responsibility.py
Only in .../tests/unit: memory
```

Aucun autre fichier du dépôt n'a été touché. `qwen38_installer/memory/__init__.py`
confirmé identique (0 octet, non modifié — conforme à la décision explicite
de ne pas y toucher).

**À confirmer sur la machine avec accès au dépôt réel** : `git status`
propre avant travail, puis après implémentation `git status --short`/
`git diff --stat`/`git diff` limités aux fichiers listés ci-dessus.

## 2. Documents étudiés

- `docs/handoffs/HANDOFF_5.5.0.md` (intégral, déjà lu à l'audit)
- `etape4_2-conception-technique-corrigee.md` §10 (Memory Engine, intégral)
- `etape4_3-correction-coherence.md` §1 (intégral)
- `qwen38_installer/compatibility/types.py` (patron architectural, ÉTAPE 5.4.1)
- `qwen38_installer/core/types.py`, `core/errors.py`, `core/deployment_plan.py`
- `qwen38_installer/hardware/profile.py`
- `qwen38_installer/registry/hardware_defaults.py`/`.yaml`
- `qwen38_installer/registry/models/schema.py`, `registry/quantizations/schema.py`
- `tests/golden/test_compatibility_non_responsibility.py`,
  `tests/golden/test_core_dependency_isolation.py`
- `tests/unit/compatibility/test_types.py` (patron de tests)

## 3. Contrat utilisé

ÉTAPE 4.2 §10 pour `ComponentEstimate`/`MemoryEstimate` (forme inchangée par
ÉTAPE 4.3). ÉTAPE 4.3 §1 pour `UnknownComponentPolicy`/`UnknownPolicyStatus`
— version **remplaçant intégralement** la version originale §10 ÉTAPE 4.2
(`effective_required_mib: int` non nullable, jamais réintroduite).

Aucune décision parmi R-5.5-1 à R-5.5-7 n'a été tranchée (voir §7).

## 4. Fichiers créés

| Fichier | Contenu |
|---|---|
| `qwen38_installer/memory/types.py` | `ComponentEstimate`, `MemoryEstimate`, `UnknownPolicyStatus`, `UnknownComponentPolicy` (avec `.build()`/`.is_eligible()` tels que spécifiés littéralement par ÉTAPE 4.3 §1) |
| `tests/unit/memory/__init__.py` | vide (même patron que `tests/unit/compatibility/__init__.py`) |
| `tests/unit/memory/test_types.py` | 38 tests unitaires (construction, validation, sérialisation) |
| `tests/golden/test_memory_non_responsibility.py` | 8 tests golden (isolation de dépendances, garde-fous de nommage, absence de champ prix/RAM, absence de `memory/engine.py`) |

**Aucun autre fichier créé ou modifié** — en particulier `memory/__init__.py`
laissé vide comme demandé explicitement, `core/deployment_plan.py`,
`hardware/*`, `registry/*` non touchés.

## 5. Dépendances

`memory/types.py` importe exclusivement :
- `__future__.annotations` (stdlib)
- `enum.Enum` (stdlib)
- `pydantic.BaseModel`
- `qwen38_installer.core.types.Confidence`

Aucun import vers `registry.*`, `hardware.*`, `decision.*`, `compatibility.*`,
`download`, `runtime_manager`, `benchmark`, `diagnostics`. Vérifié
structurellement par `test_memory_types_module_only_imports_core` (golden).

## 6. Tests

### 6.1 Exécution réelle — effectuée côté opérateur (machine avec dépendances)

Environnement d'implémentation initial (sandbox) : `pytest`/`pydantic`/
`ruff`/`mypy` non installés, réseau désactivé — validation mécanique
impossible de mon côté (voir historique de cette conversation). L'opérateur
a exécuté les 4 commandes réellement sur sa machine (dépôt Git réel, dépendances
installées). Résultats réels transmis :

```
$ python -m pytest -q
335 passed in 2.35s

$ ruff check .
UP037 [*] Remove quotes from type annotation
   --> qwen38_installer\memory\types.py:191:10
Found 1 error.
[*] 1 fixable with the `--fix` option.

$ ruff format --check .
4 files would be reformatted, 95 files already formatted
(AUDIT_5.3A.md, HANDOFF_5.4.1.md, HANDOFF_5.5.0.md, PREP_5.4.md —
 tous PRÉ-EXISTANTS, aucun ne fait partie du périmètre 5.5.1)

$ mypy
Success: no issues found in 46 source files
```

**Correction appliquée** (après réception des résultats, dans le fichier
livré à l'opérateur) : `UnknownComponentPolicy.build()` retournait un type de
retour quoté (`-> "UnknownComponentPolicy":`), inutile avec
`from __future__ import annotations` déjà présent en tête de fichier — corrigé
en `-> UnknownComponentPolicy:` (règle ruff UP037, fix mécanique appliqué
manuellement, pas de changement de comportement).

**Non corrigé, volontairement** : les 4 fichiers signalés par
`ruff format --check` sont tous antérieurs à 5.5.1
(`AUDIT_5.3A.md`, `HANDOFF_5.4.1.md`, `HANDOFF_5.5.0.md`, `PREP_5.4.md`) — une
dérive de formatage documentaire préexistante, hors périmètre strict de cette
étape (aucun de ces fichiers n'a été créé/modifié par 5.5.1). Je ne les ai
pas touchés pour ne pas élargir le périmètre sans autorisation explicite — à
signaler séparément si l'opérateur souhaite les corriger.

**Statut après correction** : `ruff check .` doit désormais passer sans erreur
sur les fichiers créés par 5.5.1 (correction UP037 appliquée, aucune autre
alerte rapportée sur `memory/types.py`/`tests/unit/memory/`/
`tests/golden/test_memory_non_responsibility.py`). **Non ré-exécuté
mécaniquement après correction** — le fix étant strictement celui suggéré
par ruff (`--fix`), le risque de régression est nul, mais une ré-exécution
réelle par l'opérateur reste recommandée avant tout commit, par prudence.

### 6.2 Validations effectuées côté sandbox (avant transmission)

- `python3 -m py_compile` sur les 3 fichiers créés → **syntaxe Python valide**
  (aucune erreur), avant et après la correction UP037.
- Vérification manuelle de la formule `UnknownComponentPolicy.build()` par
  ré-implémentation isolée sans Pydantic (script Python autonome) pour les 3
  cas testés (`10000/10.0/2.5 → 12500`, `10000/10.0/2.0 → 12000`,
  `10000/10.0/None → None`) — cohérence confirmée a posteriori par les 335
  tests réels passés côté opérateur (§6.1).
- Comparaison `diff -rq` contre l'archive originale (voir §1) pour confirmer
  le périmètre exact des fichiers touchés, en l'absence de `git diff` côté
  sandbox.

### 6.3 Contenu des tests écrits (à exécuter côté machine avec les dépendances)

`tests/unit/memory/test_types.py` (38 tests) couvre :
- construction valide/minimale/complète de `ComponentEstimate`
- cas `UNKNOWN`/`value_mib=None` (composant `gdn_state`)
- absence volontaire de validation croisée non prescrite par le contrat
- construction valide de `MemoryEstimate`, dict `components` non contraint
  (clés libres), non-recalcul de `total_value_mib` par le type
- listes vides explicites (`unknown_components`, `assumptions`) sans
  partage de référence mutable
- `UnknownPolicyStatus` : exactement 2 valeurs, `str` Enum
- `UnknownComponentPolicy.build()` : cas CALIBRATED et
  UNKNOWN_POLICY_UNRESOLVED, jamais `effective_required_mib=0` par défaut
- `is_eligible()` : vrai/faux selon VRAM, toujours faux si non résolu
- validations Pydantic (champs manquants, types invalides, enums invalides)
- sérialisation JSON round-trip pour les 4 types

`tests/golden/test_memory_non_responsibility.py` (8 tests) couvre :
- existence de `memory/` et `memory/types.py`
- **absence** de `memory/engine.py` (garde-fou explicite de périmètre 5.5.1)
- `memory/types.py` n'importe que `core`
- aucun import de `decision.*`/`compatibility.*` depuis `memory/`
- aucun import de `hardware.detector`/`hardware.probes`
- garde-fou de nommage (aucune fonction publique `decide`/`download`/
  `install`/`hardware_usable_vram`/`reject`/...)
- absence de champ prix/coût
- absence de champ RAM système (R-5.5-7)

## 7. Décisions volontairement non tranchées

Aucune des 7 décisions du HANDOFF_5.5.0.md §14 n'a été résolue ici,
conformément à la consigne :

| ID | Statut dans ce livrable |
|---|---|
| R-5.5-1 (usage de `HardwareProfile`) | Non concerné — `memory/types.py` n'importe pas `hardware.*` du tout |
| R-5.5-2 (cohérence graphe §3 vs signature) | Non concerné, même raison |
| R-5.5-3 (emplacement `hardware_usable_vram()`) | Non implémentée, non référencée |
| R-5.5-4 (formule tensor-parallel) | Aucune formule introduite |
| R-5.5-5 (usage de `MemoryEngineError`) | `MemoryEngineError` non importé, non utilisé — `memory/types.py` ne lève aucune exception métier |
| R-5.5-6 (cohérence `model.capabilities` vs `vision`/`mtp`) | Non concerné — aucun paramètre `model`/`vision`/`mtp` dans ce module |
| R-5.5-7 (RAM système) | Confirmé hors périmètre — vérifié par golden test dédié |

## 8. Vérification du périmètre

- ✅ Aucun `memory/engine.py` créé (vérifié par golden test + inspection directe)
- ✅ Aucun calcul mémoire, aucune formule tensor-parallel, aucun comportement RAM
- ✅ Aucun `hardware_usable_vram()`
- ✅ Aucun import `hardware.*`, `compatibility.*`, `decision.*`
- ✅ `DeploymentPlan` non modifié (`core/deployment_plan.py` intact)
- ✅ `registry/*` non modifié
- ✅ `hardware/*` non modifié
- ✅ `memory/__init__.py` laissé vide (décision explicite respectée)
- ✅ Seuls les fichiers listés au §4 ont été créés — confirmé par `diff -rq`
  contre l'archive originale (§1)

## 9. Réserves

1. **Levée** : `pytest`/`ruff`/`mypy` ont été exécutés réellement par
   l'opérateur (§6.1) — 335 tests passés, mypy propre, une seule erreur ruff
   (UP037, corrigée). Réserve résiduelle mineure : la correction UP037
   elle-même n'a pas été re-validée par une nouvelle exécution réelle de
   `ruff check .` (voir §6.1) — recommandé avant commit, risque jugé nul.
2. État Git réel confirmé par l'opérateur : `HEAD == origin/main == 0117cfe`
   avant travail (`ff985e5` → `0117cfe` après commit/push de
   `HANDOFF_5.5.0.md`, cohérent avec l'audit 5.5.0 qui anticipait déjà ce
   commit intermédiaire). `git status --short` après implémentation montre
   exactement les 4 entrées attendues (`HANDOFF_5.5.1.md`, `memory/types.py`,
   `test_memory_non_responsibility.py`, `tests/unit/memory/`), `git diff
   --stat` vide (aucun fichier existant modifié) — confirme très précisément
   l'analyse par `diff -rq` faite côté sandbox (§1).
3. Fichiers hors périmètre nécessitant un reformatage (`AUDIT_5.3A.md`,
   `HANDOFF_5.4.1.md`, `HANDOFF_5.5.0.md`, `PREP_5.4.md`) — dérive
   préexistante, signalée mais non corrigée ici (voir §6.1).
3. Le golden test `test_memory_engine_does_not_exist_yet` est délibérément
   conçu pour échouer dès que 5.5.2B créera `memory/engine.py` — c'est
   voulu (garde-fou de périmètre), mais il faudra le retirer/adapter
   explicitement au moment de 5.5.2B plutôt que d'être surpris par un test
   rouge.
4. `UnknownComponentPolicy` reste instanciable directement via le
   constructeur Pydantic (aucun verrou structurel n'empêche de contourner
   `.build()`) — conforme au contrat ÉTAPE 4.3 §1, qui ne prescrit qu'une
   convention d'usage pour `decision/engine.py`, pas une restriction
   Pydantic. Documenté explicitement dans la docstring et testé (test
   `test_unknown_component_policy_direct_pydantic_construction_still_possible_but_not_used`).

## 10. Verdict

🟢 **Code complet, conforme au contrat, validé mécaniquement.**

335 tests passés (dont les 46 nouveaux de 5.5.1), mypy propre sur 46
fichiers, ruff check corrigé (1 erreur UP037, fix appliqué). Aucune
divergence identifiée entre le contrat (§10 ÉTAPE 4.2 + §1 ÉTAPE 4.3) et
l'implémentation. Périmètre strictement respecté (§8), confirmé
indépendamment par `git status --short`/`git diff --stat` réels côté
opérateur. Les 7 décisions de 5.5.2A restent intactes. Seule réserve
résiduelle : re-confirmer `ruff check .` après application du fix UP037
(non re-exécuté mécaniquement, voir §9.1).

## 11. Proposition de prochaine étape

Ne pas enchaîner automatiquement sur 5.5.2A. Suggestion, sous réserve de ta
validation :
1. Appliquer le fichier `memory/types.py` corrigé (UP037) fourni, ré-exécuter
   `ruff check .` pour confirmer 0 erreur, puis commit/push de 5.5.1 si tu le
   souhaites (aucun commit n'a été fait par moi).
2. Sur validation explicite, ouvrir 5.5.2A (design/décisions du moteur,
   tranchant R-5.5-1, R-5.5-2, R-5.5-5, R-5.5-6 avant tout code — même
   format que `DECISIONS_5.4.2A.md`).

Aucun commit, aucun push effectué de mon côté. J'attends ta validation.
