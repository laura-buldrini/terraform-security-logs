"""Generate six synthetic login events and send them through Docker DNS."""
import argparse
import json
import os
import signal
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

BASE_URL = os.environ.get("COLLECTOR_URL", "http://collector:5000")


def http(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as response:
        return response.status, json.load(response)


def wait_ready():
    for _ in range(60):
        try:
            if http("/health")[0] == 200:
                return
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(1)
    raise RuntimeError("Collector did not become ready")


def generate(run_id):
    wait_ready()
    user = "synthetic-" + run_id
    for index, outcome in enumerate(["failure"] * 3 + ["success", "failure", "success"]):
        event = dict(event_id=f"{run_id}-{index}", username=user if index < 4 else user + "-other",
                     source_ip="192.0.2.10", outcome=outcome,
                     timestamp=datetime.now(timezone.utc).isoformat())
        status, body = http("/events", event)
        if status != 201:
            raise RuntimeError(body)
        print(json.dumps(dict(url=BASE_URL + "/events", http_status=status, **event)), flush=True)
    return user


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--run-id", default=uuid.uuid4().hex[:12])
    args = parser.parse_args()
    generate(args.run_id)
    if not args.once:
        # Keep the second Terraform-managed container available for DNS tests.
        stop = threading.Event()
        signal.signal(signal.SIGTERM, lambda *_: stop.set())
        signal.signal(signal.SIGINT, lambda *_: stop.set())
        stop.wait()
