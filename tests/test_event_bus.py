import pytest
from hermes.communication.event_bus import EventBus


@pytest.fixture
def bus():
    return EventBus()


class TestEventBus:

    def test_publish_and_receive(self, bus):
        received = []
        bus.subscribe("test.topic", lambda e: received.append(e))
        bus.publish("test.topic", {"msg": "hello"})
        assert len(received) == 1
        assert received[0].payload["msg"] == "hello"

    def test_wildcard_subscription(self, bus):
        received = []
        bus.subscribe("*", lambda e: received.append(e))
        bus.publish("topic.a", {"x": 1})
        bus.publish("topic.b", {"x": 2})
        assert len(received) == 2

    def test_unsubscribe(self, bus):
        received = []
        handler = lambda e: received.append(e)
        bus.subscribe("ev", handler)
        bus.unsubscribe("ev", handler)
        bus.publish("ev", {})
        assert len(received) == 0

    def test_history(self, bus):
        bus.publish("x", {"a": 1})
        bus.publish("x", {"a": 2})
        bus.publish("y", {"b": 3})
        h = bus.history(topic="x")
        assert len(h) == 2

    def test_handler_exception_does_not_crash_bus(self, bus):
        def bad_handler(e):
            raise RuntimeError("oops")
        bus.subscribe("safe", bad_handler)
        bus.publish("safe", {"data": 1})  # should not raise

    def test_event_to_json(self, bus):
        import json
        bus.publish("json.test", {"key": "val"}, sender="test")
        e = bus.history()[-1]
        data = json.loads(e.to_json())
        assert data["topic"] == "json.test"
        assert data["payload"]["key"] == "val"
