"""qwen38_installer.memory.engine — MemoryEngine (ÉTAPE 4.2 §10, ÉTAPE 5.5.2B).

Architecture verrouillée par `docs/handoffs/DECISIONS_5.5.2A.md` (15
décisions R-5.5-1 à R-5.5-15) — ce module implémente strictement ces
décisions, sans réouvrir aucun point déjà tranché ni deviner aucune des
formules encore `BLOCKED`. Se référer à ce document pour la
preuve/justification complète de chaque choix ; seul un résumé opérationnel
est repris ici.

------------------------------------------------------------------------
Dépendances (R-5.5-1/R-5.5-2, LOCKED)
------------------------------------------------------------------------
Le graphe ÉTAPE 4.2 §3 (`memory ──▶ registry`) prévaut sur le pseudocode
illustratif §10 : ce module importe uniquement `core` (`core.errors`,
`core.types`), `memory.types` et `registry.*` (schémas purs). Il n'importe
JAMAIS `hardware.*` (y compris `hardware.profile`, y compris sous
`TYPE_CHECKING`), `decision.*`, `compatibility.*`, `download`,
`runtime_manager`, `benchmark`. En conséquence, `MemoryEngine.estimate()`
n'accepte PAS de paramètre `hardware: HardwareProfile` — écart assumé et
documenté par rapport au pseudocode §10.

------------------------------------------------------------------------
`MemoryEngine` ne décide jamais d'un rejet (ADR-004)
------------------------------------------------------------------------
Ce moteur ne compare JAMAIS son résultat à la VRAM disponible et ne
construit/n'applique jamais lui-même une `UnknownComponentPolicy` — ces
deux responsabilités appartiennent exclusivement à `decision/engine.py`
(ÉTAPE 5.6, hors périmètre). Le helper de conversion VRAM disponible
mentionné par le contrat n'est ni importé, ni appelé, ni défini ici
(R-5.5-3, DEFERRED à 5.6 — voir DECISIONS_5.5.2A.md pour son nom exact).

------------------------------------------------------------------------
État réel de ce livrable — STRUCTURELLEMENT COMPLET, NUMÉRIQUEMENT INCOMPLET
------------------------------------------------------------------------
Résolution explicite de l'opérateur (post-revue, prévaut sur ma première
lecture) de la tension interne à DECISIONS_5.5.2A.md entre la Synthèse §4
(qui semblait vouloir un stub levant une exception pour `_weights`/
`_kv_cache`) et R-5.5-11 « Conséquences sur les tests » (qui exige qu'un
appel nominal à `estimate()` avec des données réelles produise aujourd'hui
un `MemoryEstimate` valide, `total_confidence=UNKNOWN`) : la distinction à
faire est entre **« formule numérique inconnue »** (attendu par le
contrat — doit produire `Confidence.UNKNOWN`, exactement comme
`gdn_state`) et **« estimate() impossible à exécuter »** (jamais attendu
pour le chemin nominal). `_weights()`, `_kv_cache()`, `_vision(True)`,
`_mtp(True)` retournent donc désormais un `ComponentEstimate(value_mib=None,
confidence=Confidence.UNKNOWN, reason=...)` explicite référençant la
décision BLOCKED correspondante (R-5.5-8/9/10) — **aucun chiffre n'est
inventé**, seule l'incertitude honnête déjà pratiquée pour `gdn_state` est
étendue à ces composants, conformément à ADR-004 (« le Memory Engine ne
décide jamais, il rapporte l'incertitude »).

Conséquence pratique : un appel valide à `estimate()` passe la validation
d'entrée (LOCKED) puis retourne un `MemoryEstimate` structurellement
complet avec `total_value_mib=None`, `total_confidence=Confidence.UNKNOWN`,
`unknown_components` listant chaque composant non calculable aujourd'hui
(`gdn_state` toujours, `weights`/`kv_cache` toujours tant que R-5.5-8/9
restent BLOCKED, `vision_tower`/`mtp_head` seulement si demandés). Seule la
branche `else` de l'agrégation (R-5.5-11, chemin actuellement inatteignable
avec des données réelles) reste un stub qui lève `MemoryEngineError`
(code `MEMORY_CONFIDENCE_RANK_UNDEFINED`).
"""

from __future__ import annotations

from qwen38_installer.core.errors import MemoryEngineError
from qwen38_installer.core.types import Confidence
from qwen38_installer.memory.types import ComponentEstimate, MemoryEstimate
from qwen38_installer.registry.hardware_defaults import HardwareDefaultsConfig
from qwen38_installer.registry.models.schema import ModelDescriptor
from qwen38_installer.registry.quantizations.schema import QuantizationDescriptor


