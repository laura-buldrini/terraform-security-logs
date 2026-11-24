# Cybersecurity Log Collection

**Selected option: Option 3 — Python Agent + Flask Collector.**

This project demonstrates centralized security monitoring. Terraform manages
two containers on the `security-monitoring` Docker network. A Python agent
sends simulated successful and failed login events to
`http://collector:5000/events`. The Flask collector stores them in
`events.jsonl` on the `security-events` named volume and detects three or more
failed logins for the same user and source IP within 60 seconds.

## Deploy

Run from the repository directory with Docker running, Terraform >=1.14,
and Python >=3.10 installed.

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
```

## Test

```sh
docker ps
docker network inspect security-monitoring
python3 scripts/verify.py
docker exec collector cat /data/events.jsonl
terraform plan
```

The test verifies six events sent using the collector's container name,
brute-force alerts, invalid-event rejection, and persistence after a collector
restart. The second plan should report **No changes**.

## Destroy

```sh
terraform destroy
```

Enter `yes` when prompted. This removes the containers, images, network, and
named volume, including its stored events.
