# Run terraform test with Terraform 1.7+ after terraform init -backend=false.
# Synthetic IDs only. No AWS account or live credentials are needed.
mock_provider "aws" {
  mock_data "aws_subnet" {
    defaults = {
      vpc_id                  = "vpc-0123456789abcdef0"
      availability_zone_id    = "use1-az1"
      map_public_ip_on_launch = false
    }
  }
  mock_data "aws_security_group" {
    defaults = { vpc_id = "vpc-0123456789abcdef0" }
  }
}

variables {
  name                       = "parity-p2-test"
  expected_account_id        = "123456789012"
  vpc_id                     = "vpc-0123456789abcdef0"
  subnet_ids                 = ["subnet-00000000000000001", "subnet-00000000000000002"]
  allowed_security_group_ids = ["sg-00000000000000001"]
}

override_data {
  target = data.aws_subnet.neptune["subnet-00000000000000002"]
  values = {
    vpc_id                  = "vpc-0123456789abcdef0"
    availability_zone_id    = "use1-az2"
    map_public_ip_on_launch = false
  }
}

run "default_creates_nothing" {
  command = plan
  assert {
    condition = (
      length(aws_neptune_cluster.this) == 0 &&
      length(aws_neptune_cluster_instance.writer) == 0 &&
      length(aws_neptune_subnet_group.this) == 0 &&
      length(aws_security_group.neptune) == 0 &&
      length(aws_vpc_security_group_ingress_rule.neptune) == 0
    )
    error_message = "The disabled lab must create no resources."
  }
}

run "requires_account" {
  command = plan
  variables {
    enabled             = true
    expected_account_id = null
  }
  expect_failures = [aws_neptune_subnet_group.this]
}

run "rejects_invalid_account" {
  command = plan
  variables {
    enabled             = true
    expected_account_id = "123"
  }
  expect_failures = [var.expected_account_id]
}

run "requires_runner" {
  command = plan
  variables {
    enabled                    = true
    allowed_security_group_ids = []
  }
  expect_failures = [aws_neptune_subnet_group.this]
}

run "requires_two_distinct_subnets" {
  command = plan
  variables {
    enabled    = true
    subnet_ids = ["subnet-00000000000000001", "subnet-00000000000000001"]
  }
  expect_failures = [aws_neptune_subnet_group.this]
}

run "requires_two_zones" {
  command = plan
  variables { enabled = true }
  override_data {
    target = data.aws_subnet.neptune["subnet-00000000000000001"]
    values = { vpc_id = "vpc-0123456789abcdef0", availability_zone_id = "use1-az2", map_public_ip_on_launch = false }
  }
  expect_failures = [aws_neptune_subnet_group.this]
}

run "rejects_auto_public_ipv4" {
  command = plan
  variables { enabled = true }
  override_data {
    target = data.aws_subnet.neptune["subnet-00000000000000001"]
    values = { vpc_id = "vpc-0123456789abcdef0", availability_zone_id = "use1-az1", map_public_ip_on_launch = true }
  }
  expect_failures = [aws_neptune_subnet_group.this]
}

run "rejects_runner_in_another_vpc" {
  command = plan
  variables { enabled = true }
  override_data {
    target = data.aws_security_group.runner["sg-00000000000000001"]
    values = { vpc_id = "vpc-00000000000000002" }
  }
  expect_failures = [aws_neptune_subnet_group.this]
}

run "rejects_subnet_in_another_vpc" {
  command = plan
  variables { enabled = true }
  override_data {
    target = data.aws_subnet.neptune["subnet-00000000000000001"]
    values = { vpc_id = "vpc-00000000000000002", availability_zone_id = "use1-az1", map_public_ip_on_launch = false }
  }
  expect_failures = [aws_neptune_subnet_group.this]
}

run "single_private_writer" {
  command = plan
  variables { enabled = true }
  assert {
    condition = (
      length(aws_neptune_cluster.this) == 1 &&
      length(aws_neptune_cluster_instance.writer) == 1 &&
      aws_neptune_cluster.this[0].storage_encrypted &&
      aws_neptune_cluster.this[0].iam_database_authentication_enabled &&
      aws_neptune_cluster.this[0].storage_type == "standard" &&
      aws_neptune_cluster.this[0].engine_version == var.engine_version &&
      aws_neptune_cluster_instance.writer[0].instance_class == "db.t4g.medium" &&
      !aws_neptune_cluster_instance.writer[0].publicly_accessible &&
      !aws_neptune_cluster_instance.writer[0].auto_minor_version_upgrade
    )
    error_message = "Expected one private, encrypted, IAM-authenticated Neptune Standard writer with a pinned engine."
  }
  assert {
    condition = (
      length(aws_vpc_security_group_ingress_rule.neptune) == 1 &&
      alltrue([for rule in aws_vpc_security_group_ingress_rule.neptune :
        rule.ip_protocol == "tcp" && rule.from_port == 8182 && rule.to_port == 8182 &&
        rule.referenced_security_group_id == var.allowed_security_group_ids[0] &&
        rule.cidr_ipv4 == null && rule.cidr_ipv6 == null
      ])
    )
    error_message = "Only the runner security group may connect on TCP 8182."
  }
}
