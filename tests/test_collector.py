"""Fast collector tests; the separate Docker verification checks the deployment."""
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "collector_app", Path(__file__).resolve().parents[1] / "collector" / "app.py")
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        collector.LOG = Path(self.temp.name) / "events.jsonl"
        self.client = collector.app.test_client()

    def send(self, outcome="failure", username="synthetic-user", ip="192.0.2.10"):
        return self.client.post("/events", json={
            "event_id": "test-event", "username": username, "source_ip": ip,
            "timestamp": datetime.now(timezone.utc).isoformat(), "outcome": outcome})

    def test_threshold_and_grouping(self):
        for _ in range(2):
            self.assertEqual(self.send().status_code, 201)
        self.assertEqual(self.client.get("/alerts").json["alerts"], [])
        self.send("success")
        self.send(username="other-user")
        self.send(ip="192.0.2.11")
        self.assertEqual(self.client.get("/alerts").json["alerts"], [])
        self.send()
        alerts = self.client.get("/alerts").json["alerts"]
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["failures"], 3)
        self.assertEqual(len(collector.LOG.read_text().splitlines()), 6)

    def test_expired_failures_do_not_alert(self):
        for _ in range(3):
            self.send()
        records = [json.loads(line) for line in collector.LOG.read_text().splitlines()]
        old = (datetime.now(timezone.utc) - timedelta(seconds=61)).isoformat()
        for record in records:
            record["received_at"] = old
        collector.LOG.write_text("".join(json.dumps(r) + "\n" for r in records))
        self.assertEqual(self.client.get("/alerts").json["alerts"], [])

    def test_invalid_events_are_not_stored(self):
        for payload in ({}, [], {"username": "incomplete"}):
            self.assertEqual(self.client.post("/events", json=payload).status_code, 400)
        self.assertEqual(self.send(outcome="unknown").status_code, 400)
        self.assertEqual(self.send(ip="invalid").status_code, 400)
        self.assertFalse(collector.LOG.exists())


if __name__ == "__main__":
    unittest.main()
