# Org bootstrap: management, security, automation

One-time setup for a brand-new org. High blast radius — confirm inputs with the user before generating (see `SKILL.md` Step 1), and never run `apply` without explicit confirmation of the target account and environment.

## Operations accounts: pick the org shape that matches actual need

Two valid shapes, depending on scale:

- **Single management account** — owns the OU tree, Account Factory, the CI/CD entrypoint (OIDC provider + hub role, or the CodeConnections/CodeBuild setup), and the shared state bucket, all in one account. Simpler, fewer accounts to pay for and monitor. Fine for a small-to-medium org.
- **Three operations accounts** (management / security / automation) — splits delegated-admin security tooling (Config aggregator, GuardDuty, Security Hub) into its own **security** account, and the CI/CD hub (state bucket, pipeline, cross-account entrypoint role) into its own **automation** account, keeping **management** to just the OU tree and Account Factory. Worth the extra account count once the org is large enough that "who can touch the CI/CD pipeline" and "who can touch security tooling" need to be different blast radii from "who can create new AWS accounts."

Ask the user which shape fits before generating — don't default to three accounts if a single management account covers what they actually need. Everything below refers to "the management account" for whichever setup was chosen; if using the three-account shape, substitute "automation" wherever CI/CD hosting is discussed.

## OU tree (`modules/organizational-units`)

Builds up to a 3-level OU tree from a flat map, so the whole org structure is one input, not a sequence of manual console clicks:

```hcl
module "layered_ous" {
  source      = "../../../modules/organizational-units"
  ou_structure = {
    Workloads            = { parent = "Root" }
    "Workloads/Dev"        = { parent = "Workloads" }
    "Workloads/Stage"      = { parent = "Workloads" }
    "Workloads/Production" = { parent = "Workloads" }
  }
}
```

Splitting `Workloads` into per-tier OUs (`Dev`/`Stage`/`Production`) up front makes it trivial to apply different SCPs (e.g. block destructive actions in `Production`) per tier later — set this up during bootstrap even if no SCPs exist yet. This is optional scaffolding, not a hard requirement: a single flat `Workloads` OU (or even targeting the org root directly) is a valid simpler choice when there's no near-term need for tier-scoped SCPs — ask the user which they want rather than defaulting to the 3-level split.

## Account Factory (`modules/account-factory`)

Thin wrapper over AWS Control Tower's Service Catalog Account Factory:

```hcl
module "accounts" {
  source   = "../../../modules/account-factory"
  for_each = var.accounts
  account_name             = each.value.account_name
  account_email            = each.value.account_email
  sso_user_email           = each.value.sso_user_email
  organizational_unit_name = each.value.organizational_unit_name
}
```

**This `for_each` over an `accounts` map, defined in the management account's `infra/terragrunt.hcl` inputs, is literally how new AWS accounts get created.** Onboarding a new workload account (`new-account-scaffold.md`) starts by adding one entry here and applying management's infra — everything else follows once the account exists.

## Hub-and-spoke cross-account execution role

Never let CI (or a shared automation identity) touch every account with one single set of credentials — always have a **hub role** (in management/automation, assumed by CI) chain-assume into a **per-account execution role**, so each account's own execution role is what actually applies changes and could in principle carry a different policy per account. Two ways to get the per-account role into place:

**Option A — per-account Terraform module (simpler, static account count).** Every account (including management/automation itself) instantiates an execution-role module:

```hcl
module "terragrunt_execution_role" {
  source            = "../../../modules/terragrunt-execution-role"
  trusted_role_arns = [module.cross_account_role.iam_role_arn, var.sso_admin_role_arn]
}
```

One IAM role per account (e.g. `TerragruntExecutionRole`) whose trust policy names the given ARNs as principals, with an admin-scoped policy attached by default. The hub role itself (`AutomationCrossAccountRole` or equivalent) should have a trust condition scoped to the org (`aws:PrincipalOrgID`), not a wildcard. Downside: a brand-new account onboarded later needs its own apply of this module before CI can reach it — there's no automatic propagation.

**Option B — CloudFormation StackSet from the management account (self-extends to new accounts).** A service-managed StackSet, targeting the workloads OU(s), auto-deploys the execution role to every account in that OU — including ones Account Factory provisions after the StackSet already exists (`auto_deployment { enabled = true }`). This is the pattern documented in full, with the actual CFN template shape, in `cicd-github-actions.md` — prefer it once the org expects to add accounts routinely, since it removes "apply the execution-role module" as a manual onboarding step.

Either way, the generated `generate "provider"` block for CI runs (and for local admin use) should perform the **second** assume-role hop into each account's own execution role — driven by the optional `assume_role_name` field on `account.hcl` described in `architecture.md`:

```hcl
provider "aws" {
  region = local.aws_region
  assume_role {
    role_arn = "arn:aws:iam::${local.account_id}:role/${local.assume_role_name}"
  }
}
```

## Central CIDR registry

See `vpc-cidr-registry.md` — register the CIDR block for each operations account (management, security, automation each need one) at bootstrap time, same as for workload accounts later.

## Local pre-commit hooks

Repo-wide, generated once at bootstrap (not per-account): `.pre-commit-config.yaml`, `trivy.yaml`, and `.trivyignore.yaml` mirroring the CI fmt+trivy checks — see `quality-gates.md`. Pin the same Terraform/Terragrunt versions here as the CI workflow (`cicd-github-actions.md` or `cicd-gitlab-codebuild.md`) and whatever Step 0's release check turned up, so local `fmt` runs can't silently disagree with CI.
