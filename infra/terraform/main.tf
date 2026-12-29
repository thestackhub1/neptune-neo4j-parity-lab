# Short-lived Neptune Database cluster for the synthetic Phase 2 checks.
locals {
  count = var.enabled ? 1 : 0
  name  = coalesce(var.name, "parity-phase2")
  port  = 8182
}

data "aws_subnet" "neptune" {
  for_each = var.enabled ? toset(var.subnet_ids) : toset([])
  id       = each.value
}

data "aws_security_group" "runner" {
  for_each = var.enabled ? toset(var.allowed_security_group_ids) : toset([])
  id       = each.value
}

resource "aws_neptune_subnet_group" "this" {
  count      = local.count
  name       = "${local.name}-subnets"
  subnet_ids = var.subnet_ids

  lifecycle {
    precondition {
      condition = (
        var.name != null &&
        var.expected_account_id != null &&
        var.vpc_id != "" &&
        length(toset(var.subnet_ids)) >= 2 &&
        length(var.allowed_security_group_ids) >= 1
      )
      error_message = "Enabling Phase 2 requires a unique name, the approved AWS account ID, a VPC ID, at least two distinct subnets, and a runner security group."
    }

    precondition {
      condition = (
        alltrue([
          for subnet in data.aws_subnet.neptune :
          subnet.vpc_id == var.vpc_id && !subnet.map_public_ip_on_launch
        ]) &&
        length(toset([for subnet in data.aws_subnet.neptune : subnet.availability_zone_id])) >= 2
      )
      error_message = "Neptune subnets must belong to the selected VPC, span at least two Availability Zones, and disable automatic public IP assignment."
    }

    precondition {
      condition = alltrue([
        for group in data.aws_security_group.runner : group.vpc_id == var.vpc_id
      ])
      error_message = "Runner security groups must belong to the selected VPC."
    }
  }
}

resource "aws_security_group" "neptune" {
  count       = local.count
  name        = "${local.name}-neptune"
  description = "Neptune access for the parity check"
  vpc_id      = var.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "neptune" {
  for_each                     = data.aws_security_group.runner
  security_group_id            = aws_security_group.neptune[0].id
  referenced_security_group_id = each.value.id
  ip_protocol                  = "tcp"
  from_port                    = local.port
  to_port                      = local.port
}

resource "aws_neptune_cluster" "this" {
  count                               = local.count
  cluster_identifier                  = local.name
  engine                              = "neptune"
  engine_version                      = var.engine_version
  neptune_subnet_group_name           = aws_neptune_subnet_group.this[0].name
  vpc_security_group_ids              = [aws_security_group.neptune[0].id]
  port                                = local.port
  iam_database_authentication_enabled = true
  storage_encrypted                   = true
  storage_type                        = "standard"
  backup_retention_period             = 1
  deletion_protection                 = false
  skip_final_snapshot                 = true
  apply_immediately                   = true
}

resource "aws_neptune_cluster_instance" "writer" {
  count                      = local.count
  identifier                 = "${local.name}-writer"
  cluster_identifier         = aws_neptune_cluster.this[0].id
  engine                     = "neptune"
  instance_class             = var.instance_class
  neptune_subnet_group_name  = aws_neptune_subnet_group.this[0].name
  port                       = local.port
  publicly_accessible        = false
  auto_minor_version_upgrade = false
  skip_final_snapshot        = true
  apply_immediately          = true
}

data "aws_arn" "cluster" {
  count = local.count
  arn   = aws_neptune_cluster.this[0].arn
}
