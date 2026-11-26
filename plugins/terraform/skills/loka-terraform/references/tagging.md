# Tagging

Scope: the Loka baseline tags, AWS MAP tagging, partner attribution, and the limits of `default_tags`. Not here: `providers.tf` itself (see `project-layout.md`).

## Baseline

Apply tags once at the provider so every resource inherits them, rather than tagging resource by resource.

```hcl
provider "aws" {
  region = var.aws_region

  default_tags {
    tags = merge(
      {
        Project     = var.project_name
        Environment = var.environment
        ManagedBy   = "terraform"
      },
      var.additional_tags,
    )
  }
}
```

```hcl
variable "additional_tags" {
  description = "Extra tags merged into provider default_tags. Use for program tags such as map-migrated."
  type        = map(string)
  default     = {}
}
```

Program tags then come from the per-environment tfvars, so they can differ by account without touching code:

```hcl
# config/prod/us-east-1.tfvars
aws_region  = "us-east-1"
environment = "prod"

additional_tags = {
  "map-migrated" = "mig12345"
}
```

All tags actually applied are readable on any resource via the computed `tags_all` attribute.

## AWS MAP

If the engagement is an AWS Migration Acceleration Program (MAP) project, migrated resources must carry the `map-migrated` tag or the migration credits do not register.

**Key: `map-migrated`.** AWS is emphatic that it is case-sensitive and must be used exactly — no spaces, no case changes.

**Value: a workload prefix followed by the MPE ID** (Migration Project Execution ID), which the AWS account team provides. It is *not* simply `mig` plus any number:

| Workload | Short MPE ID | Long MPE ID |
|---|---|---|
| Services on the MAP included-services list | `mig12345` | `migABCDE12345` |
| SAP | `sap12345` | `sapABCDE12345` |
| Oracle | `oracle12345` | `oracleABCDE12345` |

Prefixes (`mig`, `sap`, `oracle`) are lowercase; long MPE IDs are uppercase alphanumeric.

Which resources need it is defined by AWS's included-services list, which changes — link [the current PDF](https://s3-us-west-2.amazonaws.com/map-2.0-customer-documentation/included-services/MAP_Included_Services_List.pdf) rather than enumerating services here.

`map-migrated` is automatically activated as a cost allocation tag and does not count against the cost-allocation tag quota.

Guard the format so a typo does not silently cost the client their credits:

```hcl
variable "additional_tags" {
  description = "Extra tags merged into provider default_tags. Use for program tags such as map-migrated."
  type        = map(string)
  default     = {}

  validation {
    condition = !contains(keys(var.additional_tags), "map-migrated") || can(
      regex("^(mig|sap|oracle)[A-Z0-9]{5,10}$", var.additional_tags["map-migrated"])
    )
    error_message = "map-migrated must be a mig/sap/oracle prefix plus the MPE ID, e.g. mig12345 or migABCDE12345."
  }
}
```

Ask for the MPE ID during scaffolding. Do not invent one, and do not apply the tag without one — a wrong value is worse than an absent tag because it looks correct.

## Partner attribution

There is a documented partner tag, but it is narrower than it first appears and **usually does not apply to a consulting engagement.**

The AWS Partner Revenue Measurement (PRM) program uses:

- **Key: `aws-apn-id`** (lowercase)
- **Value: `pc:<AWS Marketplace product code>`**, e.g. `pc:5ugbbrmu7ud3u5hsipfzug61p`

The value is a Marketplace product code, so PRM tagging has a hard prerequisite: **a product listing on AWS Marketplace.** It is intended to measure production workloads influenced by a partner's own product, and only one `aws-apn-id` tag is allowed per resource.

**For a partner-led professional-services engagement with no Marketplace product, there is no publicly documented attribution tag.** If the project is partner-led and MAP is out of scope, confirm the correct mechanism with the AWS account team or Loka's Partner Manager before adding anything. Do not invent a key, and do not apply `aws-apn-id` without a real product code — a fabricated tag key produces no attribution and quietly pollutes cost reporting.

## What default_tags misses

`default_tags` covers every AWS provider resource that supports `tags`, with real exceptions worth knowing before assuming coverage is complete.

- **`aws_autoscaling_group` is not covered.** Default tags are not applied to it at all.
- **ASG tags do not reach the instances the ASG launches** unless `propagate_at_launch = true`. Terraform never sees those instances, so nothing else will fix this for you.
- **Do not set the same tag key in both `default_tags` and a resource's own `tags`.** Terraform raises a conflict. Pick one place per key.
- **Do not mix `aws_ec2_tag`-style individual tag resources with parent-resource tags** on the same resource — they fight and produce a perpetual diff. The same applies to managing one ASG's tags with both `aws_autoscaling_group.tag` and `aws_autoscaling_group_tag`.
- **Cost allocation tags must be activated in Billing** before they appear in cost reports. Tagging alone does nothing for reporting; `map-migrated` is the exception that activates itself.

ASG escape hatch — read the provider's default tags and propagate them explicitly:

```hcl
data "aws_default_tags" "current" {}

resource "aws_autoscaling_group" "this" {
  # ...
  dynamic "tag" {
    for_each = data.aws_default_tags.current.tags
    content {
      key                 = tag.key
      value               = tag.value
      propagate_at_launch = true
    }
  }
}
```
