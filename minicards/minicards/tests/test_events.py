import unittest

from minicards.domain.events import EventBus


class EventBusTest(unittest.TestCase):
    def test_subscribers_receive_the_payload(self):
        bus, seen = EventBus(), []
        bus.subscribe("x", lambda value: seen.append(value))
        bus.publish("x", value=42)
        self.assertEqual(seen, [42])

    def test_unsubscribe_stops_delivery(self):
        bus, seen = EventBus(), []
        stop = bus.subscribe("x", lambda value: seen.append(value))
        stop()
        bus.publish("x", value=1)
        self.assertEqual(seen, [])

    def test_a_failing_subscriber_does_not_break_the_others(self):
        bus, seen = EventBus(), []

        def broken(value):
            raise RuntimeError("add-on com defeito")

        bus.subscribe("x", broken)
        bus.subscribe("x", lambda value: seen.append(value))
        with self.assertLogs("minicards.domain.events", level="ERROR"):
            bus.publish("x", value=7)
        self.assertEqual(seen, [7])


if __name__ == "__main__":
    unittest.main()
