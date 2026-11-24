output "collector_url" {
  description = "Internal URL resolved through Docker DNS from the agent."
  value       = "http://collector:5000/events"
}

output "event_storage" {
  value = "security-events:/data/events.jsonl"
}
