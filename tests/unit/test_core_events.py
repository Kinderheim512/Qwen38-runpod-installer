"""Tests de core/events.py — EventBus (ÉTAPE 4.2 §2, usage illustré ÉTAPE 4.3 §4)."""

from qwen38_installer.core.events import Event, EventBus


def test_emit_returns_the_event() -> None:
    bus = EventBus()
    event = bus.emit("download_retry", file="model.gguf", attempt=1)
    assert isinstance(event, Event)
    assert event.event_type == "download_retry"
    assert event.payload == {"file": "model.gguf", "attempt": 1}


def test_emit_without_subscriber_does_not_raise() -> None:
    bus = EventBus()
    event = bus.emit("no_one_listens")
    assert event.event_type == "no_one_listens"


def test_subscribe_and_receive_event() -> None:
    bus = EventBus()
    received: list[Event] = []
    bus.subscribe("state_transition", received.append)
    bus.emit("state_transition", from_state="INIT", to_state="HARDWARE_DETECTION")
    assert len(received) == 1
    assert received[0].payload["from_state"] == "INIT"


def test_subscriber_only_receives_its_event_type() -> None:
    bus = EventBus()
    received: list[Event] = []
    bus.subscribe("download_retry", received.append)
    bus.emit("state_transition")
    assert received == []


def test_multiple_subscribers_all_receive_the_event() -> None:
    bus = EventBus()
    calls: list[str] = []
    bus.subscribe("x", lambda e: calls.append("first"))
    bus.subscribe("x", lambda e: calls.append("second"))
    bus.emit("x")
    assert calls == ["first", "second"]


def test_subscribers_are_called_in_subscription_order() -> None:
    bus = EventBus()
    order: list[int] = []
    for i in range(5):
        # L'IIFE externe capture `i` par valeur (idiome correct) ; B023 est un
        # faux positif ici, ruff ne reconnaît pas ce patron. Ne pas modifier
        # la logique testée — supprimer uniquement l'avertissement.
        bus.subscribe("ordered", (lambda i: lambda e: order.append(i))(i))  # noqa: B023
    bus.emit("ordered")
    assert order == [0, 1, 2, 3, 4]


def test_subscribe_all_receives_every_event_type() -> None:
    bus = EventBus()
    received: list[Event] = []
    bus.subscribe_all(received.append)
    bus.emit("a")
    bus.emit("b")
    assert [e.event_type for e in received] == ["a", "b"]


def test_unsubscribe_removes_the_exact_handler_reference() -> None:
    bus = EventBus()
    received: list[Event] = []

    def handler(event: Event) -> None:
        received.append(event)

    bus.subscribe("x", handler)
    bus.unsubscribe("x", handler)
    bus.emit("x")
    assert received == []


def test_handler_error_is_isolated_and_does_not_stop_other_subscribers() -> None:
    bus = EventBus()
    calls: list[str] = []

    def failing_handler(event: Event) -> None:
        raise RuntimeError("boom")

    def working_handler(event: Event) -> None:
        calls.append("worked")

    bus.subscribe("x", failing_handler)
    bus.subscribe("x", working_handler)
    bus.emit("x")  # ne doit pas lever, malgré failing_handler
    assert calls == ["worked"]


def test_on_handler_error_callback_is_invoked() -> None:
    errors: list[tuple[str, BaseException]] = []
    bus = EventBus(on_handler_error=lambda event_type, exc: errors.append((event_type, exc)))

    def failing_handler(event: Event) -> None:
        raise ValueError("échec attendu")

    bus.subscribe("x", failing_handler)
    bus.emit("x")
    assert len(errors) == 1
    assert errors[0][0] == "x"
    assert isinstance(errors[0][1], ValueError)


def test_event_deployment_id_is_optional() -> None:
    event = Event(event_type="hardware_detection_started")
    assert event.deployment_id is None


def test_event_deployment_id_can_be_set_via_emit() -> None:
    bus = EventBus()
    event = bus.emit("state_transition", deployment_id="plan-123", to_state="DECISION")
    assert event.deployment_id == "plan-123"
    assert event.payload == {"to_state": "DECISION"}


def test_event_has_a_timestamp() -> None:
    event = Event(event_type="x")
    assert isinstance(event.timestamp, str)
    assert event.timestamp  # non vide
