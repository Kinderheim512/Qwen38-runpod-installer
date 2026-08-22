# HANDOFF — ÉTAPE 5.4.1 — Compatibility Schemas

## 1. Objectif

Implémenter uniquement les schémas purs du Compatibility Engine
(`compatibility/types.py`), exactement tels que définis par le contrat
ÉTAPE 4.2 §9, sans élargir le périmètre identifié dans
`docs/handoffs/PREP_5.4.md` (en particulier PREP-5.4-01 : Compatibility
Engine ne prend ni `HardwareProfile` ni `QuantizationDescriptor` en
entrée). Aucun moteur (`compatibility/engine.py`) n'est implémenté à
cette sous-étape.

## 2. Base Git

Cette sous-étape a été réalisée dans mon environnement d'audit (sandbox
Claude), qui n'a pas d'accès réseau vers GitHub. Le contenu de base utilisé
est celui déjà vérifié bit-identique à `origin/main` lors de PREP_5.4.md §1
(commit `3c1b6e4`, plus le commit de clôture 5.3A dont le contenu a été
vérifié identique à `408d140`). Cette sous-étape n'a **pas** vérifié en
direct `HEAD = 408d140` sur GitHub — même réserve méthodologique que
`PREP_5.4.md` §1.

## 3. Fichiers créés

- `qwen38_installer/compatibility/types.py` (131 lignes) — les 4 types
  du contrat ÉTAPE 4.2 §9 : `CompatibilityVerdict`, `CompatibilityReason`,
  `CompatibilityEvidence`, `CompatibilityResult`.
- `tests/unit/compatibility/__init__.py` (vide, même convention que
  `tests/unit/hardware/__init__.py`).
- `tests/unit/compatibility/test_types.py` (305 lignes, 27 tests) —
  couvre les 8 catégories demandées : valeurs de `CompatibilityVerdict`,
  construction de chaque type, validation Pydantic, sérialisation/
  désérialisation, absence de champ prix, absence de configuration stricte
  non justifiée.
- `tests/golden/test_compatibility_non_responsibility.py` (170 lignes,
  6 tests) — vérification structurelle des dépendances (analyse `ast`,
  même patron que `test_hardware_non_responsibility.py`).

## 4. Fichiers modifiés

- `qwen38_installer/compatibility/__init__.py` — était vide, expose
  désormais les 4 types (`__all__`), avec une docstring de périmètre.

Aucun autre fichier n'a été modifié. Confirmé par `git diff --name-only`
(§11 ci-dessous) : `core/`, `registry/`, `hardware/`, `decision/`,
`memory/`, `install.sh`, `tests/unit/hardware/`, `tests/unit/registry/`
sont intacts.

## 5. Contrat implémenté

ÉTAPE 4.2 §9, littéralement :

