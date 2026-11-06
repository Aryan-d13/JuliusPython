# Operational Cloud Monitoring Dashboard for Julius Platform
resource "google_monitoring_dashboard" "julius_dashboard" {
  dashboard_json = jsonencode({
    displayName = "Julius Platform Operational Dashboard (${var.environment})"
    gridLayout = {
      columns = "2"
      widgets = [
        # Widget 1: Cloud Run API Request Volume & Latency
        {
          title = "API Request Rate (req/sec)"
          xyChart = {
            dataSets = [{
              timeSeriesQuery = {
                timeSeriesFilter = {
                  filter = "metric.type=\"run.googleapis.com/request_count\" resource.type=\"cloud_run_revision\" resource.label.service_name=\"${var.cloud_run_service_name}\""
                  aggregation = {
                    perSeriesAligner   = "ALIGN_RATE"
                    alignmentPeriod    = "60s"
                    crossSeriesReducer = "REDUCE_SUM"
                  }
                }
              }
            }]
          }
        },
        # Widget 2: Cloud Run 5xx Server Error Rate
        {
          title = "API 5xx Error Count"
          xyChart = {
            dataSets = [{
              timeSeriesQuery = {
                timeSeriesFilter = {
                  filter = "metric.type=\"run.googleapis.com/request_count\" resource.type=\"cloud_run_revision\" resource.label.service_name=\"${var.cloud_run_service_name}\" metric.label.response_code_class=\"5xx\""
                  aggregation = {
                    perSeriesAligner   = "ALIGN_RATE"
                    alignmentPeriod    = "60s"
                    crossSeriesReducer = "REDUCE_SUM"
                  }
                }
              }
            }]
          }
        },
        # Widget 3: Cloud SQL CPU Utilization
        {
          title = "Cloud SQL PostgreSQL CPU Utilization"
          xyChart = {
            dataSets = [{
              timeSeriesQuery = {
                timeSeriesFilter = {
                  filter = "metric.type=\"cloudsql.googleapis.com/database/cpu/utilization\" resource.type=\"cloudsql_database\" resource.label.database_id=\"${var.project_id}:${var.cloud_sql_instance_name}\""
                  aggregation = {
                    perSeriesAligner   = "ALIGN_MEAN"
                    alignmentPeriod    = "60s"
                    crossSeriesReducer = "REDUCE_MEAN"
                  }
                }
              }
            }]
          }
        },
        # Widget 4: GPU Compute Engine Instance Group CPU
        {
          title = "GPU Worker Compute Engine CPU Utilization"
          xyChart = {
            dataSets = [{
              timeSeriesQuery = {
                timeSeriesFilter = {
                  filter = "metric.type=\"compute.googleapis.com/instance/cpu/utilization\" resource.type=\"gce_instance\" metadata.system.labels.application=\"julius\""
                  aggregation = {
                    perSeriesAligner   = "ALIGN_MEAN"
                    alignmentPeriod    = "60s"
                    crossSeriesReducer = "REDUCE_MEAN"
                  }
                }
              }
            }]
          }
        }
      ]
    }
  })
}

# Alert Policy: Cloud Run High 5xx Error Rate (>5% over 5 minutes)
resource "google_monitoring_alert_policy" "api_error_rate" {
  display_name = "Julius API 5xx Error Spike (${var.environment})"
  combiner     = "OR"

  conditions {
    display_name = "Cloud Run 5xx errors > 5 req/sec"
    condition_threshold {
      filter          = "metric.type=\"run.googleapis.com/request_count\" resource.type=\"cloud_run_revision\" resource.label.service_name=\"${var.cloud_run_service_name}\" metric.label.response_code_class=\"5xx\""
      duration        = "300s"
      comparison      = "COMPARISON_GT"
      threshold_value = 5.0
      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_RATE"
        cross_series_reducer = "REDUCE_SUM"
      }
    }
  }

  documentation {
    content   = "The Julius REST API service is experiencing elevated 5xx error rates. Inspect Cloud Run logs."
    mime_type = "text/markdown"
  }
}

# Alert Policy: Cloud SQL Database High CPU (>80% over 5 minutes)
resource "google_monitoring_alert_policy" "db_high_cpu" {
  display_name = "Julius Cloud SQL High CPU (${var.environment})"
  combiner     = "OR"

  conditions {
    display_name = "PostgreSQL CPU utilization > 80%"
    condition_threshold {
      filter          = "metric.type=\"cloudsql.googleapis.com/database/cpu/utilization\" resource.type=\"cloudsql_database\" resource.label.database_id=\"${var.project_id}:${var.cloud_sql_instance_name}\""
      duration        = "300s"
      comparison      = "COMPARISON_GT"
      threshold_value = 0.80
      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_MEAN"
        cross_series_reducer = "REDUCE_MEAN"
      }
    }
  }

  documentation {
    content   = "Julius Cloud SQL PostgreSQL instance CPU is above 80%. Check for query bottlenecks or consider scaling tier."
    mime_type = "text/markdown"
  }
}