class MemoryEngine:
    """Moteur d'estimation VRAM par composant (ÉTAPE 4.2 §10, ÉTAPE 5.5.2B).

    Dépend uniquement de `HardwareDefaultsConfig` (constructeur) — R-5.5-1/2.
    Aucun accès à `HardwareProfile`, `decision.*`, `compatibility.*`,
    `benchmark.*` (R-5.5-3/14).
    """

    def __init__(self, config: HardwareDefaultsConfig) -> None:
        self._config = config

    def estimate(
        self,
        model: ModelDescriptor,
        quant: QuantizationDescriptor,
        context_tokens: int,
        kv_dtype: str,
        mtp: bool,
        vision: bool,
        tensor_parallel_degree: int = 1,
    ) -> MemoryEstimate:
        """Estime la VRAM requise, décomposée par composant.

        Ne prend PAS `hardware: HardwareProfile` (R-5.5-1/2, écart assumé
        par rapport au pseudocode §10). Ne compare jamais à une VRAM
        disponible, ne rejette jamais une configuration (ADR-004) — cette
        responsabilité appartient à `decision/engine.py` (5.6).

        Lève `MemoryEngineError` uniquement pour une violation du contrat
        d'appel (R-5.5-5), jamais pour signaler une incertitude métier :

        - `tensor_parallel_degree != 1` → `MEMORY_TENSOR_PARALLEL_UNSUPPORTED`
          (R-5.5-4 : formule de répartition multi-GPU `BLOCKED`, aucune
          formule inventée — refus explicite tant que non tranchée).
        - `context_tokens <= 0` → `MEMORY_INVALID_INPUT`.
        - `kv_dtype` vide/`None` → `MEMORY_INVALID_INPUT`.
        - `vision=True` alors que `model.capabilities.vision=False`, ou
          `mtp=True` alors que `model.capabilities.mtp=False` →
          `MEMORY_CAPABILITY_MISMATCH` (R-5.5-6). Le sens inverse
          (capacité disponible mais non demandée) n'est jamais une erreur.

        `kv_dtype` sémantiquement invalide (mais non vide) n'est PAS validé
        ici — `MemoryEngine` n'a pas accès à `registry.runtimes.*`
        (R-5.5-15) ; cette validation appartient à l'appelant.

        Ne lève PAS d'exception pour une formule encore `BLOCKED`
        (`_weights`, `_kv_cache`, et `_vision`/`_mtp` si la capacité
        correspondante est demandée) : ces composants sont rapportés comme
        `ComponentEstimate(value_mib=None, confidence=Confidence.UNKNOWN)`,
        exactement comme `gdn_state` — « formule numérique inconnue » n'est
        jamais confondu avec « `estimate()` impossible à exécuter » pour le
        chemin nominal (résolution explicite de l'opérateur, voir docstring
        du module).
        """
        # ------------------------------------------------------------
        # 1. Validation d'entrée (R-5.5-4/5/6/15) — avant tout calcul.
        # ------------------------------------------------------------
        if tensor_parallel_degree != 1:
            raise MemoryEngineError(
                "tensor_parallel_degree != 1 non supporté : la formule de "
                "répartition VRAM multi-GPU reste BLOCKED (R-5.5-4, ÉTAPE 2 "
                "§18 requis) — aucune formule n'est devinée.",
                code="MEMORY_TENSOR_PARALLEL_UNSUPPORTED",
                context={"tensor_parallel_degree": tensor_parallel_degree},
                recommended_action=(
                    "N'appeler MemoryEngine.estimate() qu'avec "
                    "tensor_parallel_degree=1 jusqu'à résolution de R-5.5-4."
                ),
            )
        if context_tokens <= 0:
            raise MemoryEngineError(
                "context_tokens doit être strictement positif.",
                code="MEMORY_INVALID_INPUT",
                context={"context_tokens": context_tokens},
            )
        if not kv_dtype:
            raise MemoryEngineError(
                "kv_dtype est requis et ne peut être vide/None.",
                code="MEMORY_INVALID_INPUT",
                context={"kv_dtype": kv_dtype},
            )
        if vision and not model.capabilities.vision:
            raise MemoryEngineError(
                "vision=True demandé mais model.capabilities.vision=False.",
                code="MEMORY_CAPABILITY_MISMATCH",
                context={"model_id": model.model_id},
            )
        if mtp and not model.capabilities.mtp:
            raise MemoryEngineError(
                "mtp=True demandé mais model.capabilities.mtp=False.",
                code="MEMORY_CAPABILITY_MISMATCH",
                context={"model_id": model.model_id},
            )

        # ------------------------------------------------------------
        # 2. Composants — entièrement spécifiés d'abord, puis composants
        #    dont la formule reste BLOCKED (lèvent NotImplementedError).
        # ------------------------------------------------------------
        components: dict[str, ComponentEstimate] = {
            "gdn_state": self._gdn_state(),
            "runtime_overhead": self._runtime_overhead(),
            "activations": self._activations(),
            "vision_tower": self._vision_component(model, requested=vision),
            "mtp_head": self._mtp_component(model, requested=mtp),
            "weights": self._weights(quant),
            "kv_cache": self._kv_cache(model, context_tokens, kv_dtype),
        }

        return self._aggregate(components)

    # ------------------------------------------------------------------
    # Composants entièrement spécifiés (ÉTAPE 4.2 §10, mission 5.5.2B §10)
    # ------------------------------------------------------------------
    @staticmethod
    def _gdn_state() -> ComponentEstimate:
        """Gated DeltaNet, non calibré (mesure RunPod ÉTAPE 2 requise).

        Toujours `Confidence.UNKNOWN`/`value_mib=None` par construction —
        ceci EST le contrat verrouillé (§10 ligne 513-515), pas une
        invention de ce module. Ne devient JAMAIS une valeur numérique tant
        que la procédure expérimentale de l'ÉTAPE 2 (V0/V1/V2 puis mesures
        1K/4K/16K/64K/262K) n'a pas été exécutée.
        """
        return ComponentEstimate(
            value_mib=None,
            confidence=Confidence.UNKNOWN,
            reason=(
                "Gated DeltaNet non calibré — mesure RunPod requise "
                "(procédure ÉTAPE 2, non exécutée à ce jour)."
            ),
        )

    def _runtime_overhead(self) -> ComponentEstimate:
        """Lecture directe de `HardwareDefaultsConfig.runtime_overhead_mib`."""
        return ComponentEstimate(
            value_mib=self._config.runtime_overhead_mib,
            confidence=Confidence.ESTIMATED,
            source="registry:hardware_defaults.runtime_overhead_mib",
        )

    def _activations(self) -> ComponentEstimate:
        """Lecture directe de `HardwareDefaultsConfig.activations_mib`."""
        return ComponentEstimate(
            value_mib=self._config.activations_mib,
            confidence=Confidence.ESTIMATED,
            source="registry:hardware_defaults.activations_mib",
        )

    def _vision_component(self, model: ModelDescriptor, *, requested: bool) -> ComponentEstimate:
        """Cas `vision=False` entièrement spécifié : `0`/`CONFIRMED`.

        Cas `vision=True` (déjà validé cohérent avec
        `model.capabilities.vision` par `estimate()`) délègue à `_vision()`,
        dont la formule reste `BLOCKED` (R-5.5-10).
        """
        if not requested:
            return ComponentEstimate(
                value_mib=0,
                confidence=Confidence.CONFIRMED,
                reason="vision non demandé pour ce déploiement.",
            )
        return self._vision(model)

    def _mtp_component(self, model: ModelDescriptor, *, requested: bool) -> ComponentEstimate:
        """Cas `mtp=False` entièrement spécifié : `0`/`CONFIRMED`.

        Cas `mtp=True` délègue à `_mtp()`, dont la formule reste `BLOCKED`
        (R-5.5-10).
        """
        if not requested:
            return ComponentEstimate(
                value_mib=0,
                confidence=Confidence.CONFIRMED,
                reason="mtp non demandé pour ce déploiement.",
            )
        return self._mtp(model)

    # ------------------------------------------------------------------
    # Stubs explicites — formule BLOCKED (R-5.5-8/9/10) : retournent
    # Confidence.UNKNOWN/value_mib=None (même traitement honnête que
    # `gdn_state`), jamais un chiffre inventé. « Formule numérique
    # inconnue » != « estimate() impossible à exécuter » (résolution
    # opérateur, voir docstring du module).
    # ------------------------------------------------------------------
    @staticmethod
    def _weights(quant: QuantizationDescriptor) -> ComponentEstimate:
        """BLOCKED — R-5.5-8. Formule exacte non tranchée (même la
        conversion d'unité `value_bytes / 1024**2` n'est jamais confirmée
        textuellement par le contrat), et le comportement attendu pour
        `quant.size.value_bytes is None` n'est pas spécifié non plus.
        Rapporte honnêtement l'incertitude plutôt que d'inventer une
        conversion — `value_mib` reste `None` quel que soit
        `quant.size.value_bytes`.
        """
        return ComponentEstimate(
            value_mib=None,
            confidence=Confidence.UNKNOWN,
            reason=(
                "formule BLOCKED (DECISIONS_5.5.2A.md R-5.5-8) — conversion "
                "d'unité de quant.size.value_bytes non confirmée par le "
                "contrat, comportement pour value_bytes=None non spécifié."
            ),
        )

    @staticmethod
    def _kv_cache(model: ModelDescriptor, context_tokens: int, kv_dtype: str) -> ComponentEstimate:
        """BLOCKED — R-5.5-9. Formule théorique annotée `CONFIRMED [ÉTAPE 2
        §11]` mais ce document n'a pas été fourni à cette mission —
        lacune de transmission documentaire, pas de conception.
        """
        return ComponentEstimate(
            value_mib=None,
            confidence=Confidence.UNKNOWN,
            reason=(
                "formule BLOCKED (DECISIONS_5.5.2A.md R-5.5-9) — document "
                "ÉTAPE 2 §11 requis, non fourni à cette mission."
            ),
        )

    @staticmethod
    def _vision(model: ModelDescriptor) -> ComponentEstimate:
        """BLOCKED — R-5.5-10. Aucune source ne documente le coût VRAM d'un
        vision tower pour cette architecture, y compris dans
        `architecture_details` (aucune clé confirmée liée à vision).
        """
        return ComponentEstimate(
            value_mib=None,
            confidence=Confidence.UNKNOWN,
            reason=(
                "formule BLOCKED (DECISIONS_5.5.2A.md R-5.5-10) — aucune "
                "source ne documente le coût VRAM du vision tower pour "
                "cette architecture."
            ),
        )

    @staticmethod
    def _mtp(model: ModelDescriptor) -> ComponentEstimate:
        """BLOCKED — R-5.5-10. Même situation que `_vision()` pour la tête
        MTP : aucune source, y compris dans `architecture_details`.
        """
        return ComponentEstimate(
            value_mib=None,
            confidence=Confidence.UNKNOWN,
            reason=(
                "formule BLOCKED (DECISIONS_5.5.2A.md R-5.5-10) — aucune "
                "source ne documente le coût VRAM de la tête MTP pour "
                "cette architecture."
            ),
        )

    # ------------------------------------------------------------------
    # safety_margin_applied_mib — rôle LOCKED (purement informatif, jamais
    # consommé par une décision de rejet, R-5.5-12), formule numérique TBD.
    # ------------------------------------------------------------------
    @staticmethod
    def _safety_margin() -> int:
        """Placeholder EXPLICITEMENT documenté (`0`), à la discrétion
        laissée à l'opérateur de 5.5.2B par R-5.5-12 lui-même (« soit
        produire une valeur placeholder explicitement documentée comme
        telle (ex. toujours 0, avec un commentaire renvoyant à cette
        décision) »). Le rôle de ce champ est LOCKED : purement
        informatif/traçable, jamais utilisé par `decision/engine.py` pour
        une comparaison de rejet (R-5.5-12, vérifié sur les deux versions
        de `_evaluate_memory_constraint`, §11 ÉTAPE 4.2 et sa correction
        ÉTAPE 4.3 §1). La base de calcul exacte (pourcentage de quelle
        somme) reste `TBD` — ce `0` ne doit jamais être interprété comme
        une marge de sécurité réelle appliquée.
        """
        return 0

    # ------------------------------------------------------------------
    # Agrégation (R-5.5-11 : ordre total de Confidence non tranché ;
    # la branche `else` — atteinte seulement si AUCUN composant n'est
    # UNKNOWN — est un stub explicite tant que ce chemin reste
    # inatteignable avec des données réelles, gdn_state étant toujours
    # UNKNOWN par construction).
    # ------------------------------------------------------------------
    def _aggregate(self, components: dict[str, ComponentEstimate]) -> MemoryEstimate:
        unknown_components = [
            name
            for name, component in components.items()
            if component.confidence == Confidence.UNKNOWN
        ]

        if unknown_components:
            return MemoryEstimate(
                components=components,
                total_value_mib=None,
                total_confidence=Confidence.UNKNOWN,
                safety_margin_applied_mib=self._safety_margin(),
                unknown_components=unknown_components,
                assumptions=[],
            )

        # Chemin actuellement inatteignable avec des données réelles :
        # gdn_state est toujours UNKNOWN par construction (_gdn_state()),
        # donc `unknown_components` ne peut être vide aujourd'hui. Stub
        # explicite (R-5.5-11, DEFERRED) plutôt qu'un ordre de Confidence
        # inventé pour trancher `min(...)`.
        raise MemoryEngineError(
            "Ordre total de Confidence non défini pour l'agrégation "
            "(DECISIONS_5.5.2A.md R-5.5-11) — chemin normalement "
            "inatteignable tant que gdn_state reste UNKNOWN par "
            "construction ; à rouvrir explicitement si ce composant est "
            "un jour calibré.",
            code="MEMORY_CONFIDENCE_RANK_UNDEFINED",
            context={"components": sorted(components)},
        )
