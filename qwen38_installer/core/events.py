"""qwen38_installer.core.events — EventBus minimal et événements applicatifs.

Contrat de référence : ÉTAPE 4.2 §2 (arborescence : « core/events.py #
EventBus, dataclasses d'événements ») et usage illustré en ÉTAPE 4.3 §4
(`self._events.emit("download_retry", file=f, attempt=attempt, reason=...)`).

Ce module reste volontairement simple (ÉTAPE 5.1 §14) : pas de stockage
persistant, pas de retry, pas de backend d'observabilité, pas de telemetry
externe. Ces responsabilités appartiennent à `logging/structured.py`
(`StructuredEvent`, `emit()`, masquage de secrets — ÉTAPE 4.2 §24), hors
périmètre de l'ÉTAPE 5.1. `Event` (ce module) et `StructuredEvent`
(logging/, futur) sont deux objets distincts : le second est un modèle
Pydantic sérialisé/journalisé et masqué, obligatoirement rattaché à un
`deployment_id` ; le premier est un objet transitoire en mémoire, utilisé par
les modules métier pour publier un événement avant même qu'un `deployment_id`
existe (ex. pendant `HARDWARE_DETECTION`, avant `PLAN_CREATED`) — d'où son
`deployment_id` optionnel ici.

`core` reste la couche la plus basse (ÉTAPE 5.1 §32) : ce module ne dépend
d'aucun autre sous-package du projet.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

EventHandler = Callable[["Event"], None]


@dataclass(frozen=True)
class Event:
    """Événement applicatif transitoire (objet interne non sérialisé -> dataclass,
    cohérent avec la stratégie Pydantic v2 uniquement pour les contrats
    sérialisables, ÉTAPE 4.2 §1)."""

    event_type: str
    payload: dict[str, Any] = field(default_factory=dict)
    deployment_id: str | None = None
    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class EventBus:
    """Bus publish/subscribe synchrone, strictement en mémoire.

    Décisions de tooling prises à l'ÉTAPE 5.1 (non architecturales — le
    contrat ÉTAPE 4.2 ne précise pas ces détails, documentées dans
    HANDOFF_5.1.md) :

    - Ordre : les abonnés d'un même `event_type`, puis les abonnés globaux
      (`subscribe_all`), sont appelés dans leur ordre d'abonnement
      (déterministe).
    - Isolation des erreurs : une exception levée par un abonné est capturée
      et n'interrompt ni les abonnés suivants ni l'appelant de `emit()`. Si
      `on_handler_error` est fourni au constructeur, il est invoqué avec
      `(event_type, exception)` pour chaque erreur ainsi isolée ; sinon
      l'erreur est silencieusement absorbée. Aucun retry n'est implémenté.
    """

    def __init__(
        self, *, on_handler_error: Callable[[str, BaseException], None] | None = None
    ) -> None:
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)
        self._global_subscribers: list[EventHandler] = []
        self._on_handler_error = on_handler_error

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """Abonne `handler` aux événements de type `event_type` uniquement."""
        self._subscribers[event_type].append(handler)

    def subscribe_all(self, handler: EventHandler) -> None:
        """Abonne `handler` à TOUS les événements, quel que soit `event_type`."""
        self._global_subscribers.append(handler)

    def unsubscribe(self, event_type: str, handler: EventHandler) -> None:
        """Désabonne `handler` de `event_type`. Sans effet s'il n'était pas abonné."""
        if handler in self._subscribers[event_type]:
            self._subscribers[event_type].remove(handler)

    def emit(self, event_type: str, *, deployment_id: str | None = None, **payload: Any) -> Event:
        """Construit un `Event` et le distribue aux abonnés concernés.

        Toujours retourne l'`Event` construit, même si aucun abonné n'est
        enregistré pour ce type (émission sans effet, pas d'erreur)."""
        event = Event(event_type=event_type, payload=payload, deployment_id=deployment_id)
        handlers = [*self._subscribers.get(event_type, []), *self._global_subscribers]
        for handler in handlers:
            try:
                handler(event)
            except Exception as exc:  # isolation volontaire, voir docstring de la classe
                if self._on_handler_error is not None:
                    self._on_handler_error(event_type, exc)
        return event
