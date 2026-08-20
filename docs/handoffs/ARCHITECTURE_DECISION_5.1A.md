# ARCHITECTURE DECISION — DEPLOYMENT PLAN

*Étape : 5.1A — décision architecturale préparatoire (pas de code produit).*
*Référence du problème : `docs/handoffs/ARCHITECTURE_ISSUE_5.1.md`.*

## 1. Problème

`DeploymentPlan` (et `PlanDecision`) sont actuellement implémentés dans
`qwen38_installer/core/deployment_plan.py` avec 4 champs typés `Any`
(PLACEHOLDER) : `hardware_snapshot`, `memory_estimate`, `explanation`,
`PlanDecision.backend_verdict`. Le contrat ÉTAPE 4.2 §12 les type directement
sur des classes qui n'existent pas encore et qui appartiennent à des
sous-packages métier (`hardware/`, `memory/`, `compatibility/`,
`diagnostics/`). La règle « CRITIQUE » ÉTAPE 5.1 §32 (« `core` ne dépend
d'aucun module métier ») interdit d'importer ces classes depuis `core/`. Il
faut décider, avant que 5.2+ ne commence à implémenter ces classes, où
`DeploymentPlan` doit réellement vivre et comment la tension doit être
résolue durablement.

## 2. Contrat existant

ÉTAPE 4.2 §12 (pseudo-code, en-tête `# core/deployment_plan.py`) :

```
DecisionField[T]      { value, source }
PlanDecision           { backend, backend_version_or_commit,
                          backend_verdict: CompatibilityVerdict,
                          model_id, model_revision, quantization_id,
                          context, kv_cache_dtype, mtp_enabled,
                          vision_enabled, tensor_parallel, gpu_indices }
FallbackAttempt        { attempted_plan_summary, failure_reason, timestamp }
DeploymentPlan(SchemaVersioned)
                        { plan_id, created_at, installer_version,
                          hardware_snapshot: HardwareProfile,
                          decision: PlanDecision,
                          memory_estimate: MemoryEstimate,
                          explanation: "ExplanationTrace",
                          ports, storage_paths, environment_variables,
                          validation_plan, benchmark_plan, fallback_history,
                          + from_candidate/save/load/compare/export }
```

Point important, souvent oublié : sur les 4 champs qui posent problème
aujourd'hui, **3 sont typés directement** sur la classe concrète
(`HardwareProfile`, `MemoryEstimate`, `CompatibilityVerdict`) — seul
`explanation` est déjà écrit en **forward reference string**
(`"ExplanationTrace"`) *dans le pseudo-code original de l'ÉTAPE 4.2*. Cela
montre que les auteurs de l'ÉTAPE 4.2 avaient déjà anticipé un problème
d'ordre pour `ExplanationTrace` spécifiquement (module `diagnostics/`, très
tardif dans la roadmap — item 15/17 de §37), mais pas pour les 3 autres, qui
étaient prévus dans la même vague d'implémentation que `DeploymentPlan`
elle-même (voir §9 ci-dessous).

## 3. Contraintes architecturales

- **Arborescence figée** (ÉTAPE 4.2 §2, confirmée ÉTAPE 4.3, listée comme
  « contrat figé, ne pas rouvrir sans justification » dans
  `docs/PROJECT_STATE.md`) : `core/deployment_plan.py` est explicitement le
  chemin du fichier. Aucune sous-arborescence (`core/schemas/`,
  `core/contracts/`) n'est prévue par ce contrat.
- **Règle d'indépendance de `core`** (ÉTAPE 5.1 §32, citée « C'est CRITIQUE ») :
  `core` ne doit importer aucun sous-package métier.
  **Recherche effectuée dans ÉTAPE 4.2 et ÉTAPE 4.3** (`grep` exhaustif sur
  « indépend », « couche la plus basse », « basse couche », « fondamental » →
  **zéro occurrence dans les deux documents**). Cette règle n'existe donc
  **nulle part dans les documents de référence** — elle a été introduite
  uniquement par le brief opérationnel de l'ÉTAPE 5.1 elle-même (« ÉTAPE 5.1
  §32 », citée ainsi dans `core/types.py`, `ARCHITECTURE_ISSUE_5.1.md`,
  `PROJECT_STATE.md`). C'est une règle de *tooling/séquencement*, pas un
  contrat ÉTAPE 4.2/4.3.
