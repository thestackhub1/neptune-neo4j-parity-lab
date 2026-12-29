output "endpoint" {
  description = "Writer endpoint, or null when disabled."
  value       = var.enabled ? aws_neptune_cluster.this[0].endpoint : null
}

output "port" {
  description = "Neptune port, or null when disabled."
  value       = var.enabled ? aws_neptune_cluster.this[0].port : null
}

output "cluster_resource_id" {
  description = "Immutable cluster resource ID used in Neptune data access policies."
  value       = var.enabled ? aws_neptune_cluster.this[0].cluster_resource_id : null
}

output "data_access_arn" {
  description = "Resource scope for neptune-db IAM data access permissions."
  value = var.enabled ? format(
    "arn:%s:neptune-db:%s:%s:%s/*",
    data.aws_arn.cluster[0].partition,
    data.aws_arn.cluster[0].region,
    data.aws_arn.cluster[0].account,
    aws_neptune_cluster.this[0].cluster_resource_id,
  ) : null
}
