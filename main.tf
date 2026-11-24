resource "docker_network" "security" {
  name = "security-monitoring"
}

resource "docker_volume" "events" {
  name = "security-events"
}

resource "docker_image" "collector" {
  name = "security-collector:local"
  build {
    context = abspath("${path.module}/collector")
  }
  triggers = {
    source = sha256(join("", [for file in [".dockerignore", "Dockerfile", "app.py", "requirements.txt"] : filesha256("${path.module}/collector/${file}")]))
  }
}

resource "docker_image" "agent" {
  name = "security-agent:local"
  build {
    context = abspath("${path.module}/agent")
  }
  triggers = {
    source = sha256(join("", [for file in [".dockerignore", "Dockerfile", "agent.py", "probe.py"] : filesha256("${path.module}/agent/${file}")]))
  }
}

resource "docker_container" "collector" {
  name    = "collector"
  image   = docker_image.collector.image_id
  restart = "unless-stopped"

  networks_advanced {
    name = docker_network.security.name
  }

  volumes {
    volume_name    = docker_volume.events.name
    container_path = "/data"
  }

  healthcheck {
    test         = ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:5000/health', timeout=2)"]
    interval     = "5s"
    timeout      = "3s"
    start_period = "5s"
    retries      = 10
  }
}

resource "docker_container" "agent" {
  name    = "agent"
  image   = docker_image.agent.image_id
  restart = "unless-stopped"
  env     = ["COLLECTOR_URL=http://collector:5000"]

  networks_advanced {
    name = docker_network.security.name
  }

  depends_on = [docker_container.collector]
}