- **Vague d'implémentation unique** (ÉTAPE 4.2 §37, item 2) : `HardwareProfile`,
  `ModelDescriptor`, `RuntimeDescriptor`, `QuantizationDescriptor`,
  `DeploymentPlan`, `MemoryEstimate`, `CompatibilityResult`, `BenchmarkRecord`
  étaient prévus **dans la même étape** (« Schemas — contrats avant logique »),
  avant les moteurs (Compatibility Engine, Memory Engine, etc., items 4/5/6).

## 4. Option A — DeploymentPlan reste dans `core`, évolution progressive des types

**Dépendances nécessaires** : à terme (5.2+), `core/deployment_plan.py`
devra importer `HardwareProfile` (`hardware/`), `MemoryEstimate` (`memory/`),
`CompatibilityVerdict` (`compatibility/`), `ExplanationTrace`
(`diagnostics/`).

**Cycles** : aucun cycle direct identifié — `hardware/`, `memory/`,
`compatibility/` (dans leur couche `types.py`, pas `engine.py`) et
`diagnostics/` n'ont, d'après ÉTAPE 4.2 §3, aucune dépendance vers `core`
autre que `core.types`/`core.errors` (types partagés, enums). Un import
`core.deployment_plan → hardware.profile` ne referme donc pas de boucle,
**à condition que `hardware/profile.py` etc. n'importent jamais
`core.deployment_plan`** (aucune indication contraire dans ÉTAPE 4.2).

**Violation de la règle d'indépendance §32** : **oui, littéralement**, si
cette règle est laissée telle quelle (« `core` ne dépend d'aucun module
métier », sans nuance). Importer `HardwareProfile` viole cette formulation
au pied de la lettre, même si `HardwareProfile` est un schéma de données pur
sans logique.

