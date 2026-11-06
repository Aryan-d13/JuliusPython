output "dashboard_id" {
  description = "The ID of the Julius operational Cloud Monitoring dashboard."
  value       = google_monitoring_dashboard.julius_dashboard.id
}

output "api_alert_policy_id" {
  description = "The ID of the Cloud Run API error rate alert policy."
  value       = google_monitoring_alert_policy.api_error_rate.id
}

output "db_alert_policy_id" {
  description = "The ID of the Cloud SQL CPU alert policy."
  value       = google_monitoring_alert_policy.db_high_cpu.id
}

