# HANDOFF — ÉTAPE 5.4.2B — `compatibility/engine.py`

## 1. État Git

**Non inspectable localement** : l'archive source fournie
(`Qwen38-runpod-installer-main.zip`) ne contient aucun répertoire `.git` —
confirmé par `git status` échouant avec `fatal: not a git repository`
dans cet environnement. Aucune commande `git log`/`git branch`/
`git rev-parse` n'a donc pu être exécutée par moi-même sur ce dépôt.

**État Git externe fourni par l'opérateur avant implémentation** (message
utilisateur, sortie de commandes exécutées directement sur le dépôt
Windows) :

```
HEAD = origin/main = 71d80eb5ab0bd3a2e8ddc98ffff1e64c2556c9ea
Branch: main
Working tree: clean
71d80eb feat(compatibility): add compatibility schemas (ETAPE 5.4.1)
408d140 docs(5.3): close hardware detection with audit
3c1b6e4 feat(hardware): implement hardware detection
ed77524 feat(registry): establish verified 5.2 baseline
```

Conformément à l'instruction explicite reçue : *"Git was not locally
inspectable because the supplied snapshot contained no .git directory.
Repository state was externally verified from the official Windows
repository output supplied before implementation."* Le contenu du
snapshot (présence de `compatibility/types.py`,
`tests/unit/compatibility/test_types.py`,
`tests/golden/test_compatibility_non_responsibility.py`, absence
préalable de `compatibility/engine.py`) est cohérent avec cet état
déclaré.

## 2. Fichiers créés

- `qwen38_installer/compatibility/engine.py` (528 lignes) —
  `CompatibilityEngine` (3 passes + agrégation, selon DECISIONS_5.4.2A.md).
- `tests/unit/compatibility/test_engine.py` (569 lignes, 41 fonctions de
  test, dont une paramétrée à 4 valeurs et une à 2 valeurs → 45 exécutions
  de test au total).
- `docs/handoffs/HANDOFF_5.4.2B.md` (ce fichier).

## 3. Fichiers modifiés

**Aucun.** Confirmé par une recherche de fichiers plus récents que
`compatibility/types.py` (hors les deux fichiers créés ci-dessus) :
résultat vide. `compatibility/types.py`, le test golden,
`registry/`, `hardware/`, `core/`, `core/deployment_plan.py` et
`pyproject.toml` sont intacts.

## 4. Architecture implémentée

`CompatibilityEngine.__init__(self, runtime_registry: RuntimeRegistry)` +
`check(runtime_name, runtime_version_or_commit, model, required_features) -> CompatibilityResult`,
strictement conforme à la signature de DECISIONS_5.4.2A.md §17.

Séquence exacte (§4 du brief) :

1. **Validation d'entrée** — `runtime_version_or_commit` vide/`None` →
   `CompatibilityError(code="COMPATIBILITY_INVALID_INPUT")` ; tout nom de
   `required_features` absent de `SupportedFeatures.model_fields` →
   `CompatibilityError(code="COMPATIBILITY_UNKNOWN_FEATURE")` — les deux
   **avant** le lookup Registry.
2. **Lookup Registry** — `self._runtime_registry.get_runtime(runtime_name)`,
   aucune interception de `RegistryError`.
3. **PASSE 1 (version_min)** — si `runtime_version_or_commit` respecte
   `^\d+(\.\d+)*$` : comparaison par tuple contre `min_version`. Sinon :
   égalité stricte de chaîne contre `min_known_good_commit`.
4. **PASSE 2 (broken_range)** — uniquement si traité comme commit ; une
   `CompatibilityReason` par `BrokenRange`, jamais une seule raison
   globale.
5. **PASSE 3 (features)** — itération dans l'ordre exact de
   `required_features`, une raison par entrée (doublons inclus).
6. **Agrégation** — `max(..., key=_SEVERITY.get)` sur l'ensemble des
   contributions des 3 passes (`UNSUPPORTED > UNKNOWN >
   SUPPORTED_UNVERIFIED > SUPPORTED`), `SUPPORTED` par défaut si aucune
   contribution.