**Protocols/interfaces** : seule alternative dans le cadre strict de la règle
actuelle serait de définir des `Protocol` structurels dans `core` (ex.
`class HardwareProfileLike(Protocol): raw: Any; interpreted: Any`), mais cela
**invente une abstraction non prévue par ÉTAPE 4.2/4.3** (interdit par ÉTAPE
5.1 §31 : ne pas préempter la structure d'un module futur) et ne résout pas
le vrai problème (Pydantic v2 a toujours besoin d'un type concret résolu pour
valider un champ, pas seulement d'un Protocol statique côté mypy).

**Correspondance avec ÉTAPE 4.2** : correspond exactement à l'emplacement du
fichier (§2) et au pseudo-code (§12, en-tête `# core/deployment_plan.py`).
Ne correspond PAS totalement, en l'état, à la vague unique décrite en §37
(qui supposait que les schémas seraient tous prêts en même temps).

**`core` couche fondamentale ?** — Si l'Option A est retenue *sans*
modification de la règle §32, la couche `core` ne reste PAS fondamentale au
sens strict de cette règle dès que les 4 `Any` seront retypés : elle
dépendra de 4 sous-packages métier. Le problème documenté dans
`ARCHITECTURE_ISSUE_5.1.md` réapparaît **identique** en 5.2+, seulement
repoussé.

**Conséquences 5.2 → 5.14** : bloque le retypage propre en 5.2+ tant que la
règle §32 n'est pas clarifiée — l'Option A « telle que formulée dans le
brief de cette étape » (§1, « faire évoluer progressivement ses types ») est
**insuffisante seule** : elle ne fait que reporter la décision réelle
(clarifier ou non §32) sans la trancher. C'est précisément pour cela que
`ARCHITECTURE_ISSUE_5.1.md` demandait un choix explicite entre (a) assouplir
§32 ou (b) déplacer le fichier — **pas** un troisième choix de laisser `Any`
indéfiniment.

**Tests** : `tests/golden/test_core_dependency_isolation.py`
(`FORBIDDEN_TOP_LEVEL_PACKAGES`, incluant `hardware`, `memory`,
`compatibility`, `diagnostics`) échouera dès qu'un retypage réel sera fait,
**sauf modification explicite de ce test** — cohérent avec le fait que la
règle qu'il vérifie devra être reformulée, pas supprimée à la légère.

**Sérialisation** : ÉTAPE 4.2 §5 note, pour `hardware_snapshot` :
« référencé, pas dupliqué, dans `DeploymentPlan.hardware_snapshot` » — un
détail de sérialisation (fichier séparé `deployment-plans/<id>.hardware.json`)
non résolu par cette étape 5.1A (à traiter au moment de `StorageManager`,
hors périmètre ici), mais qui s'applique **identiquement** à Option A, B et
C — il ne pèse pas dans la décision de placement du fichier Python.

**Replay / Fallback / Decision Engine** : ces trois sous-systèmes lisent et
comparent des `DeploymentPlan` complets (ÉTAPE 4.2 §28, §14, §11) — garder
`DeploymentPlan` au même niveau que `StateMachine`/`Event` (déjà dans `core`)
simplifie leurs imports (`from qwen38_installer.core import DeploymentPlan,
StateMachine, Event` en une seule ligne), ce qui est un avantage réel
d'Option A par rapport à B.

## 5. Option B — DeploymentPlan déplacé vers `deployment/deployment_plan.py`

**Dépendances nécessaires** : `deployment/` → `core` (types, errors),
`hardware`, `memory`, `compatibility`, `diagnostics` (pour les 4 schémas).

**Cycles** : aucun — `deployment/` devient une couche strictement
au-dessus de `core` et des modules métier, cohérent avec un layering classique.

**Respect ÉTAPE 4.2/4.3** : **non**, au sens strict. L'arborescence figée
(§2) place explicitement `deployment_plan.py` sous `core/`, contrat listé
comme figé dans `PROJECT_STATE.md` (« ne pas rouvrir sans justification »).
Déplacer le fichier nécessite une justification qui **contredit** un contrat
figé plutôt que de s'appuyer dessus — la règle qui motiverait ce déplacement
(§32) n'est, comme montré en §3, présente **dans aucun** des deux documents
de référence. Autrement dit : Option B résout la tension en sacrifiant le
contrat figé (arborescence) pour préserver une règle qui n'a jamais été un
contrat figé elle-même.

**Types plus propres** : oui, structurellement — `deployment/` peut importer
librement les 4 modules métier sans reformuler aucune règle.

**Conséquences 5.2→5.14** : nécessite de réécrire `core/__init__.py` (retirer
`DeploymentPlan`/`PlanDecision`/`FallbackAttempt`/`DecisionField`), de créer
un nouveau `deployment/__init__.py`, de déplacer 5 fichiers de tests, de
mettre à jour tous les imports futurs de `decision/`, `fallback/`, `cli/`
(qui référencent tous `DeploymentPlan` constamment). Risque de régression
réel sur un travail 5.1 fraîchement clos et committé (`ee000d8`).

**Tests** : `test_core_dependency_isolation.py` devient trivialement vrai
sans modification de son contenu (aucun des 4 champs n'est plus dans
`core/`) — mais un nouveau test symétrique (`deployment` n'importe rien qui
dépende de lui en retour) devient nécessaire.

**Replay/Fallback/Decision Engine** : ces modules devront importer à la fois
`core` (StateMachine, Event, errors) et `deployment` (DeploymentPlan) —
légèrement plus verbeux qu'Option A, mais pas structurellement problématique.

**Sérialisation** : identique à Option A (voir §4).

## 6. Option C — DeploymentPlan reste dans `core`, règle §32 clarifiée explicitement

Emplacement physique **identique à Option A** (`core/deployment_plan.py`,
zéro déplacement de fichier). Ce qui change : la règle ÉTAPE 5.1 §32 est
**explicitement reformulée** (pas assouplie « pour les besoins de la cause »,
mais **corrigée pour refléter ce qu'elle a toujours implicitement voulu dire
d'après ÉTAPE 4.2 §37**) :

> `core` ne dépend d'aucun **moteur** métier (`*/engine.py`, `*/detector.py`,
> `*/probes.py`, `*/manager.py` — tout code qui exécute une logique). `core`
> **peut** dépendre des **schémas** Pydantic purs de `hardware/`, `memory/`,
> `compatibility/`, `diagnostics/` (les classes de données sans méthode
> métier : `HardwareProfile`, `MemoryEstimate`, `CompatibilityVerdict`,
> `ExplanationTrace`), au même titre qu'il dépend déjà de `core.types`.

C'est très exactement la stratégie **(a)** déjà envisagée — mais pas
tranchée — dans `ARCHITECTURE_ISSUE_5.1.md` § Décision requise.

**Dépendances/cycles** : identiques à Option A (§4) — pas de cycle, à
condition que les fichiers `*/types.py` des modules métier ne dépendent
jamais de `core.deployment_plan` (à vérifier explicitement quand ces
fichiers seront écrits, en 5.2+).

**Respect ÉTAPE 4.2/4.3** : **oui, intégralement** — arborescence (§2)
inchangée, pseudo-code §12 respecté à la lettre (types concrets, pas de
`Any` permanent), vague unique §37 honorée dans son intention (schémas
librement interdépendants entre eux, moteurs strictement en aval).

**Types plus propres pour le futur** : oui, sans coût de migration —
identique à B sur ce point, sans son coût de déplacement.

**Conséquences 5.2→5.14** : quand `hardware/profile.py` (schémas
uniquement, avant `hardware/detector.py`) sera écrit en 5.2/5.3, retyper les
4 `Any` devient direct, sans nouvelle tension ni nouveau déplacement de
fichier.

**Tests** : `test_core_dependency_isolation.py` doit être **réécrit** (pas
juste retouché) : au lieu d'interdire l'import du **package** entier
(`hardware`, `memory`, ...), il doit interdire l'import de leurs sous-modules
`engine.py`/`detector.py`/`probes.py`/`manager.py` spécifiquement, en
autorisant `*/types.py` ou `*/profile.py` (schémas). Ce changement de test
est un travail de 5.2+, pas de cette étape (§18 : ne pas modifier les tests
maintenant).

**Replay/Fallback/Decision Engine** : identique à Option A — avantage
conservé (imports groupés depuis `core`).

**Sérialisation** : identique à Option A/B.

## 7. Dependency graphs

**Option A (telle quelle, sans clarification de règle) :**

```
core (types, errors, events, state_machine, deployment_plan)
  └─▶ [après 5.2+, retypage] hardware.profile / memory.types /
       compatibility.types / diagnostics.types  ← VIOLE §32 littéral
```

**Option B :**

```
core (types, errors, events, state_machine)
        ▲
        │
deployment (deployment_plan)
  ├─▶ core
  ├─▶ hardware.profile
  ├─▶ memory.types
  ├─▶ compatibility.types
  └─▶ diagnostics.types

cli, decision, fallback ──▶ core ET deployment (deux imports séparés)
```

**Option C (retenue, voir §11) :**

```
core (types, errors, events, state_machine, deployment_plan)
  └─▶ hardware.profile / memory.types / compatibility.types /
       diagnostics.types    (SCHÉMAS uniquement — feuilles du graphe)

hardware.detector / memory.engine / compatibility.engine / diagnostics.engine
  └─▶ hardware.profile / memory.types / ...   (mêmes schémas, en interne au module)
  ⛔ n'importent JAMAIS core.deployment_plan (pas de remontée)

decision, fallback, cli ──▶ core (un seul import group, DeploymentPlan inclus)
```

Aucun cycle dans les trois graphes tant que les modules `*/engine.py` ne
remontent jamais vers `core`. Aucune dépendance ascendante identifiée dans
ÉTAPE 4.2 §3 qui contredirait cela (le graphe §3 montre `compatibility →
hardware, registry`, jamais l'inverse). Option A et C ont un graphe
structurellement identique — la seule différence est la **règle qui
autorise ou non** l'arête `core → hardware.profile`.

## 8. Analyse des quatre placeholders

| Champ | Classe cible | Package | Nature |
|---|---|---|---|
| `hardware_snapshot` | `HardwareProfile` | `hardware/` | Schéma pur (Pydantic, pas de méthode) |
| `memory_estimate` | `MemoryEstimate` | `memory/` | Schéma pur |
| `explanation` | `ExplanationTrace` | `diagnostics/` | Schéma pur (non encore défini dans ÉTAPE 4.2 — P13 de l'audit 4.1, « recommandé non bloquant ») |
| `PlanDecision.backend_verdict` | `CompatibilityVerdict` | `compatibility/` | Enum + schéma pur (`CompatibilityResult`) |

Sur les **18 champs** au total de `DeploymentPlan` + `PlanDecision`
(14 + 11, avec `decision` compté une fois comme composite), **seuls ces 4**
référencent une classe hors `core`. Les 14 autres champs sont des types déjà
disponibles dans `core`/stdlib (`str`, `int`, `bool`, `list`, `dict`,
`DecisionField[T]`, `FallbackAttempt`). Ceci est cohérent avec le constat
d'`ARCHITECTURE_ISSUE_5.1.md` et confirme que le problème est localisé, pas
structurel à l'ensemble de l'objet.

**Verdict sur la nature du problème** (§9 du brief) :

- **A. Temporaire et acceptable** : oui pour 5.1 isolément (déjà la position
  retenue et documentée), mais **insuffisant seul** pour 5.2+.
- **B. Signe que `DeploymentPlan` est au mauvais niveau architectural** :
  **non** — l'analyse ci-dessus (14/18 champs core-compatibles, placement
  fichier figé par §2, groupement explicite avec ces mêmes schémas en §37)
  indique que `DeploymentPlan` est bien un type de premier niveau
  (« orchestration record »), pas un artefact dérivé d'un moteur métier.
- **C. Signe qu'il manque une couche de contrats/schemas intermédiaires** :
  **partiellement** — pas une nouvelle couche de *fichiers* (l'arborescence
  §2 ne le prévoit pas), mais une distinction manquante *au niveau de la
  règle* entre « schémas » et « moteurs » au sein de ce qui est autorisé à
  dépendre de `core`.
- **D. Autre** : **le facteur dominant.** Le problème vient d'une règle
  opérationnelle (§32 du brief ÉTAPE 5.1) formulée de façon absolue
  (« aucun module métier ») sans la nuance schéma/moteur que le contrat de
  référence ÉTAPE 4.2 §37 suggère implicitement (schémas co-implémentés,
  moteurs strictement en aval). Cette règle n'est **sourcée dans aucun** des
  deux documents de référence (§3 ci-dessus) — c'est un artefact du
  découpage en sous-étapes 5.0/5.1/5.2/…, pas un contrat.

## 9. Impact roadmap

| Étape | Option A (telle quelle) | Option B | Option C |
|---|---|---|---|
| 5.2 Registry | Aucun impact direct (pas de schéma métier concerné) | Aucun impact direct | Aucun impact direct |
| 5.3 Hardware | Bloqué au retypage de `hardware_snapshot` sans re-ouvrir §32 | OK, mais nécessite d'avoir fait la migration B avant | OK directement |
| 5.4 Compatibility | Bloqué au retypage de `backend_verdict` | OK | OK |
| 5.5 Memory | Bloqué au retypage de `memory_estimate` | OK | OK |
| 5.6 Decision | Doit lire `DeploymentPlan.decision.backend_verdict` — bloqué tant que `Any` | Importe `deployment` + `core` séparément | Importe `core` seul |
| 5.7 Fallback | Idem 5.6, plus `fallback_history` déjà OK (pas de `Any` dessus) | Idem | Idem, plus simple |
| 5.10 Validation | Lit `validation_plan` (déjà typé, pas de `Any`) — pas d'impact | Pas d'impact | Pas d'impact |
| 5.12 Diagnostics | Bloqué au retypage de `explanation` | OK | OK |
| 5.14 Intégration | Hérite de tous les blocages non résolus en amont si §32 jamais clarifié | Repose sur une migration déjà faite en 5.2+ (coût payé tôt) | Aucun report de dette |

**Conclusion roadmap** : Option A « telle que formulée dans le brief de
cette étape » (évolution progressive sans trancher la règle) **ne minimise
pas** les changements futurs — elle les reporte à l'identique jusqu'à 5.3.
Option C minimise réellement les changements (aucun déplacement, retypage
direct dès que le schéma existe). Option B les minimise également mais au
prix d'un coût de migration payé maintenant plutôt que d'un coût nul.

## 10. Tableau comparatif

| Critère | Option A | Option B | Option C |
|---|---:|---:|---:|
| 1. Respect architecture 4.2/4.3 | 3 | 2 | 5 |
| 2. Indépendance de `core` | 2 | 5 | 4 |
| 3. Absence de dépendances circulaires | 3 | 5 | 5 |
| 4. Faible couplage | 2 | 5 | 3 |
| 5. Cohérence responsabilités métier | 3 | 4 | 4 |
| 6. Facilité de test | 3 | 5 | 5 |
| 7. Sérialisation | 3 | 4 | 4 |
| 8. Replay | 3 | 4 | 4 |
| 9. Fallback | 3 | 4 | 4 |
| 10. Maintenabilité | 2 | 4 | 5 |
| 11. Évolutivité | 2 | 4 | 5 |
| 12. Compatibilité 5.2 → 5.14 | 2 | 4 | 5 |
| 13. Complexité minimale (maintenant) | 5 | 2 | 5 |
| 14. Fichiers à modifier (maintenant) | 5 | 1 | 5 |
| 15. Risque de régression | 4 | 2 | 5 |
| **Total** | **45** | **55** | **68** |

Notes importantes :
- Option A est pénalisée partout où elle « reporte » plutôt que « résout » —
  ce n'est pas un désaccord sur ses qualités intrinsèques de placement de
  fichier (identiques à C), mais sur le fait que, seule, elle ne clôt pas la
  tension documentée.
- Option B obtient de bons scores structurels (2, 3, 6) mais est fortement
  pénalisée sur le respect du contrat figé (1) et le coût immédiat (13, 14,
  15), qui sont des critères explicitement demandés par ce brief.
- Option C obtient le meilleur total sans qu'aucun score n'ait été forcé :
  elle partage les scores structurels de B (mêmes graphes de dépendances,
  §7) tout en gardant les scores de complexité/risque de A (aucun fichier
  déplacé aujourd'hui).

## 11. Décision

**OPTION C — ALTERNATIVE : DeploymentPlan reste dans `core/deployment_plan.py`
(emplacement inchangé), avec clarification explicite et documentée de la
règle ÉTAPE 5.1 §32.**

## 12. Justification

1. L'arborescence ÉTAPE 4.2 §2 est un contrat figé qui place explicitement
   `deployment_plan.py` sous `core/` — la déplacer (Option B) demanderait de
   rouvrir ce contrat figé sans qu'aucun élément d'ÉTAPE 4.2/4.3 ne le
   justifie (aucune des deux ne mentionne `deployment/` comme package).
2. La règle qui crée la tension (« `core` indépendant de tout module
   métier », ÉTAPE 5.1 §32) est absente d'ÉTAPE 4.2 et d'ÉTAPE 4.3 (recherche
   textuelle exhaustive, §3/§8) — ce n'est pas un contrat figé, c'est une
   règle opérationnelle introduite par le découpage en sous-étapes de ce
   projet. Elle peut donc être clarifiée sans « rouvrir un contrat figé »,
   contrairement à l'arborescence.
3. ÉTAPE 4.2 §37 groupe explicitement `DeploymentPlan` avec `HardwareProfile`,
   `MemoryEstimate`, `CompatibilityResult` dans une seule vague « Schemas »,
   et §12 type directement 3 des 4 champs contestés sur les classes
   concrètes (pas de forward reference, contrairement à `explanation`) : le
   document de référence anticipait une interdépendance entre schémas, pas
   une étanchéité totale.
4. L'analyse champ par champ (§8) montre que `DeploymentPlan` est
   majoritairement (14/18 champs) un type « core-compatible » — ce n'est pas
   un artefact de déploiement au sens d'Option B, seulement un type qui
   référence, pour une minorité de champs, des schémas d'autres domaines.
5. Le tableau comparatif (§10) donne à Option C le meilleur score sur 13 des
   15 critères sans qu'aucune note n'ait été ajustée pour favoriser un
   résultat — Option C cumule les avantages structurels d'Option B (§2, 3,
   6, 10, 11, 12) et les avantages de coût immédiat d'Option A (§13, 14).

**Ce que cela respecte** : arborescence figée (§2), pseudo-code exact de
`DeploymentPlan` (§12), vague d'implémentation unique « Schemas » (§37),
travail déjà committé de 5.1 (`ee000d8`, aucun fichier à toucher aujourd'hui).

**Ce que cela évite** : migration de fichiers à haut risque de régression
(Option B), report indéfini d'un problème déjà identifié (Option A telle
quelle), invention d'une nouvelle sous-arborescence non prévue par le
contrat figé (Option C « structurelle », rejetée — voir §6, la clarification
porte sur la *règle*, pas sur de nouveaux dossiers).

**Impact sur 5.2 → 5.14** : voir tableau §9 — déblocage complet et sans
report de dette dès que `hardware/`, `memory/`, `compatibility/`,
`diagnostics/` fourniront leurs schémas (`*/types.py` ou `*/profile.py`),
sans jamais avoir besoin d'importer leurs moteurs (`*/engine.py`,
`*/detector.py`) depuis `core`.

## 13. Plan de migration

**Aucun déplacement de fichier n'est nécessaire** (Option C conserve
`core/deployment_plan.py`). Le seul changement à opérer, **pas maintenant,
mais dès que le premier des quatre modules bloquants sera implémenté**
(cohérent avec §17 du brief 5.1A et avec `ARCHITECTURE_ISSUE_5.1.md`), est :

1. Au moment d'implémenter `hardware/profile.py` (schémas seuls,
   probablement en 5.3) : retyper `DeploymentPlan.hardware_snapshot` de
   `Any` vers `HardwareProfile`, en important
   `from qwen38_installer.hardware.profile import HardwareProfile` dans
   `core/deployment_plan.py`.
