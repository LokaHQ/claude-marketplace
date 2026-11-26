# Multi-account layout

Scope: running the standard layout across separate AWS accounts per environment. Not here: creating the deploy roles (see `aws-oidc-bootstrap.md`), backend arguments (see `state-backend.md`).

Most Loka engagements are multi-account — at minimum a dev account and a prod account, often inside an organization with a shared-services or management account.

## The layout already handles it

The standard layout needs **no structural change** to go multi-account. The account boundary is expressed by *which role the job assumes*, not by anything in the Terraform configuration:

```
plan-dev-us-east-1   → assumes DEV_TERRAFORM_ROLE   → arn:aws:iam::<dev-account>:role/...
plan-prod-us-east-1  → assumes PROD_TERRAFORM_ROLE  → arn:aws:iam::<prod-account>:role/...
```

One root module, one set of `config/<env>/<region>.{hcl,tfvars}` pairs, a role per account. Do not create per-account directories, per-account root modules, or Terraform workspaces to express the account split — the config files and the assumed role already do it, and duplicating the root module is how environments drift apart.

What does change per account:

- the deploy role ARN (workflow `env`)
- the state bucket name in `config/<env>/<region>.hcl`
- account-specific values in `config/<env>/<region>.tfvars`

## Where state lives

**Default: one state bucket per account**, same name pattern in each, living in the account whose infrastructure it describes.

AWS Prescriptive Guidance is direct about this: *"Use distinct Terraform backends for each application environment. Separate backends isolate state between development, test, and production."* It also recommends locking production state down to read-only for most users.

| | Per-account bucket (recommended) | Centralized bucket in a shared account |
|---|---|---|
| Blast radius | A compromised dev role cannot reach prod state at all | One bucket policy mistake away from cross-environment access |
| IAM | Simplest — the role needs S3 permissions only in its own account | Cross-account bucket policy plus KMS key policy |
| Audit | CloudTrail per account | Single view of all state mutations |
| Offboarding | State dies with the account | State survives the account |
| Bootstrap | One bucket per account | One bucket, N roles |

Choose the centralized bucket when the client already mandates a shared-services or log-archive account. Otherwise per-account wins on isolation and on how little IAM it needs.

### Cross-account state, if you must

`use_lockfile` works fine across accounts — the lock is an ordinary conditional `PutObject`. Two things are needed.

The backend can assume a role in the state account:

```hcl
terraform {
  backend "s3" {
    bucket = "shared-terraform-state"
    key    = "prod/us-east-1/terraform.tfstate"
    region = "us-east-1"
    assume_role = {
      role_arn = "arn:aws:iam::<state-account-id>:role/TerraformStateAccess"
    }
  }
}
```

Note the `=` object syntax on `assume_role`. This form is documented inside a `backend "s3"` block; if it does not take inside a `-backend-config` partial-config file, fall back to giving the workload role direct bucket access via the bucket policy below.

And the bucket policy in the state account must grant each workload role — including `s3:DeleteObject` on the lock object, or unlocking fails:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "CrossAccountStateAccess",
      "Effect": "Allow",
      "Principal": {
        "AWS": [
          "arn:aws:iam::<dev-account-id>:role/<project>-terraform-dev",
          "arn:aws:iam::<prod-account-id>:role/<project>-terraform-prod"
        ]
      },
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::<project>-terraform-state/*"
    },
    {
      "Sid": "CrossAccountStateList",
      "Effect": "Allow",
      "Principal": {
        "AWS": ["arn:aws:iam::<dev-account-id>:role/<project>-terraform-dev"]
      },
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::<project>-terraform-state"
    }
  ]
}
```

Keep S3 Object Ownership at **BucketOwnerEnforced** so objects written cross-account are owned by the bucket account. With SSE-KMS, the key policy must grant the remote roles too.

## One apply touching two accounts

Sometimes unavoidable — a cross-account VPC peering pair, a DNS record in a shared account. Use a provider alias:

```hcl
# providers.tf
provider "aws" {
  region = var.aws_region
}

provider "aws" {
  alias  = "shared"
  region = var.aws_region

  assume_role {
    role_arn = var.shared_services_role_arn
  }
}
```

```hcl
# main.tf
resource "aws_route53_record" "app" {
  provider = aws.shared
  # ...
}

module "app" {
  source = "./modules/app_service"
  providers = {
    aws        = aws
    aws.shared = aws.shared
  }
}
```

The child module **must** declare the alias it expects or `terraform validate` fails:

```hcl
# modules/app_service/versions.tf
terraform {
  required_version = "~> 1.15.0"

  required_providers {
    aws = {
      source                = "hashicorp/aws"
      version               = "6.59.0"
      configuration_aliases = [aws.shared]
    }
  }
}
```

**Do this sparingly.** A multi-account apply means one state file, one lock, and one blast radius spanning two accounts. Prefer separate root modules that hand values over through `terraform_remote_state` or SSM parameters, unless the resources are genuinely atomic.

`assume_role` on the *provider* is only needed when the credentials the pipeline holds are not already in the target account. With a role per environment, they are — so omit it in the normal case.

## Scaffolding questions

Ask before generating anything:

- How many accounts, and which environments map to which?
- Account IDs for each.
- Is there an existing organization, landing zone, or shared-services account?
- Does an OIDC provider already exist in each account? (It is a singleton — see `aws-oidc-bootstrap.md`.)
- State: per-account buckets, or a mandated central one?