```python
class CompatibilityVerdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    SUPPORTED_UNVERIFIED = "SUPPORTED_UNVERIFIED"
    UNSUPPORTED = "UNSUPPORTED"
    UNKNOWN = "UNKNOWN"

class CompatibilityReason(BaseModel):
    pass_name: str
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

Aucun champ ajouté. `reasons` est resté **sans valeur par défaut** (fidèle
au pseudo-code exact, qui ne montre pas `= []` pour ce champ contrairement
à `CompatibilityEvidence.missing` qui, lui, porte explicitement `= []`
dans le contrat) — un choix de fidélité littérale documenté en §9
ci-dessous plutôt qu'une harmonisation silencieuse des deux champs.

## 6. Dépendances

`compatibility/types.py` n'importe, au sein du projet, que
`qwen38_installer.core.types` (`EvidenceLevel`) — confirmé par le test
golden `test_compatibility_types_module_only_imports_core` (analyse `ast`,
pas une simple relecture visuelle). Aucune dépendance vers `registry.*`,
`hardware.*` (ni schéma ni moteur), `decision`, `memory`, `download`,
`runtime_manager`, `benchmark`, `diagnostics`.

Ceci diffère délibérément de `hardware/profile.py` (zéro dépendance
interne, pas même `core`) : le contrat ÉTAPE 5.4.1 autorise explicitement
`compatibility/types.py` à dépendre de `core.types`, pour réutiliser
`EvidenceLevel` plutôt que créer un second système de preuve — confirmé
par la mission elle-même (« il peut dépendre de core.types »).

## 7. Tests

31 tests au total (27 unitaires + 6 golden — les deux golden tests
`test_compatibility_directory_exists`/`test_compatibility_types_...` sont
comptés une fois chacun ; 6 fonctions de test dans le fichier golden au
total). Couverture exacte des 9 points demandés :

1. 4 valeurs exactes de `CompatibilityVerdict` (+ absence explicite
   d'`INSUFFICIENT_EVIDENCE`).
2. Construction valide/invalide de `CompatibilityReason`.
3. Construction valide/invalide de `CompatibilityEvidence`, y compris le
   défaut `missing=[]` non partagé entre instances.
4. Construction valide/invalide de `CompatibilityResult`, y compris le
   cas `reasons` requis (pas de défaut) et accumulation multi-passes.
5. Validation Pydantic (rejets de valeurs de type incorrect).
6. Sérialisation/désérialisation (`model_dump_json`/`model_validate_json`,
   `model_dump(mode="json")` + `json.dumps` stdlib, vérification que
   l'enum se sérialise comme chaîne brute).
7. Configuration stricte : test qui **documente** que le projet n'utilise
   `extra="forbid"` nulle part ailleurs (vérifié par recherche `grep`
   avant d'écrire ce module — voir §9) plutôt que d'en introduire une
   pour ces 4 types seulement.
8. Absence de champ prix/coût (paramétré sur les 4 types).
9. Dépendance architecturale (test golden dédié, analyse `ast`, pas
   seulement une lecture visuelle des imports).

## 8. Validation pytest / ruff / mypy

**NOT AVAILABLE dans cet environnement.** Nouvelle tentative
(`pip install pydantic pytest ruff mypy PyYAML --break-system-packages`)
juste avant cette sous-étape : échec, toujours aucun accès réseau sortant
(`ModuleNotFoundError: No module named 'pydantic'` confirmé après
tentative d'installation). Conformément à la consigne (« ne pas simuler
leur réussite »), aucun résultat de test n'est rapporté comme exécuté.

Ce qui a été fait à la place :
- Vérification de syntaxe Python réelle sur les 4 fichiers créés/modifiés
  (`ast.parse` — confirmé sans erreur pour chacun).
- Revue manuelle ligne par ligne du contrat ÉTAPE 4.2 §9 comparé au code
  produit, champ par champ.
- Vérification manuelle du raisonnement Pydantic v2 pour les points
  délicats (mutable default `missing: list[str] = []` : Pydantic v2 copie
  les défauts mutables par instance, contrairement aux `dataclasses`
  stdlib — cohérent avec le même motif déjà utilisé sans incident dans
  `registry/quantizations/schema.py::QuantizationDescriptor.known_issues`).
- Aucune exécution réelle de `pytest`/`ruff`/`mypy` n'a eu lieu — à faire
  avant tout commit réel, sur une machine avec ces outils disponibles
  (ou par vous, sur votre machine Windows, si Python/pytest y sont
  installés).

## 9. Décisions

- **`reasons: list[CompatibilityReason]` sans défaut** (pas de `= []`) —
  fidélité littérale au pseudo-code §9, qui ne montre ce défaut que pour
  `CompatibilityEvidence.missing`, pas pour `CompatibilityResult.reasons`.
  Décision documentée plutôt qu'une harmonisation silencieuse des deux
  champs vers un comportement identique.
- **`pass_name: str` reste une chaîne libre**, pas une énumération —
  fidèle au contrat exact (`str`), les valeurs d'exemple
  (`"version_min"`/`"broken_range"`/`"feature"`) ne sont montrées qu'en
  commentaire dans le pseudo-code §9, pas comme une énumération figée.
- **Pas de `model_config = ConfigDict(extra="forbid")`** — recherche
  exhaustive (`grep -rn "model_config\|ConfigDict\|extra="`) confirmant
  que cette configuration stricte n'est utilisée **nulle part ailleurs**
  dans le projet (`core.types`, `registry.*`, `hardware.profile`).
  Introduire une configuration stricte uniquement pour
  `compatibility/types.py` aurait constitué une incohérence de convention
  non demandée par le contrat §9, qui ne mentionne aucune configuration
  Pydantic particulière pour ces 4 types. Le comportement par défaut de
  Pydantic v2 (`extra="ignore"`) s'applique donc, documenté explicitement
  par un test dédié plutôt que supposé silencieusement.
- **`__init__.py` expose les 4 types via `__all__`**, même convention que
  `hardware/__init__.py` (ÉTAPE 5.3).

## 10. TBD (non résolus intentionnellement à cette sous-étape)

- PREP-5.4-02 (`backend_verdict` : `CompatibilityVerdict` seul ou
  `CompatibilityResult` complet ?) — non résolu, réservé à 5.4.3.
- PREP-5.4-03 (mapping `ModelDescriptor.capabilities` →
  `required_features: list[str]`) — non résolu, aucun mapping créé.
- PREP-5.4-05 (usage réel de `CompatibilityError`) — non résolu, ce type
  n'est ni importé ni utilisé dans `compatibility/types.py` à cette
  sous-étape (réservé à 5.4.2).
- `ExplanationTrace` — non créée, non formalisée (conforme à la consigne
  explicite de cette sous-étape et à PREP_5.4.md §8).

## 11. État Git

```
$ git status
On branch main
Your branch is ahead of 'origin/main' by 1 commit.
Changes not staged for commit:
        modified:   qwen38_installer/compatibility/__init__.py
Untracked files:
        docs/handoffs/PREP_5.4.md
        qwen38_installer/compatibility/types.py
        tests/golden/test_compatibility_non_responsibility.py
        tests/unit/compatibility/

$ git diff --stat
 qwen38_installer/compatibility/__init__.py | 32 ++++++++++++++++++++++++++++++
 1 file changed, 32 insertions(+)

$ git diff --name-only
qwen38_installer/compatibility/__init__.py
```

Aucun commit, aucun push effectué — conforme à la consigne. Le périmètre
des fichiers touchés est strictement celui annoncé en amont : aucun
fichier sous `core/`, `registry/`, `hardware/`, `decision/`, `memory/`, ni
`install.sh`, n'a été modifié.

## 12. Prochaine étape

ÉTAPE 5.4.2 — `compatibility/engine.py` : implémenter
`CompatibilityEngine.check()` selon le pseudo-code exact ÉTAPE 4.2 §9
(3 passes), en tranchant explicitement PREP-5.4-03 (mapping features) et
PREP-5.4-05 (usage de `CompatibilityError`) par une décision documentée.
Dépendances autorisées : `compatibility.types` (cette sous-étape),
`registry.runtimes` (`RuntimeRegistry`, lecture seule), `core.errors`
(`RegistryError`). Ne pas commencer avant validation de ce HANDOFF.

---

### VERDICT

🟡 **COMPLETE WITH ISSUES**

(Complet et fidèle au contrat sur le plan du code et des tests écrits ;
« WITH ISSUES » reflète uniquement l'impossibilité d'exécuter réellement
`pytest`/`ruff`/`mypy` dans cet environnement — aucun défaut de contenu
identifié par la revue manuelle. Une exécution réelle des tests reste
recommandée avant tout commit.)