7. **Construction de `CompatibilityResult`** — `evidence.evidence_level`
   dérivé exclusivement du verdict final (table Décision 7) ; `missing`
   = union dédupliquée (ordre de première apparition) des `missing` de la
   cohorte gagnante ; `source` = valeur commune si unique dans la cohorte,
   sinon `None` ; `checked_at` = horodatage ISO 8601 UTC produit par le
   moteur lui-même (`datetime.now(UTC).isoformat()`), conformément à la
   docstring `compatibility/types.py::CompatibilityResult.checked_at`
   ("produit par l'appelant").

## 5. Décisions appliquées (toutes conformes à DECISIONS_5.4.2A.md, aucune
   réinterprétée)

- **Décision 1 (Registry)** : `get_runtime()` appelé directement, aucun
  `Protocol`.
- **Décision 2 (version)** : motif `^\d+(\.\d+)*$`, seul critère ; tuple
  d'entiers complété à droite par des zéros ; `min_version=None` → aucune
  raison ; `min_version` non comparable → `UNKNOWN`,
  `missing=["parseable_min_version"]`.
- **Décision 3 (commits)** : égalité stricte uniquement, jamais
  d'ancestralité inventée ; `min_known_good_commit=None` → aucune raison ;
  différent → `UNKNOWN`, `missing=["commit_ancestry_data"]`.
- **Décision 4 (broken ranges)** : chaque `BrokenRange` évaluée
  indépendamment, une raison par plage ; `p2_verdict` = pire cas parmi les
  plages ; jamais de faux `SUPPORTED`.
- **Décision 5 (features)** : `feature_name in SupportedFeatures.model_fields`
  vérifié **avant** tout `getattr` ; feature structurellement non
  comparable (détectée par `isinstance(..., ValueWithConfidence)`, donc
  généralisée au-delà du seul nom `kv_cache_quant`) → `UNKNOWN`,
  `missing=["boolean_feature_check"]`, jamais `AttributeError`.
- **Décision 6 (model)** : `model: ModelDescriptor` accepté par la
  signature, jamais déréférencé — aucun mapping `capabilities` →
  `required_features`.
- **Décision 7 (EvidenceLevel)** : table appliquée exclusivement au
  verdict final agrégé.
- **Décision 8 (erreurs)** : `CompatibilityError` uniquement pour
  `COMPATIBILITY_INVALID_INPUT`/`COMPATIBILITY_UNKNOWN_FEATURE` ;
  `RegistryError` jamais interceptée (aucun bloc `except` dans tout le
  fichier — confirmé par analyse `ast`, voir §9) ; aucune exception
  catch-all.
- **Décision 9 (ordre)** : `required_features` itéré tel quel, aucun tri
  ni déduplication.
- **Décision 10 (DeploymentPlan)** : `core/deployment_plan.py` non touché.
- **Décision 11 (agrégation verdicts)** : table `_SEVERITY` identique à
  celle du document, appliquée uniformément aux 4 niveaux (multi-range,
  multi-feature, inter-passes, finale).
- **Décision 12 (agrégation evidence)** : cohorte gagnante = sous-
  vérifications dont le verdict == verdict final ; `missing` = union
  ordonnée ; `source` = valeur commune ou `None`.

## 6. Convention `CompatibilityEvidence.source` (choisie par 5.4.2B, §24
   point 4 de DECISIONS_5.4.2A.md — la règle d'agrégation elle-même
   restait déjà fixée)

