output "uploads_bucket_name" {
  description = "The name of the GCS bucket for client media uploads."
  value       = google_storage_bucket.uploads.name
}

output "uploads_bucket_url" {
  description = "The gs:// URI of the client uploads bucket."
  value       = google_storage_bucket.uploads.url
}

output "scratch_bucket_name" {
  description = "The name of the GCS bucket for intermediate processing scratch files."
  value       = google_storage_bucket.scratch.name
}

output "scratch_bucket_url" {
  description = "The gs:// URI of the temporary scratch bucket."
  value       = google_storage_bucket.scratch.url
}

output "rendered_bucket_name" {
  description = "The name of the GCS bucket for final rendered clips and subtitles."
  value       = google_storage_bucket.rendered.name
}

output "rendered_bucket_url" {
  description = "The gs:// URI of the rendered clips bucket."
  value       = google_storage_bucket.rendered.url
}

