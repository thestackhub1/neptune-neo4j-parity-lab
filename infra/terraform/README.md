# Phase 2 Neptune Database infrastructure

Terraform provisions one private, encrypted Neptune Standard writer with IAM database authentication. The default plan creates no resources. Use a fresh cluster for synthetic data and destroy it the same day.

## Cost before applying

The AWS public price in `us-east-1` is **$0.093 per hour** for one Neptune Standard `db.t4g.medium` writer, or **$0.372 for four hours of compute**. Standard storage costs $0.10 per GB-month and I/O costs $0.20 per million requests. T4g can also incur surplus CPU credit charges. These prices exclude taxes, runner and networking costs, and account-specific credits. This module uses existing networking and a supplied runner. Set a time and spend limit before you start, and include time for provisioning and teardown. [AWS Neptune pricing](https://aws.amazon.com/neptune/pricing/) · [AWS us-east-1 rate card](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonNeptune/current/us-east-1/index.json)

## Prerequisites

- An approved AWS account and role for Terraform, with a reviewed cost limit. Use the same account and region for planning, applying, and teardown. Set `expected_account_id` to the approved account. The Terraform provider rejects credentials for any other account.
- An existing VPC with private subnets in at least two Availability Zones. Check the associated route tables. Terraform verifies VPC membership, AZ spread, and that the selected subnets do not assign public IPv4 addresses at launch.
- An existing runner in the same VPC. Its security group must allow egress to the writer on TCP 8182. Run the lab on that runner using the actual Neptune DNS hostname for both TLS and SigV4.
- AWS credentials for the runner from the standard AWS credential chain. Grant the required data actions on the exact Terraform output `data_access_arn` after the cluster exists. The infrastructure module creates no IAM roles or policies. [Neptune authentication](https://docs.aws.amazon.com/neptune/latest/userguide/iam-auth.html) · [Neptune VPC networking](https://docs.aws.amazon.com/neptune/latest/userguide/security-vpc.html)

Check the signed-in AWS identity and the selected engine and instance class before planning. The default Neptune engine `1.5.0.1` supports Gremlin 3.8.0–3.8.1 and openCypher `Neptune-9.0.20190305-1.1`. [AWS engine release notes](https://docs.aws.amazon.com/neptune/latest/userguide/engine-releases-1.5.0.1.html)

```sh
aws sts get-caller-identity
aws neptune describe-orderable-db-instance-options \
  --region us-east-1 --engine neptune \
  --engine-version 1.5.0.1 --db-instance-class db.t4g.medium \
  --query 'OrderableDBInstanceOptions[].{EngineVersion:EngineVersion,Class:DBInstanceClass,AZs:AvailabilityZones[].Name}'
```

## Plan and run

From `infra/terraform`, create a local `terraform.tfvars` with real IDs and a unique cluster name. The examples are placeholders.

```hcl
enabled                    = true
name                       = "parity-phase2-20261229"
expected_account_id        = "123456789012"
region                     = "us-east-1"
vpc_id                     = "vpc-00000000000000000"
subnet_ids                 = ["subnet-00000000000000000", "subnet-00000000000000001"]
allowed_security_group_ids = ["sg-00000000000000000"]
```

```sh
terraform init
terraform validate
terraform plan -out=../../var/phase2-neptune.tfplan
terraform show ../../var/phase2-neptune.tfplan
```

Apply the reviewed plan after confirming the account, resources, and cost. Keep Terraform state and the saved plan in a private location.

```sh
terraform apply ../../var/phase2-neptune.tfplan
terraform output -raw endpoint
terraform output -raw cluster_resource_id
terraform output -raw data_access_arn
```

Seeding reads and writes synthetic data in a fresh, empty graph. Scope these example actions to the new cluster. The parity report needs only `GetEngineStatus` and `ReadDataViaQuery`, which can be granted through a separate role. Replace the example `Resource` with the exact `data_access_arn` output. [Neptune data-access actions](https://docs.aws.amazon.com/neptune/latest/userguide/iam-dp-actions.html)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "neptune-db:GetEngineStatus",
        "neptune-db:ReadDataViaQuery",
        "neptune-db:WriteDataViaQuery"
      ],
      "Resource": "arn:aws:neptune-db:us-east-1:123456789012:cluster-EXAMPLE/*"
    }
  ]
}
```

Use the writer endpoint and port for the [Phase 2 parity checks](../../docs/results.md#phase-2-plan).

## Teardown

After capturing the results, review and run `terraform destroy` in this directory with the same account, region, variables, and state. The disposable cluster keeps one day of automated backups while it runs. AWS removes its automated backups on cluster deletion, and Terraform skips the final snapshot. Use `terraform state list` and the Neptune console or CLI to verify the writer and cluster are gone. Existing subnets and runner security groups are data sources. [AWS Neptune cluster deletion](https://docs.aws.amazon.com/neptune/latest/apiref/API_DeleteDBCluster.html)
