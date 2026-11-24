"""Verify real HTTP communication, JSONL records, and restart persistence."""
import json
import subprocess


def run(*args):
    result = subprocess.run(args, check=True, text=True, capture_output=True)
    print(result.stdout, end="", flush=True)
    return result.stdout


network = json.loads(run("docker", "network", "inspect", "security-monitoring"))[0]
assert {c["Name"] for c in network["Containers"].values()} == {"agent", "collector"}
print("PASS: exactly agent and collector are attached to the custom network.")
probe = run("docker", "exec", "agent", "python", "/app/probe.py")
run_id = next(line.split("=", 1)[1] for line in probe.splitlines()
              if line.startswith("TEST_RUN_ID="))
stored = run("docker", "exec", "collector", "cat", "/data/events.jsonl")
records = [json.loads(line) for line in stored.splitlines()]
batch = [r for r in records if r["event_id"].startswith(run_id + "-")]
assert len(batch) == 6, batch
assert sum(r["outcome"] == "success" for r in batch) == 2
assert sum(r["outcome"] == "failure" for r in batch) == 4
print("PASS: six synthetic events (two successes, four failures) stored in events.jsonl.")
mounts = json.loads(run("docker", "inspect", "collector", "--format", "{{json .Mounts}}"))
assert any(m["Type"] == "volume" and m["Name"] == "security-events"
           and m["Destination"] == "/data" for m in mounts)
run("docker", "restart", "collector")
run("docker", "exec", "agent", "python", "-c", "from agent import wait_ready; wait_ready()")
after = run("docker", "exec", "collector", "cat", "/data/events.jsonl")
assert after == stored, "Stored data changed across collector restart"
print("PASS: named volume retained all events across collector restart.")
