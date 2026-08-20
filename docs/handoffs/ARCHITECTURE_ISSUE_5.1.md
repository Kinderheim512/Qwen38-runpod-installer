# ARCHITECTURE_ISSUE_5.1 — DeploymentPlan référence des types hors périmètre de `core`

## Problème

Le contrat **ÉTAPE 4.2 §12** définit `DeploymentPlan`/`PlanDecision` avec des
champs directement typés sur des classes qui n'appartiennent PAS à `core/` :

- `DeploymentPlan.hardware_snapshot: HardwareProfile` (module `hardware/`)
- `DeploymentPlan.memory_estimate: MemoryEstimate` (module `memory/`)
- `DeploymentPlan.explanation: "ExplanationTrace"` (module `diagnostics/`,
  déjà noté en forward-reference string dans le pseudo-code original)
- `PlanDecision.backend_verdict: CompatibilityVerdict` (module `compatibility/`)

Or l'**ÉTAPE 5.1** (celle-ci) :

1. Interdit explicitement d'implémenter `HardwareProfile complet`, le
   Compatibility Engine, le Memory Engine, Diagnostics (§3).
2. Impose, en règle **CRITIQUE** (§32), que `core` ne dépende **d'aucun**
   sous-package métier (`hardware`, `compatibility`, `memory`, `diagnostics`,
   etc.) — dans les deux sens : ni import réel, ni — par extension — un champ
   Pydantic dont le type ne peut être résolu qu'en important ces modules.

Ces deux contraintes sont individuellement légitimes, mais **incompatibles
entre elles** pour implémenter `DeploymentPlan` à 100 % de son contrat
ÉTAPE 4.2 §12 dans le périmètre strict de 5.1.

## Preuve que ce n'est pas une contradiction dans l'architecture ÉTAPE 4.2/4.3 elle-même

ÉTAPE 4.2 §37 (« Ordre d'implémentation pour l'ÉTAPE 5 ») liste, comme étape 2
d'un seul bloc :

> 2. **Schemas** (Pydantic : `HardwareProfile`, `ModelDescriptor`,
> `RuntimeDescriptor`, `QuantizationDescriptor`, `DeploymentPlan`,
> `MemoryEstimate`, `CompatibilityResult`, `BenchmarkRecord`) — contrats avant
> logique.

C'est-à-dire que le document de référence prévoyait que `DeploymentPlan`
**et** `HardwareProfile`/`MemoryEstimate`/`CompatibilityResult` seraient codés
**dans la même vague**, avant les moteurs (Compatibility Engine, Memory
Engine, etc., qui arrivent aux items 4/5/6). La tension n'existe que parce que
le découpage en `5.0`/`5.1`/`5.2`/... (introduit après ÉTAPE 4.3, propre à
l'orchestration de ce projet en plusieurs conversations Claude) a scindé cette
vague unique « Schemas » en deux étapes séparées : `5.1` (Core Types +
DeploymentPlan) et une étape ultérieure (`5.2`+, Registry puis sans doute
Compatibility/Memory) qui devra fournir `HardwareProfile`/`MemoryEstimate`/
`CompatibilityVerdict`.

**Ce n'est donc pas une contradiction entre ÉTAPE 4.2 et ÉTAPE 4.3** (aucune
divergence entre ces deux documents sur ce point), mais un effet de bord du
séquencement en sous-étapes plus fines que prévu par le document de référence.

## Impact

Sans résolution, `DeploymentPlan` ne peut pas être :
- importé sans violer l'indépendance de `core` (si les vrais types sont
  importés), **ou**
- réellement instanciable/testable (si les 4 champs restent en forward
  reference `"HardwareProfile"` etc. non résolue — Pydantic v2 lève alors
  `PydanticUndefinedAnnotation` dès la première tentative d'instanciation, ce
  qui empêche tous les tests requis par ÉTAPE 5.1 §29 : création complète,
  sérialisation, désérialisation).

## Options considérées

1. **Importer réellement `HardwareProfile`/`MemoryEstimate`/
   `CompatibilityVerdict`/`ExplanationTrace` depuis `core/`.**
   Rejeté : viole directement la règle CRITIQUE §32 et nécessiterait
   d'implémenter ces modules eux-mêmes ou des stubs métier dans `hardware/`
   etc., ce qui viole aussi l'interdiction explicite §3.

