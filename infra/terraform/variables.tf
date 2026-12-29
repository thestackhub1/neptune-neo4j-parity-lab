variable "enabled" {
  description = "Create the phase 2 Neptune resources. Leave false until the plan and cost are approved."
  type        = bool
  default     = false
}

variable "name" {
  description = "Unique cluster name for this run within the AWS account and region."
  type        = string
  default     = null

  validation {
    condition     = var.name == null ? true : can(regex("^[a-z][a-z0-9-]{1,46}[a-z0-9]$", var.name)) && !strcontains(var.name, "--")
    error_message = "Use a name of 3–48 lowercase letters, digits or hyphens. Start with a letter, end with a letter or digit, and avoid consecutive hyphens."
  }
}

variable "expected_account_id" {
  description = "Approved 12-digit AWS account ID. Required when enabling Phase 2."
  type        = string
  default     = null

  validation {
    condition     = var.expected_account_id == null ? true : can(regex("^[0-9]{12}$", var.expected_account_id))
    error_message = "The expected AWS account ID must contain exactly 12 digits."
  }
}

variable "region" {
  description = "AWS region for the phase 2 check."
  type        = string
  default     = "us-east-1"
}

variable "engine_version" {
  description = "Neptune engine version. Keep in line with PARITY_TARGET_ENGINE."
  type        = string
  default     = "1.5.0.1"
}

variable "instance_class" {
  description = "Provisioned Neptune writer size. Review pricing and availability before changing the default."
  type        = string
  default     = "db.t4g.medium"
}

variable "subnet_ids" {
  description = "Existing private subnets in the selected VPC and in at least two Availability Zones."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for id in var.subnet_ids : can(regex("^subnet-[0-9a-f]+$", id))])
    error_message = "Each subnet ID must start with subnet- and end with a hexadecimal ID."
  }
}

variable "allowed_security_group_ids" {
  description = "Existing runner security groups in the selected VPC that can reach Neptune on port 8182."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for id in var.allowed_security_group_ids : can(regex("^sg-[0-9a-f]+$", id))])
    error_message = "Each runner security group ID must start with sg- and end with a hexadecimal ID."
  }
}

variable "vpc_id" {
  description = "Existing VPC for the Neptune cluster and runner."
  type        = string
  default     = ""

  validation {
    condition     = var.vpc_id == "" || can(regex("^vpc-[0-9a-f]+$", var.vpc_id))
    error_message = "The VPC ID must start with vpc- and end with a hexadecimal ID."
  }
}