| Sous-vérification | Convention |
|---|---|
| `version_min`, branche version (`min_version`) | `"registry:runtime.min_version"` |
| `version_min`, branche commit (`min_known_good_commit`) | `"registry:runtime.min_known_good_commit"` |
| `broken_range`, correspondance exacte (`UNSUPPORTED`) | `broken_range.source` — valeur réelle déclarée par le Registry (imposé littéralement par la Décision 4 : « source = r.source »), jamais un chemin synthétique |
| `broken_range`, plage non vérifiable (`UNKNOWN`) | `None` — aucune source spécifiée par la Décision 4 pour ce cas |
| `feature`, `ValueWithConfidence` connue (tous verdicts) | `feature_value.source` — valeur réelle déclarée par le Registry, même principe que `BrokenRange.source` (c'est l'unique autre champ Registry qui porte explicitement sa provenance) |
| `feature`, structurellement non comparable (ex. `kv_cache_quant`) | `"registry:runtime.supported_features.{feature_name}"` — pas de champ `source` disponible sur un `list[str]` |

Ce choix privilégie systématiquement la provenance réellement déclarée
par le Registry (`BrokenRange.source`, `ValueWithConfidence.source`)
quand un tel champ existe, et un chemin synthétique stable uniquement
quand il n'existe pas (`min_version`/`min_known_good_commit`, chaînes
brutes sans champ de provenance dédié ; features structurellement non
comparables, qui n'ont pas de `ValueWithConfidence.source`). Documenté
ici comme demandé par §24 point 4 ; la *règle d'agrégation* de ces
sources en un `CompatibilityEvidence.source` final reste inchangée
(Décision 12).

## 7. Tests ajoutés

41 fonctions de test (45 exécutions avec paramétrage) dans
`tests/unit/compatibility/test_engine.py`, couvrant explicitement chaque
point de DECISIONS_5.4.2A.md §22 :

- A-D : version comparable ≥/< min, absente, non comparable + cas
  `1.2 == 1.2.0` + reconnaissance commit pour `v1.2`/`1.2-rc1`/`fc0fe40`/
  `abcdef` + ambiguïté purement numérique assumée comme version.
- E-F : commit == / != `min_known_good_commit`, absence de borne.
- G-K : ranges vides, `start_commit` exact, `end_commit` exact, aucune
  correspondance, mélange `UNSUPPORTED`+`UNKNOWN` sur plusieurs ranges +
  cas PASSE 2 non applicable en traitement "version".
- L-Q : feature `True` documentée, `False`, `ESTIMATED`, confidence
  `UNKNOWN`, nom inconnu (`CompatibilityError`), `kv_cache_quant` sans
  `AttributeError`.
- Ordre et doublons de `required_features`.
- Les 6 exemples obligatoires de la table d'agrégation (Décision 11) +
  cas de base (aucune contrainte) + combinaison des 3 passes
  simultanément.
- Agrégation `CompatibilityEvidence` : source identique conservée,
  sources distinctes → `None`, union ordonnée de `missing`, exclusion des
  sous-vérifications hors cohorte gagnante.
- `RegistryError` propagée sans modification (code `REGISTRY_NOT_FOUND`).
- Entrée invalide (`""`/`None`) → `CompatibilityError`.
- Validation des features exécutée avant le lookup Registry (testé avec
  un runtime absent + une feature invalide simultanément).
- `checked_at` est une chaîne ISO 8601 round-trippable.

## 8. Validation

### pytest / ruff / mypy

**NOT AVAILABLE dans cet environnement** — même limitation que
HANDOFF_5.4.1.md §8 : aucun accès réseau sortant (`pip install pydantic
pytest ruff mypy` échoue avec `ModuleNotFoundError`/absence de
distribution). Aucun résultat de ces trois outils n'est rapporté comme
exécuté par eux-mêmes.

### Ce qui a été fait à la place — allant au-delà de HANDOFF_5.4.1.md