2. Répéter pour `memory_estimate` (→ `MemoryEstimate`, 5.5),
   `backend_verdict` (→ `CompatibilityVerdict`, 5.4), `explanation`
   (→ `ExplanationTrace`, 5.12 — le plus tardif, cohérent avec le fait que
   c'était déjà une forward reference dans le pseudo-code original).
3. À chaque retypage, réécrire (pas simplement assouplir) la liste
   `FORBIDDEN_TOP_LEVEL_PACKAGES` de
   `tests/golden/test_core_dependency_isolation.py` pour distinguer
   explicitement schémas (`*/types.py`, `*/profile.py` — désormais
   autorisés depuis `core/`) et moteurs (`*/engine.py`, `*/detector.py`,
   `*/probes.py`, `*/manager.py` — toujours interdits depuis `core/`). Ce
   test devra vérifier les deux sens : `core` peut importer un `*/types.py`
   métier, mais un `*/types.py` métier ne doit jamais importer
   `core.deployment_plan` (pas de cycle).
4. Mettre à jour la docstring d'avertissement en tête de
   `core/deployment_plan.py` (actuellement centrée sur la justification des
   `Any`) pour refléter la règle clarifiée plutôt que la tension non résolue.
5. Documenter chaque retypage dans le HANDOFF de l'étape correspondante
   (5.3, 5.4, 5.5, 5.12), pas rétroactivement dans celui-ci.

**Aucune donnée métier, aucun stub de `HardwareProfile`/`MemoryEstimate`/
`CompatibilityVerdict`/`ExplanationTrace` n'est créé par ce plan** — ces
classes seront définies par leurs étapes respectives, pas anticipées ici.

## 14. Impact sur 5.2

**Aucun impact direct.** ÉTAPE 5.2 (Registry) ne touche à aucun des 4 champs
PLACEHOLDER ni à `core/deployment_plan.py`. La seule action requise avant/à
5.2, déjà notée dans `HANDOFF_5.1.md`, est de **documenter explicitement**
la clarification de la règle §32 (ce document) avant que 5.3 (Hardware)
ne commence à définir `HardwareProfile` — pour que 5.3 sache, dès le départ,
qu'elle doit exposer un `hardware/profile.py` (schémas) important seulement
de `core.types`, jamais l'inverse, et que `core/deployment_plan.py` pourra
alors l'importer légitimement.

## 15. Risques

1. **Mauvaise interprétation future de la règle clarifiée** — si un futur
   contributeur/étape lit « `core` peut dépendre des schémas métier » comme
   une autorisation générale plutôt que strictement limitée aux 4 classes de
   données déjà nommées par ÉTAPE 4.2 §12, `core` pourrait progressivement
   accumuler des dépendances non prévues. Mitigation : le test
   `test_core_dependency_isolation.py` réécrit (§13 point 3) doit rester une
   liste blanche explicite de modules/fichiers autorisés, pas une règle
   générique « tout `*/types.py` est OK ».
2. **`ExplanationTrace` n'est pas encore défini dans ÉTAPE 4.2** (P13 de
   l'audit 4.1, « recommandé non bloquant ») — son schéma final reste
   entièrement TBD, indépendamment de cette décision de placement.
3. **Nuance de sérialisation non résolue** (§4 : `hardware_snapshot`
   « référencé, pas dupliqué ») — cette décision ne tranche pas si le champ
   Python `hardware_snapshot: HardwareProfile` correspond à un objet
   pleinement embarqué en mémoire (avec sérialisation custom vers un fichier
   séparé au moment de `save()`) ou à un type différent (ex. un ID/chemin) —
   à trancher explicitement au moment de `StorageManager`/`save()`
   (hors périmètre 5.1A).
4. **Risque de dérive si la clarification n'est pas appliquée avec rigueur
   égale aux 4 champs** — un retypage partiel (ex. seulement
   `hardware_snapshot`) sans mettre à jour le test de dépendance en même
   temps recréerait une incohérence entre code et test.

## 16. Décisions qui restent TBD

- Forme finale de `HardwareProfile`/`MemoryEstimate`/`CompatibilityVerdict`/
  `ExplanationTrace` — non anticipée ici, à faire dans leurs étapes
  respectives (5.3/5.4/5.5/5.12).
- Mécanisme exact de sérialisation « référencé, pas dupliqué » de
  `hardware_snapshot` (§15 point 3) — à trancher au moment de
  `StorageManager`.
- `DeploymentPlan` `frozen=True` ou non (déjà TBD depuis 5.1, non traité par
  cette décision — question orthogonale au placement du fichier).
- Formulation finale exacte de la règle §32 clarifiée dans le code source
  lui-même (docstrings de `core/types.py`, `core/deployment_plan.py`) — ce
  document fixe le *principe* (schémas oui, moteurs non), pas le texte
  final qui sera écrit dans le code au moment du premier retypage (5.3+).