2. **Utiliser des forward references Pydantic non résolues
   (`hardware_snapshot: "HardwareProfile"`).**
   Rejeté : le module serait importable mais aucune instance ne pourrait être
   construite (`PydanticUndefinedAnnotation` à la validation), ce qui rend
   impossible de satisfaire ÉTAPE 5.1 §19/§22/§29 (DeploymentPlan doit être
   un modèle Pydantic réellement testable : création, sérialisation,
   désérialisation).

3. **Retarder complètement `DeploymentPlan` à une étape ultérieure (5.2+),
   ne rien livrer en 5.1 pour ce fichier.**
   Écarté comme option par défaut : contredit l'objectif explicite de 5.1
   (§2 : « À la fin de 5.1, DeploymentPlan doit être réellement utilisable »)
   et les critères de réussite §44. Resterait l'option de repli si aucune
   des solutions ci-dessous n'était acceptée.

4. **[RETENUE] Typer les 4 champs bloquants en `Any`, avec `Field(description=...)`
   explicite marquant chacun comme PLACEHOLDER, à retyper vers la vraie classe
   dès que le module correspondant existe.**
   Préserve : tous les noms de champs, leur position, leur cardinalité
   (obligatoire/optionnel), et permet une implémentation, une sérialisation et
   des tests réels dès 5.1 pour 100 % du reste du contrat (`plan_id`,
   `created_at`, `installer_version`, `decision.*` sauf `backend_verdict`,
   `ports`, `storage_paths`, `environment_variables`, `validation_plan`,
   `benchmark_plan`, `fallback_history`). Ne préempte aucune décision sur la
   forme finale de `HardwareProfile`/`MemoryEstimate`/`CompatibilityVerdict`/
   `ExplanationTrace` (contrairement à l'option d'un stub Pydantic complet, qui
   figerait implicitement une structure avant l'étape censée la définir).

## Recommandation

Option 4, retenue et implémentée dans `core/deployment_plan.py` (commentaires
`# PLACEHOLDER` sur chaque champ concerné). C'est une **décision de tooling
pour ne pas bloquer 5.1**, PAS une décision sur la structure finale de
`HardwareProfile`/`MemoryEstimate`/`CompatibilityVerdict`/`ExplanationTrace` —
celle-ci reste entièrement à faire lors de l'étape qui implémentera ces
modules (`hardware/`, `memory/`, `compatibility/`, `diagnostics/`).

## Décision requise (à confirmer explicitement à/avant l'ÉTAPE 5.2+)

Quand `HardwareProfile`, `MemoryEstimate`, `CompatibilityVerdict` et
`ExplanationTrace` seront implémentés :

1. Retyper les 4 champs PLACEHOLDER de `core/deployment_plan.py` vers les
   vraies classes.
2. À ce moment, `core/deployment_plan.py` cessera d'être indépendant de
   `hardware/`, `memory/`, `compatibility/`, `diagnostics/` — **ce qui
   recréera la tension avec la règle §32 « core est la couche la plus basse »**,
   sauf si une des deux stratégies suivantes est explicitement choisie (à
   trancher à ce moment-là, PAS anticipé ici) :
   - **(a)** Assouplir/clarifier la règle §32 pour permettre à
     `core/deployment_plan.py` spécifiquement de dépendre des schémas (pas
     des moteurs) des modules métier — cohérent avec la lecture « `core` =
     tout ce qui ne dépend d'aucun moteur métier », plutôt que « `core` = rien
     en dehors de `core/` ».
   - **(b)** Déplacer `DeploymentPlan` hors de `core/` vers un nouveau module
     dédié (ex. `deployment/plan.py`) qui, lui, peut légitimement dépendre de
     `hardware/`, `memory/`, `compatibility/`, `diagnostics/` — `core/`
     resterait alors composé uniquement de `types.py`, `errors.py`,
     `events.py`, `state_machine.py`.

Ce choix n'est délibérément PAS fait maintenant (ÉTAPE 5.1 §46 : « NE PAS
prendre une décision architecturale silencieusement »). Il doit être discuté
et tranché explicitement lors de l'étape qui implémentera le premier des
quatre modules bloquants.
