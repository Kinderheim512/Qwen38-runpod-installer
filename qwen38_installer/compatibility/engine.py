"""qwen38_installer.compatibility.engine — CompatibilityEngine (ÉTAPE 4.2 §9,
ÉTAPE 5.4.2B).

Architecture verrouillée par `docs/handoffs/DECISIONS_5.4.2A.md` (10
décisions + Décisions 11/12 pour l'agrégation) — ce module implémente
strictement ces décisions, sans réouvrir aucun point déjà tranché. Se
référer à ce document pour la preuve/justification de chaque choix.

------------------------------------------------------------------------
Périmètre strict (identique à `compatibility/types.py`, ÉTAPE 5.4.1)
------------------------------------------------------------------------
`CompatibilityEngine.check()` vérifie EXCLUSIVEMENT la compatibilité
runtime ↔ version/commit ↔ features requises, à partir d'un
`RuntimeDescriptor` (Registry) + d'un `ModelDescriptor` (paramètre reçu,
jamais déréférencé pour construire `required_features` — Décision 6) +
une liste de features requises fournie par l'appelant. AUCUNE dépendance
`hardware.*` (même `hardware.profile`), `decision.*`, `memory.*` ni aucun
autre sous-package métier hors de la liste autorisée en §18 de
DECISIONS_5.4.2A.md.

------------------------------------------------------------------------
Convention `CompatibilityEvidence.source` (choix laissé à 5.4.2B par
DECISIONS_5.4.2A.md §24 point 4 — la règle d'*agrégation* de `source`
est, elle, déjà fixée par la Décision 12)
------------------------------------------------------------------------
- Champ Registry consulté sans provenance déclarée dédiée
  (`RuntimeDescriptor.min_version` / `.min_known_good_commit`, chaînes
  brutes) : chemin synthétique stable, ex. `"registry:runtime.min_version"`,
  `"registry:runtime.min_known_good_commit"`.
- `BrokenRange` (porte son propre champ `source: str`, déclaré par le
  Registry) : la valeur réelle `broken_range.source` est utilisée
  directement — jamais un chemin synthétique — conformément à la
  Décision 4 (« source = r.source »), pour une correspondance exacte
  (verdict `UNSUPPORTED`). Pour une plage non vérifiable (`UNKNOWN`),
  aucun `source` n'est fourni par la Décision 4 (§8) : `source=None`.
- Feature (`ValueWithConfidence[bool]`, porte son propre champ
  `source: str | None`, déclaré par le Registry) : la valeur réelle
  `feature_value.source` est utilisée directement — même principe que
  `BrokenRange.source`, pour rester cohérent avec l'unique autre champ
  Registry qui déclare explicitement sa provenance.
- Feature structurellement non comparable (ex. `kv_cache_quant`, pas de
  champ `source` disponible sur un `list[str]`) : chemin synthétique,
  ex. `"registry:runtime.supported_features.kv_cache_quant"`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from qwen38_installer.compatibility.types import (
    CompatibilityEvidence,
    CompatibilityReason,
    CompatibilityResult,
    CompatibilityVerdict,
)
from qwen38_installer.core.errors import CompatibilityError
from qwen38_installer.core.types import Confidence, EvidenceLevel, ValueWithConfidence
from qwen38_installer.registry.models.schema import ModelDescriptor
from qwen38_installer.registry.runtimes.registry import RuntimeRegistry
from qwen38_installer.registry.runtimes.schema import RuntimeDescriptor, SupportedFeatures

# Motif exact autorisant une comparaison de version — Décision 2. Aucune
# autre heuristique (pas de détection de préfixe "v", pas de longueur de
# hash Git) : c'est l'UNIQUE critère.
_VERSION_PATTERN = re.compile(r"^\d+(\.\d+)*$")

# Ordre de sévérité total — Décision 11. Le pire cas l'emporte, appliqué de
# façon identique aux 4 niveaux d'agrégation (par passe, entre passes,
# agrégation finale).
_SEVERITY: dict[CompatibilityVerdict, int] = {
    CompatibilityVerdict.SUPPORTED: 0,
    CompatibilityVerdict.SUPPORTED_UNVERIFIED: 1,
    CompatibilityVerdict.UNKNOWN: 2,
    CompatibilityVerdict.UNSUPPORTED: 3,
}

# Mapping verdict -> EvidenceLevel — Décision 7. Appliqué exclusivement au
# verdict final agrégé (Décision 12 point 1), jamais aux sous-vérifications
# individuelles séparément.
_EVIDENCE_LEVEL_BY_VERDICT: dict[CompatibilityVerdict, EvidenceLevel] = {
    CompatibilityVerdict.SUPPORTED: EvidenceLevel.DOCUMENTED,
    CompatibilityVerdict.SUPPORTED_UNVERIFIED: EvidenceLevel.THEORETICAL,
    CompatibilityVerdict.UNSUPPORTED: EvidenceLevel.DOCUMENTED,
    CompatibilityVerdict.UNKNOWN: EvidenceLevel.THEORETICAL,
}


@dataclass(frozen=True)
class _Contribution:
    """Résultat d'une sous-vérification individuelle.

    Chaque passe produit 0..n `_Contribution` (une par `BrokenRange`, une
    par `required_features`, au plus une pour `version_min`). Sert de
    support interne à l'agrégation (Décisions 11/12) — jamais exposé en
    dehors de ce module.
    """

    verdict: CompatibilityVerdict
    reason: CompatibilityReason
    missing: tuple[str, ...] = ()
    source: str | None = None


def _is_comparable_version(value: str) -> bool:
    """Motif exact ``^\\d+(\\.\\d+)*$`` (Décision 2) — seul critère utilisé."""
    return bool(_VERSION_PATTERN.match(value))


def _version_tuple(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in value.split("."))


def _compare_version_tuples(requested: str, minimum: str) -> int:
    """Compare deux versions comparables par tuple d'entiers.

    Complète à droite par des zéros pour aligner les longueurs
    (``"1.2" == "1.2.0"``, Décision 2). Retourne -1/0/1.
    """
    requested_t = _version_tuple(requested)
    minimum_t = _version_tuple(minimum)
    length = max(len(requested_t), len(minimum_t))
    requested_t = requested_t + (0,) * (length - len(requested_t))
    minimum_t = minimum_t + (0,) * (length - len(minimum_t))
    if requested_t < minimum_t:
        return -1
    if requested_t > minimum_t:
        return 1
    return 0


class CompatibilityEngine:
    """Moteur de compatibilité runtime/version/features (ÉTAPE 4.2 §9).

    Dépend uniquement de `RuntimeRegistry` (lecture seule, `get_runtime()`)
    — voir Décision 1 de DECISIONS_5.4.2A.md. Aucun `Protocol`
    d'abstraction n'est créé pour ce paramètre.
    """

    def __init__(self, runtime_registry: RuntimeRegistry) -> None:
        self._runtime_registry = runtime_registry

    def check(
        self,
        runtime_name: str,
        runtime_version_or_commit: str,
        model: ModelDescriptor,
        required_features: list[str],
    ) -> CompatibilityResult:
        """Vérifie la compatibilité `runtime_name`/`runtime_version_or_commit`
        avec `required_features`, selon les 3 passes de ÉTAPE 4.2 §9.

        `model` est accepté conformément à la signature du contrat mais
        n'est jamais déréférencé pour construire `required_features`
        (Décision 6 — aucun mapping `ModelCapabilities` → features n'est
        inventé ici ; cette responsabilité appartient à l'appelant).

        Lève `CompatibilityError` uniquement pour une violation du contrat
        d'appel (Décision 8) : `runtime_version_or_commit` vide/`None`, ou
        un nom dans `required_features` absent de
        `SupportedFeatures.model_fields`. Laisse `RegistryError` se
        propager telle quelle depuis `RuntimeRegistry.get_runtime()`
        (jamais interceptée ni ré-enveloppée). Toute incompatibilité ou
        indétermination métier reste un `CompatibilityResult` normal —
        jamais une exception.
        """
        # 1. Validation d'entrée (Décision 8) — avant toute autre passe,
        #    y compris avant le lookup Registry.
        if not runtime_version_or_commit:
            raise CompatibilityError(
                "runtime_version_or_commit est requis et ne peut être vide/None",
                code="COMPATIBILITY_INVALID_INPUT",
                context={"runtime_name": runtime_name},
            )
        for feature_name in required_features:
            if feature_name not in SupportedFeatures.model_fields:
                raise CompatibilityError(
                    f"feature inconnue du Registry : {feature_name!r}",
                    code="COMPATIBILITY_UNKNOWN_FEATURE",
                    context={
                        "feature_name": feature_name,
                        "known_features": sorted(SupportedFeatures.model_fields),
                    },
                )

        # 2. Lookup Registry (Décision 1) — RegistryError se propage telle quelle.
        runtime_descriptor = self._runtime_registry.get_runtime(runtime_name)

        contributions: list[_Contribution] = []

        # 3. PASSE 1 — version_min (Décisions 2, 3, 7).
        contributions.extend(self._check_version_min(runtime_version_or_commit, runtime_descriptor))

        # 4. PASSE 2 — broken_range (Décisions 3, 4).
        contributions.extend(
            self._check_broken_ranges(runtime_version_or_commit, runtime_descriptor)
        )

        # 5. PASSE 3 — required_features (Décisions 5, 9).
        contributions.extend(self._check_features(required_features, runtime_descriptor))

        # 6-7. Agrégation finale (Décision 11/12) + construction du résultat.
        return self._aggregate(contributions)

    # ------------------------------------------------------------------
    # PASSE 1 — version_min (Décisions 2, 3)
    # ------------------------------------------------------------------
    def _check_version_min(
        self, requested: str, runtime_descriptor: RuntimeDescriptor
    ) -> list[_Contribution]:
        if _is_comparable_version(requested):
            return self._check_version_min_as_version(requested, runtime_descriptor.min_version)
        return self._check_version_min_as_commit(
            requested, runtime_descriptor.min_known_good_commit
        )

    @staticmethod
    def _check_version_min_as_version(
        requested: str, min_version: str | None
    ) -> list[_Contribution]:
        if min_version is None:
            # Aucune borne minimale déclarée — aucune raison émise (Décision 2).
            return []

        if not _is_comparable_version(min_version):
            # Anomalie de données Registry (pas une entrée invalide de
            # l'appelant) — Décision 2.
            return [
                _Contribution(
                    verdict=CompatibilityVerdict.UNKNOWN,
                    reason=CompatibilityReason(
                        pass_name="version_min",
                        detail=(
                            f"min_version du Registry ({min_version!r}) n'est pas une "
                            "version comparable (motif ^\\d+(\\.\\d+)*$)"
                        ),
                    ),
                    missing=("parseable_min_version",),
                    source="registry:runtime.min_version",
                )
            ]

        if _compare_version_tuples(requested, min_version) < 0:
            return [
                _Contribution(
                    verdict=CompatibilityVerdict.UNSUPPORTED,
                    reason=CompatibilityReason(
                        pass_name="version_min",
                        detail=(
                            f"version demandée {requested!r} < min_version requise {min_version!r}"
                        ),
                    ),
                    source="registry:runtime.min_version",
                )
            ]
        return [
            _Contribution(
                verdict=CompatibilityVerdict.SUPPORTED,
                reason=CompatibilityReason(
                    pass_name="version_min",
                    detail=(
                        f"version demandée {requested!r} >= min_version requise {min_version!r}"
                    ),
                ),
                source="registry:runtime.min_version",
            )
        ]

    @staticmethod
    def _check_version_min_as_commit(
        requested: str, min_known_good_commit: str | None
    ) -> list[_Contribution]:
        if min_known_good_commit is None:
            # Aucune borne minimale déclarée — aucune raison émise (Décision 3).
            return []

        if requested == min_known_good_commit:
            return [
                _Contribution(
                    verdict=CompatibilityVerdict.SUPPORTED,
                    reason=CompatibilityReason(
                        pass_name="version_min",
                        detail=(
                            f"commit demandé {requested!r} == min_known_good_commit "
                            f"{min_known_good_commit!r}"
                        ),
                    ),
                    source="registry:runtime.min_known_good_commit",
                )
            ]

        # Ancestralité Git non disponible dans le Registry — jamais
        # SUPPORTED/UNSUPPORTED par défaut (Décision 3).
        return [
            _Contribution(
                verdict=CompatibilityVerdict.UNKNOWN,
                reason=CompatibilityReason(
                    pass_name="version_min",
                    detail=(
                        f"commit demandé {requested!r} != min_known_good_commit "
                        f"{min_known_good_commit!r} — ancestralité Git indéterminable"
                    ),
                ),
                missing=("commit_ancestry_data",),
                source="registry:runtime.min_known_good_commit",
            )
        ]

    # ------------------------------------------------------------------
    # PASSE 2 — broken_range (Décision 4)
    # ------------------------------------------------------------------
    @staticmethod
    def _check_broken_ranges(
        requested: str, runtime_descriptor: RuntimeDescriptor
    ) -> list[_Contribution]:
        if _is_comparable_version(requested):
            # PASSE 2 ne s'applique qu'au traitement "commit" — sinon aucune
            # raison émise, verdict de passe non-contributif (Décision 4).
            return []

        contributions: list[_Contribution] = []
        for broken_range in runtime_descriptor.known_broken_ranges:
            if requested in (broken_range.start_commit, broken_range.end_commit):
                contributions.append(
                    _Contribution(
                        verdict=CompatibilityVerdict.UNSUPPORTED,
                        reason=CompatibilityReason(
                            pass_name="broken_range",
                            detail=(
                                f"commit {requested!r} correspond à une borne de la "
                                f"plage cassée [{broken_range.start_commit}.."
                                f"{broken_range.end_commit}] (source={broken_range.source})"
                            ),
                        ),
                        source=broken_range.source,
                    )
                )
            else:
                contributions.append(
                    _Contribution(
                        verdict=CompatibilityVerdict.UNKNOWN,
                        reason=CompatibilityReason(
                            pass_name="broken_range",
                            detail=(
                                f"appartenance de {requested!r} à la plage "
                                f"[{broken_range.start_commit}..{broken_range.end_commit}] "
                                "indéterminable sans ancestralité Git"
                            ),
                        ),
                        missing=("commit_ancestry_data",),
                        # Aucun `source` spécifié par la Décision 4 pour ce
                        # cas (contrairement à la correspondance exacte).
                    )
                )
        return contributions

    # ------------------------------------------------------------------
    # PASSE 3 — required_features (Décision 5, 9)
    # ------------------------------------------------------------------
    @staticmethod
    def _check_features(
        required_features: list[str], runtime_descriptor: RuntimeDescriptor
    ) -> list[_Contribution]:
        contributions: list[_Contribution] = []
        supported_features = runtime_descriptor.supported_features
        # Ordre d'entrée conservé tel quel — ni trié, ni dédupliqué,
        # ni normalisé (Décision 9). Les noms inconnus ont déjà été
        # rejetés par la validation d'entrée de `check()`.
        for feature_name in required_features:
            feature_value = getattr(supported_features, feature_name)
            if not isinstance(feature_value, ValueWithConfidence):
                # Feature connue mais structurellement non comparable en
                # booléen (aujourd'hui : `kv_cache_quant`, `list[str]`) —
                # jamais `AttributeError`, jamais `CompatibilityError`
                # (Décision 5, cas 2).
                contributions.append(
                    _Contribution(
                        verdict=CompatibilityVerdict.UNKNOWN,
                        reason=CompatibilityReason(
                            pass_name="feature",
                            detail=(
                                f"{feature_name!r} n'est pas un indicateur booléen "
                                "comparable — vérification de dtype non implémentée "
                                "par Compatibility Engine à cette étape"
                            ),
                        ),
                        missing=("boolean_feature_check",),
                        source=f"registry:runtime.supported_features.{feature_name}",
                    )
                )
                continue
            contributions.append(
                CompatibilityEngine._contribution_for_feature(feature_name, feature_value)
            )
        return contributions

    @staticmethod
    def _contribution_for_feature(
        feature_name: str, feature_value: ValueWithConfidence[bool]
    ) -> _Contribution:
        """Applique la table de la Décision 7 à une feature booléenne connue.

        Ordre d'évaluation déterministe (Décision 7/PREP_5.4.md) :
        `confidence == UNKNOWN` d'abord (implique `value is None`, cf.
        `ValueWithConfidence.model_post_init`), puis `value is False`, puis
        `confidence == ESTIMATED`, puis `value is True`. Le dernier cas
        (`value is None` avec une `confidence` connue autre que `UNKNOWN`)
        n'est couvert par aucun exemple de DECISIONS_5.4.2A.md ; traité par
        prudence comme `UNKNOWN` plutôt que de deviner un verdict positif
        ou négatif non justifié par le contrat.
        """
        source = feature_value.source

        if feature_value.confidence == Confidence.UNKNOWN:
            return _Contribution(
                verdict=CompatibilityVerdict.UNKNOWN,
                reason=CompatibilityReason(
                    pass_name="feature",
                    detail=f"{feature_name!r} : confidence UNKNOWN dans le Registry",
                ),
                missing=("feature_confidence_data",),
                source=source,
            )
        if feature_value.value is False:
            return _Contribution(
                verdict=CompatibilityVerdict.UNSUPPORTED,
                reason=CompatibilityReason(
                    pass_name="feature",
                    detail=f"{feature_name!r} : non supportée (value=False)",
                ),
                source=source,
            )
        if feature_value.confidence == Confidence.ESTIMATED:
            return _Contribution(
                verdict=CompatibilityVerdict.SUPPORTED_UNVERIFIED,
                reason=CompatibilityReason(
                    pass_name="feature",
                    detail=(f"{feature_name!r} : supportée, confidence ESTIMATED (non confirmée)"),
                ),
                source=source,
            )
        if feature_value.value is True:
            return _Contribution(
                verdict=CompatibilityVerdict.SUPPORTED,
                reason=CompatibilityReason(
                    pass_name="feature",
                    detail=(
                        f"{feature_name!r} : supportée "
                        f"(confidence={feature_value.confidence.value})"
                    ),
                ),
                source=source,
            )
        # value is None avec une confidence connue non-UNKNOWN/ESTIMATED —
        # cas résiduel non spécifié par DECISIONS_5.4.2A.md, voir docstring.
        return _Contribution(
            verdict=CompatibilityVerdict.UNKNOWN,
            reason=CompatibilityReason(
                pass_name="feature",
                detail=(
                    f"{feature_name!r} : value=None avec confidence="
                    f"{feature_value.confidence.value} — cas non spécifié par le contrat"
                ),
            ),
            missing=("feature_confidence_data",),
            source=source,
        )

    # ------------------------------------------------------------------
    # Agrégation finale (Décisions 11, 12)
    # ------------------------------------------------------------------
    @staticmethod
    def _aggregate(contributions: list[_Contribution]) -> CompatibilityResult:
        reasons = [c.reason for c in contributions]

        if not contributions:
            # Aucune contrainte connue applicable — SUPPORTED par défaut
            # (Décision 11, cas de base).
            final_verdict = CompatibilityVerdict.SUPPORTED
            evidence = CompatibilityEvidence(
                evidence_level=_EVIDENCE_LEVEL_BY_VERDICT[final_verdict],
                source=None,
                missing=[],
            )
            return CompatibilityResult(
                verdict=final_verdict,
                reasons=reasons,
                evidence=evidence,
                checked_at=_now_iso8601(),
            )

        final_verdict = max(contributions, key=lambda c: _SEVERITY[c.verdict]).verdict
        cohort = [c for c in contributions if c.verdict == final_verdict]

        missing: list[str] = []
        for contribution in cohort:
            for item in contribution.missing:
                if item not in missing:
                    missing.append(item)

        cohort_sources = {contribution.source for contribution in cohort}
        source = next(iter(cohort_sources)) if len(cohort_sources) == 1 else None

        evidence = CompatibilityEvidence(
            evidence_level=_EVIDENCE_LEVEL_BY_VERDICT[final_verdict],
            source=source,
            missing=missing,
        )

        return CompatibilityResult(
            verdict=final_verdict,
            reasons=reasons,
            evidence=evidence,
            checked_at=_now_iso8601(),
        )


def _now_iso8601() -> str:
    """Horodatage ISO 8601 produit par l'appelant (`engine.py`), conformément
    à `compatibility/types.py` docstring de `CompatibilityResult.checked_at`.
    """
    return datetime.now(UTC).isoformat()
