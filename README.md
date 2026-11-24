# Cybersecurity log collection with Terraform

**Selected option: 3 — Python Agent + Flask Collector.** Terraform provisions
exactly two containers (`agent` and `collector`), one custom Docker network
(`security-monitoring`), and one named volume (`security-events`). The Python
agent sends synthetic successful and failed login events as JSON to
`http://collector:5000/events`, using Docker DNS. Flask validates the events and
appends them to `/data/events.jsonl` on the volume.

The additional security capability is a rolling brute-force detection rule:
`GET /alerts` reports three or more failed logins for the same user/source IP
within 60 seconds, using collector receipt time. This demonstrates centralized
security monitoring and durable audit logs, useful as a small SIEM ingestion
foundation. All identities and IPs are synthetic. This local learning demo has
no authentication/TLS and publishes no host ports; production deployment would
also need access controls, log rotation, and a scalable event store.

## Deploy, test, and destroy

Install Terraform >=1.14 and Docker Desktop (or Docker Engine), start Docker,
and use Python >=3.10 for the host verification scripts. The Docker provider
uses `DOCKER_HOST`; set it from your active context on macOS:

```sh
export DOCKER_HOST="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"
terraform version
docker version
docker ps
terraform init
terraform fmt
terraform validate
terraform plan -out=deployment.tfplan
terraform apply deployment.tfplan
docker ps
docker network inspect security-monitoring
python3 scripts/verify.py
terraform plan -detailed-exitcode  # Must print No changes and return 0
terraform destroy                # Confirm yes after saving evidence
```

For a complete run with saved terminal evidence and automatic cleanup:

```sh
python3 scripts/lifecycle.py
```

The script also supports the project-local `.tools/terraform` binary. It saves
the actual lifecycle output in `evidence/lifecycle.txt`, including verification,
the second plan, and destroy. Review the file before submitting it to Canvas.
The named volume survives collector restart; `terraform destroy` removes it and
its data, so export evidence first. Images are built by Terraform from the two
Dockerfiles; source hashes trigger rebuilds when application files change.
Commit the generated `.terraform.lock.hcl` to pin the selected provider.

## What the test verifies

`scripts/verify.py` executes a probe inside the existing agent container. It
sends six uniquely identified events via HTTP to `collector`, verifies the
brute-force alert and absence of an alert for a separate low-failure user,
checks malformed JSON event rejection (HTTP 400), and inspects the collector's
actual JSONL file. It checks that all six test events are stored and that the
named volume retains the entire file after restarting the collector. It creates
no additional containers. The agent sends one batch at startup and remains
available for tests; rerun a batch with:

```sh
docker exec agent python agent.py --once
docker exec collector cat /data/events.jsonl
```

Submit the GitHub repository URL plus the terminal evidence in Canvas. The
project includes no real secrets or login data; Terraform state, plans, provider
downloads, local tools, and credentials are excluded through `.gitignore`.

Local collector tests (with Flask installed) are available via
`python3 -m unittest discover -s tests -v`; they also test alert expiration.
