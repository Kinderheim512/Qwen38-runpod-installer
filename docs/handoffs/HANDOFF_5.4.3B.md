# HANDOFF_5.4.3B — Retypage `PlanDecision.backend_verdict`

## 1. Référence

Implémente le contrat cible défini dans `docs/handoffs/DESIGN_5.4.3A.md`
§5, validé par l'opérateur avec périmètre resserré (pas de mise à jour de
`compatibility/__init__.py` — Décision A tranchée : reportée/hors
périmètre).

## 2. État Git de départ

**NOT AVAILABLE dans cet environnement** (voir DESIGN_5.4.3A.md §1) : le
zip fourni ne contient pas de `.git`. Aucune commande Git n'a pu être
exécutée réellement. Le contenu de départ a été vérifié cohérent avec le
commit `edfe001` par comparaison de checksums (voir DESIGN_5.4.3A.md §1).

**À vérifier sur la machine avec accès au dépôt réel avant tout commit** :
`HEAD == origin/main == edfe001`, branche `main`, working tree propre.

## 3. Modifications effectuées

### `qwen38_installer/core/deployment_plan.py`
- Import ajouté : `from qwen38_installer.compatibility.types import
  CompatibilityVerdict`.
- `PlanDecision.backend_verdict` : `Any` (avec `Field(description=...)`)
  → `CompatibilityVerdict` (champ requis, sans défaut).
- Docstring de module mise à jour : `backend_verdict` retiré de la liste
  des 3 PLACEHOLDER (n'en reste que 2 : `memory_estimate`, `explanation`),
  section dédiée ajoutée expliquant le retypage 5.4.3 et rappelant
  explicitement qu'aucun appel à `CompatibilityEngine` n'est introduit.
- Docstring de `PlanDecision` mise à jour en conséquence.

### `tests/unit/test_deployment_plan.py`
- Import ajouté : `from qwen38_installer.compatibility.types import
  CompatibilityVerdict`.
- `_minimal_plan_decision()` : `backend_verdict="SUPPORTED"` (chaîne
  factice) → `backend_verdict=CompatibilityVerdict.SUPPORTED` (vraie
  valeur d'enum).
- Docstring de module mise à jour (idem, retrait de `backend_verdict` de
  la liste des champs PLACEHOLDER testés avec valeurs factices).
- Les deux tests de validation existants
  (`test_plan_decision_requires_all_mandatory_fields`,
  `test_deployment_plan_requires_schema_version`) laissés inchangés :
  indépendants de `backend_verdict`.

### `tests/golden/test_core_dependency_isolation.py`
- `ALLOWED_BUSINESS_SCHEMA_MODULES` : ajout de `"compatibility.types"`
  (même mécanisme que `"hardware.profile"`, ÉTAPE 5.3).
- `FORBIDDEN_ENGINE_MODULES_BY_PACKAGE` : ajout de `"compatibility":
  {"compatibility.engine"}` — garantit que `compatibility.engine` reste
  strictement interdit depuis `core/`, symétrique à
  `hardware.detector`/`hardware.probes`.
- `FORBIDDEN_TOP_LEVEL_PACKAGES` : retrait de `"compatibility"` (ne peut
  plus être une interdiction top-level puisque `compatibility.types` est
  désormais partiellement autorisé — même traitement que `"hardware"`,
  absent de cette liste depuis 5.3, protégé uniquement via les deux
  mécanismes ci-dessus).

### Fichiers explicitement non modifiés (périmètre validé)
`qwen38_installer/compatibility/types.py`,
`qwen38_installer/compatibility/engine.py`,
`qwen38_installer/compatibility/__init__.py`, `registry/**`,
`hardware/**`, `pyproject.toml` — confirmé par timestamp inchangé depuis
l'extraction du zip.

## 4. Point architectural vérifié

Aucun appel à `CompatibilityEngine`, ni import de
`qwen38_installer.compatibility.engine`, n'a été introduit dans
`core/deployment_plan.py`. Seul `compatibility.types` (schéma pur) est
importé. `PlanDecision.backend_verdict` reçoit une valeur déjà calculée
par un futur appelant (Decision Engine, ÉTAPE 5.6, non implémenté) — ce
retypage ne construit aucune orchestration.

## 5. Validation

**pytest / ruff check / ruff format --check / mypy : NOT AVAILABLE** dans
cet environnement (pas d'accès réseau, outils non installés — voir
sessions précédentes). Aucun résultat fabriqué.

**Vérification manuelle effectuée en substitut** :
- Syntaxe des 3 fichiers modifiés validée par `python -m py_compile`.
- Logique des 3 tests golden concernés (`test_core_dependency_isolation.py`)
  reproduite manuellement en Python (même algorithme AST que le fichier
  réel, appliqué à `deployment_plan.py` modifié) : aucune violation
  détectée — les imports de `deployment_plan.py`
  (`core.types`, `hardware.profile`, `compatibility.types`) sont tous
  soit internes à `core`, soit dans la liste blanche ; aucun module
  moteur interdit importé.
- Comportement de coercition Pydantic pour l'enum `CompatibilityVerdict`
  (Décision B de DESIGN_5.4.3A.md) : **non vérifié empiriquement**,
  `pydantic` non installé dans cet environnement. `_minimal_plan_decision()`
  utilise désormais directement `CompatibilityVerdict.SUPPORTED` (le
  membre d'enum, pas une chaîne), donc ce point n'affecte pas la
  correction du test existant, mais reste une question ouverte pour
  d'éventuels futurs tests de coercition (§12 de DESIGN_5.4.3A.md, non
  écrits ici — hors du périmètre resserré validé par l'opérateur).

**À exécuter réellement sur la machine avec les outils** :
```
python -m pytest -q
ruff check .
ruff format --check .
mypy
```

## 6. Diff — résumé

3 fichiers modifiés, 0 fichier créé (hors ce HANDOFF), 0 fichier
supprimé. Pas de commit effectué.

## 7. Décisions restées ouvertes (reportées, non tranchées ici)

- **Décision A** (compatibility/__init__.py) : reportée par l'opérateur,
  hors périmètre de 5.4.3B.
- **Décision B** (coercition Pydantic) : non vérifiée empiriquement,
  sans impact sur ce périmètre resserré (voir §5).
- Tests de garde explicites pour `backend_verdict` (§12 de
  DESIGN_5.4.3A.md — valeurs valides/invalides) : non écrits, hors du
  périmètre resserré demandé par l'opérateur pour cette itération.

## 8. Verdict

🟡 **COMPLETE, VALIDATION OUTILS EN ATTENTE** — périmètre strictement
respecté (3 fichiers, aucun fichier hors liste touché, aucun appel
`CompatibilityEngine` introduit dans `core/`), syntaxe validée, logique
des tests golden reproduite manuellement sans violation détectée. Ne peut
pas passer à 🟢 tant que `pytest`/`ruff`/`mypy` n'ont pas tourné
réellement sur la machine avec accès aux outils et au dépôt réel.

Aucun commit. Aucun push.
