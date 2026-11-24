"""Synthetic login collector with durable JSONL and rolling failure detection."""
import ipaddress
import json
import os
import threading
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
LOG = Path(os.environ.get("EVENTS_FILE", "/data/events.jsonl"))
LOCK = threading.Lock()  # One Gunicorn process; threads share the append lock.
THRESHOLD = 3
WINDOW_SECONDS = 60


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.post("/events")
def collect():
    event = request.get_json(silent=True)
    if not isinstance(event, dict):
        return jsonify(error="JSON object required"), 400
    for field in ("event_id", "username", "source_ip", "timestamp", "outcome"):
        if not isinstance(event.get(field), str) or not 0 < len(event[field]) <= 128:
            return jsonify(error=f"Invalid {field}"), 400
    try:
        ipaddress.ip_address(event["source_ip"])
        stamp = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
        if stamp.utcoffset() is None:
            raise ValueError("timezone required")
    except ValueError:
        return jsonify(error="Invalid IP or timezone-aware timestamp"), 400
    if event["outcome"] not in ("success", "failure"):
        return jsonify(error="outcome must be success or failure"), 400
    # Allowlist fields and use collector time so a client cannot forge the window.
    record = {key: event[key] for key in
              ("event_id", "username", "source_ip", "timestamp", "outcome")}
    record["received_at"] = datetime.now(timezone.utc).isoformat()
    with LOCK:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    return jsonify(status="stored", event_id=record["event_id"]), 201


@app.get("/alerts")
def alerts():
    now = datetime.now(timezone.utc)
    groups = defaultdict(int)
    with LOCK:
        lines = LOG.read_text().splitlines() if LOG.exists() else []
    for line in lines:
        event = json.loads(line)
        age = (now - datetime.fromisoformat(event["received_at"])).total_seconds()
        if event["outcome"] == "failure" and 0 <= age <= WINDOW_SECONDS:
            groups[(event["username"], event["source_ip"])] += 1
    found = [dict(username=user, source_ip=ip, failures=count,
                  rule="possible_brute_force")
             for (user, ip), count in sorted(groups.items()) if count >= THRESHOLD]
    return jsonify(alerts=found, threshold=THRESHOLD, window_seconds=WINDOW_SECONDS)
