output "instance_template_id" {
  description = "The ID of the GPU Worker Compute Engine instance template."
  value       = google_compute_instance_template.gpu_worker.id
}

output "instance_group_manager_id" {
  description = "The ID of the Regional Managed Instance Group (MIG)."
  value       = google_compute_region_instance_group_manager.gpu_mig.id
}

output "instance_group" {
  description = "The URL of the instance group managed by the MIG."
  value       = google_compute_region_instance_group_manager.gpu_mig.instance_group
}

