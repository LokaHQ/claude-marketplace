# Onboarding a new workload account

The common, repeatable job. **First question, always: which environment tier — `dev`, `stage`, or `production`?** Ask it explicitly; never infer it from an account or customer name. Everything below is keyed by that answer.

## Directory layout

```text
accounts/workloads/<workload-type>/<tier>/
├── account.hcl
└── infra/
    └── terragrunt.hcl
```

**Workload type first, tier second** (e.g. `accounts/workloads/platform/prod/`, not `accounts/workloads/prod/platform/`) — this groups an account's dev/stage/production instances together and matches how CI names units (`<workload-type>-<tier>`, e.g. `platform-stg`). Tier directories can use the full word (`dev`/`stage`/`production`) or the short form (`dev`/`stg`/`prod`) — pick one and use it consistently across directory names, `account.hcl`'s `environment` field, and CI unit names; don't mix them within one repo.

## Steps

1. **Provision the AWS account.** Add an entry to the management account's `accounts` map (`account_name`, `account_email`, `sso_user_email`, `organizational_unit_name`) and apply management's infra. See `org-bootstrap.md`. Wait for the account to exist before continuing. If the execution role is StackSet-propagated (`org-bootstrap.md` Option B), it's already present in the new account once it lands in the target OU — no separate apply needed for that role specifically.

2. **Create `account.hcl`** at `accounts/workloads/<workload-type>/<tier>/account.hcl`:
   ```hcl
   locals {
     aws_account_id   = "<new account id>"
     environment      = "<workload-type>-<tier>"   # e.g. "platform-stg" — doubles as the CI unit name
     aws_region       = "<region>"
     alias            = "<alias>"
     assume_role_name = "<execution-role-name>"    # matches whatever org-bootstrap.md set up
   }
   ```

3. **Create `infra/terragrunt.hcl`**:
   ```hcl
   include "root" {
     path   = find_in_parent_folders("root.hcl")
     expose = true
   }

   terraform {
     source = "${get_path_to_repo_root()}//templates/workloads/<workload-type>"
   }

   inputs = {
     vpc_cidr = "<assigned CIDR — see vpc-cidr-registry.md>"
     # tier-appropriate sizing/redundancy/retention values go here directly — see step 5.
   }
   ```
   Only add a separate `include "env"` block pointing at a shared `env/<tier>/<workload-type>/terragrunt.hcl` file if `architecture.md`'s threshold for that indirection is actually met (3+ accounts of this workload type already sharing identical tier defaults) — don't add it by default.

4. **Minimal starting Terraform module: VPC + subnets only, via a reusable `modules/vpc`.** Don't hand-write VPC/subnet/route-table/NAT resources inline in `templates/workloads/<workload-type>/main.tf` — extract that into a `modules/vpc` module (create it once, the first time any workload type needs a VPC; reuse it for every workload type after that), and have the template call it:

   ```hcl
   module "vpc" {
     source = "../../../modules/vpc"

     name = "<org>-vpc-${var.environment}"
     cidr = var.vpc_cidr

     azs             = var.azs
     private_subnets = var.private_subnet_cidr
     public_subnets  = var.public_subnet_cidr

     enable_nat_gateway = true
     single_nat_gateway = var.single_nat_gateway
   }
   ```

   `modules/vpc` itself is a thin wrapper around the `terraform-aws-modules/vpc/aws` registry module (pin a real, current version — check the registry, don't assume any version quoted in old material is still current) rather than hand-rolled `aws_vpc`/`aws_subnet`/`aws_route_table`/`aws_nat_gateway` resources. `azs` and the per-tier subnet CIDR lists are supplied explicitly from each account's `infra/terragrunt.hcl` inputs — not derived at apply time via `data "aws_availability_zones"` inside the module.

   If the org uses the per-account-module approach for execution roles (`org-bootstrap.md` Option A) rather than a StackSet, also include `module "terragrunt_execution_role"` in the workload template so CI can reach the account at all.

   Do **not** default in MWAA, OpenSearch, EKS, Aurora, ElastiCache, Cognito, Transfer/SFTP, Client VPN, a CloudFront/S3 frontend, or Route53 cross-account delegation — those are real, useful modules, but they're additions the user asks for explicitly, not part of the initial scaffold. If a workload type's `templates/` module already exists and includes more than VPC + subnets, that's fine for accounts of that same type — the "minimal by default" rule applies to what this skill generates when scaffolding a *new* workload type, not to modules the user already built out. Likewise, if the target repo already has an equivalent networking module under a different name, reuse it — don't create a second one.

5. **Optional-modules catalog** (add only when asked):
   - Compute: EKS, MWAA (Airflow).
   - Data: Aurora, OpenSearch, ElastiCache.
   - Networking/access: Client VPN, Transfer Family (SFTP), Route53 cross-account delegation.
   - Edge/identity: CloudFront + S3 frontend, Cognito, WAF.

6. **Register the CIDR.** Add the account's block to the central registry (`vpc-cidr-registry.md`) with `status: active`, choosing one that doesn't collide with any account in any tier.

7. **Wire CI for the new unit.** Add the new `<workload-type>-<tier>` unit to the CI config: a matrix entry (GitHub Actions plan) or `--queue-include-dir` scope (GitLab/CodeBuild), a GitHub Environment if using GitHub Actions apply gating, and its position in the apply ordering (e.g. dev before stage before production) — see `cicd-github-actions.md` / `cicd-gitlab-codebuild.md`.

## After scaffolding

Once the account and its minimal infra exist, day-to-day `terragrunt plan`/`apply`/`fmt`/`validate` on it is `loka-terraform`'s job, not this skill's — hand off there for ongoing operation.
