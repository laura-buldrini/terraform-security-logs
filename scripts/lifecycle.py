"""Run the assignment lifecycle; capture real output before destroying resources."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
terraform = shutil.which("terraform") or "./.tools/terraform"
environment = os.environ.copy()
# Use Docker's currently selected context, including Docker Desktop on macOS.
if not environment.get("DOCKER_HOST"):
    environment["DOCKER_HOST"] = subprocess.check_output(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
        text=True).strip()
evidence = ROOT / "evidence"
evidence.mkdir(exist_ok=True)


def run(log, command, allowed=(0,)):
    line = "$ " + " ".join("terraform" if c == terraform else c for c in command) + "\n"
    print(line, end="", flush=True)
    log.write(line)
    log.flush()
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, env=environment)
    for line in process.stdout:
        print(line, end="", flush=True)
        log.write(line)
        log.flush()
    code = process.wait()
    log.write(f"Exit code: {code}\n\n")
    log.flush()
    if code not in allowed:
        raise RuntimeError(f"Command failed ({code}): {command}")


with (evidence / "lifecycle.txt").open("w") as log:
    run(log, [terraform, "version"])
    run(log, ["docker", "version"])
    run(log, ["docker", "ps"])
    run(log, [terraform, "init", "-input=false", "-no-color"])
    run(log, [terraform, "fmt", "-recursive"])
    run(log, [terraform, "validate", "-no-color"])
    run(log, [terraform, "plan", "-input=false", "-no-color", "-out=deployment.tfplan"])
    # Clean up even when an apply or verification step fails.
    try:
        run(log, [terraform, "apply", "-input=false", "-no-color", "deployment.tfplan"])
        run(log, ["docker", "ps"])
        run(log, ["docker", "network", "inspect", "security-monitoring"])
        run(log, [sys.executable, "scripts/verify.py"])
        # Exit 2 means drift and fails this check, even if Terraform itself succeeded.
        run(log, [terraform, "plan", "-input=false", "-no-color", "-detailed-exitcode"])
    finally:
        run(log, [terraform, "destroy", "-input=false", "-auto-approve", "-no-color"])
        run(log, [terraform, "state", "list"])
        run(log, ["docker", "ps", "-a", "--filter", "name=^/collector$", "--filter", "name=^/agent$"])
