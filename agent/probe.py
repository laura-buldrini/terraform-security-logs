"""Integration assertions executed inside the running agent container."""
import json
import urllib.error
import uuid

from agent import generate, http

run_id = uuid.uuid4().hex[:12]
user = generate(run_id)
status, response = http("/alerts")
matches = [a for a in response["alerts"] if a["username"] == user]
assert status == 200 and len(matches) == 1 and matches[0]["failures"] == 3, response
assert not any(a["username"] == user + "-other" for a in response["alerts"]), response
print("PASS: three failed logins trigger an alert; successes and separate users do not.")
print(json.dumps(response, sort_keys=True))
try:
    http("/events", {"username": "missing-required-fields"})
except urllib.error.HTTPError as error:
    assert error.code == 400, error.code
    print("PASS: malformed event rejected with HTTP 400.")
else:
    raise AssertionError("Malformed event was accepted")
print("TEST_RUN_ID=" + run_id)