En plus de la vérification de syntaxe (`ast.parse`, sans erreur sur les
deux fichiers) et de la revue manuelle ligne par ligne contre les 12
décisions, j'ai construit **un shim minimal fait main** reproduisant
juste assez de `pydantic.BaseModel`/`Field`/`ValidationError` et de
`pytest.raises`/`pytest.mark.parametrize` (fichiers dans
`/home/claude/shim/`, hors du dépôt — jamais commités, jamais copiés
dans l'arborescence livrée) pour **réellement exécuter** `engine.py`,
`registry/runtimes/schema.py`, `registry/models/schema.py`,
`core/types.py`, `core/errors.py`, le test golden existant et
l'intégralité de `test_engine.py` dans cet environnement sans réseau.

**Ce n'est PAS pytest ni la vraie bibliothèque pydantic** — c'est un
harnais de test artisanal, potentiellement imparfait sur des détails de
validation Pydantic non reproduits (ex. coercion de types stricte,
sérialisation JSON — non nécessaires pour exécuter la logique de
`engine.py`, qui ne fait ni l'un ni l'autre). Il ne remplace pas une
exécution réelle de la suite avant commit. Résultat de cette exécution
manuelle :

```
Collected: 41 test functions
PASSED: 45
FAILED: 0
```

Test golden existant, exécuté via le même shim, sans aucune modification
de son code :

```
PASS test_compatibility_directory_exists
PASS test_compatibility_package_never_imports_forbidden_business_packages
PASS test_compatibility_package_never_imports_hardware_engines_even_if_hardware_allowed_later
PASS test_compatibility_public_api_has_no_decision_or_download_functions
PASS test_compatibility_types_has_no_price_or_hardware_fields
PASS test_compatibility_types_module_only_imports_core

6 passed, 0 failed
```

`tests/unit/compatibility/test_types.py` n'a **pas** été exécuté via ce
shim (il utilise `model_dump_json`/`model_validate_json`/`json.dumps`,
non reproduits par le shim minimal — effort jugé disproportionné puisque
`types.py` n'a pas été modifié à cette sous-étape). Sa non-régression
repose sur le fait que ce fichier n'a subi aucune modification (§3).

### ruff — vérification manuelle des règles applicables

- Longueur de ligne (100, `[tool.ruff]`) : vérifiée par `awk` sur les deux
  fichiers — 0 dépassement après une correction (une ligne à 108
  caractères reformatée).
- Pas de tabulations.
- Imports triés/groupés à la main dans le style déjà utilisé par
  `types.py`/`schema.py` (stdlib, puis `qwen38_installer.*` — cohérent
  avec `select = ["E","F","I","UP","B","SIM"]`, règle `I` = isort).
- Aucun bloc `except` dans `engine.py` (vérifié par analyse `ast`,
  §9 ci-dessous) — cohérent avec Décision 8 (« pas de catch-all »).

### mypy — vérification manuelle

Signatures entièrement typées (`RuntimeRegistry`, `ModelDescriptor`,
`list[str]`, `CompatibilityResult`, etc.), cohérentes avec le style
`disallow_untyped_defs = false` mais explicite déjà en vigueur dans
`types.py`/`registry/*/schema.py`. Non exécuté réellement (mypy
indisponible).

## 9. Vérification golden / imports (AST)

Analyse `ast` dédiée (script exécuté manuellement, reproduisant la
logique exacte de `test_compatibility_package_never_imports_forbidden_business_packages`) :

```
imported qwen38_installer subpackages: ['compatibility', 'core', 'registry']
forbidden hit: set()
hardware engine modules hit: set()
```

Liste complète des imports de `engine.py` :

```
from qwen38_installer.compatibility.types import (CompatibilityEvidence,
    CompatibilityReason, CompatibilityResult, CompatibilityVerdict)
from qwen38_installer.core.errors import CompatibilityError
from qwen38_installer.core.types import Confidence, EvidenceLevel, ValueWithConfidence
from qwen38_installer.registry.models.schema import ModelDescriptor
from qwen38_installer.registry.runtimes.registry import RuntimeRegistry
from qwen38_installer.registry.runtimes.schema import RuntimeDescriptor, SupportedFeatures
```

Strictement un sous-ensemble de la liste autorisée §18 de
DECISIONS_5.4.2A.md. Aucun import `hardware.*`, `decision.*`, `memory.*`,
ni aucun autre package de la liste interdite §19. Le test golden réel
(non modifié) confirme ce résultat (§8 ci-dessus).

## 10. git diff --stat / git status

**Non disponible** (§1 — pas de `.git` dans le snapshot). Équivalent
produit manuellement par comparaison d'horodatage de fichiers (aucun
fichier existant du snapshot n'a une date de modification postérieure à
sa date d'extraction, hormis les deux fichiers créés) :

```
Created (not in original snapshot):
  qwen38_installer/compatibility/engine.py    | 528 lignes
  tests/unit/compatibility/test_engine.py     | 569 lignes
  docs/handoffs/HANDOFF_5.4.2B.md             | (ce fichier)

Modified: (aucun)
```

## 11. Problèmes rencontrés

Aucune contradiction détectée entre le code réel et
DECISIONS_5.4.2A.md — je n'ai donc pas eu à invoquer la clause d'arrêt
(§21 de l'instruction : « si le code réel contredit
DECISIONS_5.4.2A.md, STOP »). Deux points nécessitaient un choix non
totalement explicite dans DECISIONS_5.4.2A.md (documentés comme des
décisions locales, pas des contradictions) :

1. **Ordre d'évaluation `confidence == UNKNOWN` vs `value is False`
   dans la table de la Décision 7** : le document liste les 4 conditions
   comme une liste plate, pas un arbre de décision explicite. J'ai choisi
   l'ordre `UNKNOWN → False → ESTIMATED → True` — cohérent avec
   l'invariant `ValueWithConfidence.model_post_init` (`confidence ==
   UNKNOWN` implique `value is None`), donc le seul ordre qui ne masque
   jamais un cas par un autre.
2. **Cas résiduel `value is None` avec une `confidence` connue autre que
   `UNKNOWN`/`ESTIMATED`** (ex. `CONFIRMED` mais `value=None`) : non
   couvert explicitement par DECISIONS_5.4.2A.md. Traité comme `UNKNOWN`
   avec `missing=["feature_confidence_data"]`, par prudence (ne jamais
   deviner un verdict positif/négatif que le contrat ne justifie pas).
   Documenté en docstring de `_contribution_for_feature`.

## 12. Limites

- Validation pytest/ruff/mypy réelle non effectuée (indisponibilité
  réseau, §8) — le shim maison donne une forte confiance comportementale
  mais **ne remplace pas** une exécution réelle avant commit.
- `tests/unit/compatibility/test_types.py` non ré-exécuté (§8) — aucune
  raison de régression puisque `types.py` n'a pas été touché, mais non
  vérifié positivement par ce Claude à cette sous-étape.
- État Git non vérifié indépendamment (§1), accepté comme donnée externe
  conformément à l'instruction explicite reçue.
- Le format `source` (§6) est un choix de 5.4.2B parmi plusieurs
  raisonnables (privilégier le champ de provenance réel du Registry
  quand il existe) — documenté pour audit futur, pas prescrit
  littéralement par DECISIONS_5.4.2A.md au-delà de la Décision 4
  (`BrokenRange.source`).

## 13. Prochaine étape

ÉTAPE 5.4.3 — retypage de `PlanDecision.backend_verdict` (`Any` →
`CompatibilityVerdict`, recommandation déjà documentée en Décision 10 de
DECISIONS_5.4.2A.md). **Non commencée**, conformément à la consigne
explicite. Ne pas commencer avant validation de ce HANDOFF.

---

### VERDICT

🟡 **COMPLETE WITH ISSUES**

Code et tests complets, fidèles à toutes les décisions de
DECISIONS_5.4.2A.md, aucune contradiction rencontrée, exécution réelle
(via un shim maison, pas la vraie pydantic/pytest) sans échec sur les 45
cas de test + les 6 tests golden existants inchangés. « WITH ISSUES »
reflète uniquement l'absence d'exécution par les outils réels
(pytest/ruff/mypy) et de `test_types.py`, pas un défaut de contenu connu
— une exécution réelle sur une machine avec ces outils reste recommandée
avant tout commit.
