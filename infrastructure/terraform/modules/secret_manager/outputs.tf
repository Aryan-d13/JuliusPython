output "db_password_secret_id" {
  description = "The secret ID for the Cloud SQL PostgreSQL password."
  value       = google_secret_manager_secret.db_password.secret_id
}

output "db_password_value" {
  description = "The auto-generated database master password value."
  value       = random_password.db_password.result
  sensitive   = true
}

output "gemini_api_key_secret_id" {
  description = "The secret ID for the Gemini API key."
  value       = google_secret_manager_secret.gemini_api_key.secret_id
}

output "openai_api_key_secret_id" {
  description = "The secret ID for the OpenAI API key."
  value       = google_secret_manager_secret.openai_api_key.secret_id
}

output "api_auth_key_secret_id" {
  description = "The secret ID for the internal API key."
  value       = google_secret_manager_secret.api_auth_key.secret_id
}

