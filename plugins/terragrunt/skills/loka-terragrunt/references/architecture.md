# Architecture: root.hcl, account.hcl, and cross-account role assumption

## `root.hcl` — shared plumbing, included by every account

One `root.hcl` at the repo root. Every account's `infra/terragrunt.hcl` does:

```hcl
include "root" {
  path   = find_in_parent_folders("root.hcl")
  expose = true
}
```

`root.hcl` itself:

- **Account discovery**: `local.account_vars = read_terragrunt_config(find_in_parent_folders("account.hcl"))`. Terragrunt walks up from whichever `infra/terragrunt.hcl` invoked it until it finds an `account.hcl` — this is why every account's `infra/` directory sits directly under a folder that owns its own `account.hcl`.
- **Cross-account role assumption, driven by an optional `account.hcl` field**: if the account sets `assume_role_name`, compute the role ARN and thread it into both the generated provider block and the remote-state backend:

  ```hcl
  locals {
    assume_role_name = try(local.account_vars.locals.assume_role_name, null)
    assume_role_arn  = local.assume_role_name != null ? "arn:aws:iam::${local.account_id}:role/${local.assume_role_name}" : null

    # Building the assume_role block as a string, not a native `dynamic` block, because the
    # Terragrunt HCL parser rejects a heredoc used inside a ternary expression.
    assume_role_block = local.assume_role_arn == null ? "" : join("\n", [
      "",
      "  assume_role {",
      "    role_arn     = \"${local.assume_role_arn}\"",
      "    session_name = \"terragrunt-${local.environment}\"",
      "  }",
    ])
  }
  ```

  Management typically **omits** `assume_role_name` (CI/local credentials already are the management-account identity); every workload account sets it to the name of its execution role (e.g. `phin-terragrunt-execution` in the source pattern — name it per org). See `org-bootstrap.md` for how that role gets into each account in the first place, and `cicd-github-actions.md`/`cicd-gitlab-codebuild.md` for how CI's own entrypoint role differs from this per-account execution role.

- **Provider generation** (`generate "provider"`): writes `provider.tf` with

  ```hcl
  provider "aws" {
    region              = "${local.aws_region}"
    allowed_account_ids = ["${local.account_id}"]
  ${local.assume_role_block}
  }
  ```

  The `allowed_account_ids` guard is not decorative — it's the safety rail that stops a misconfigured `include` or a copy-pasted `terragrunt.hcl` from silently applying to the wrong AWS account. Never generate a provider block without it.

- **Terraform version pinning** (`generate "terraform"`): writes `terraform.tf` pinning `required_version`.
- **Remote state** (`remote_state`, backend `s3`):
  - One shared state bucket, living in the management (or automation) account.
  - `key = "${path_relative_to_include()}/terraform.tfstate"` — the state key is derived from the child's path relative to the include, so every account/module gets its own state path automatically with no manual bucket-key bookkeeping.
  - `use_lockfile = true` — native S3 locking. Do not use a DynamoDB lock table; it's legacy for this pattern.
  - When `assume_role_name` is set, the backend needs the **same** role, so state reads/writes use the same cross-account identity the bucket policy actually grants access to:
    ```hcl
    remote_state {
      backend = "s3"
      config = merge(
        {
          bucket = "<org>-tfstate-<management-account-id>"
          key    = "${path_relative_to_include()}/terraform.tfstate"
          region = "<region where the state bucket lives>" # not the workload account's own region
          use_lockfile          = true
          disable_bucket_update = true
          encrypt               = true
        },
        local.assume_role_arn != null ? {
          assume_role = { role_arn = local.assume_role_arn, session_name = "terragrunt-${local.environment}" }
        } : {},
      )
      generate = { path = "backend.tf", if_exists = "overwrite_terragrunt" }
    }
    ```
    **Terraform 1.10+'s S3 backend takes a nested `assume_role = { role_arn = ... }` block, not a top-level `role_arn` argument** — using the old top-level form silently doesn't assume anything on newer Terraform. Check Step 0's version lookup before assuming which form applies.
- **Org-wide constants as locals**: the security/automation/management account IDs, org ID, and any shared SSO/SAML ARNs are hardcoded as `locals` in `root.hcl` so any child config can reference `include.root.locals.<name>` without a circular `dependency` chain back to the management account's own state.
- **Global inputs**: `inputs = merge(local.account_vars.locals, { assume_role_arn = local.assume_role_arn })` — every field from the account's own `account.hcl` is auto-injected as a Terraform input in every child module, plus the already-formatted role ARN for any resource that itself needs to reference it (e.g. a bucket policy granting that role access).

## `account.hcl` — one per AWS account, deliberately thin

Four required fields, one optional:

```hcl
locals {
  aws_account_id = "<account id>"
  environment    = "<workload>-<tier>" # e.g. "hpc-dev", "platform-stg", "platform-prod"; just "management" for the management account
  aws_region     = "<region>"
  alias          = "<provider alias>"

  # Omit entirely for the management account (uses local/CI credentials directly).
  # Set for every workload account so root.hcl's assume_role_block picks it up.
  assume_role_name = "<execution-role-name>"
}
```

`environment` doubles as the CI "unit" identifier (see `cicd-github-actions.md`) — composing it as `<workload>-<tier>` rather than a bare tier keeps every account's environment name unique across the whole org, not just within one workload type.

Keep `account.hcl` to these fields. Anything account-specific beyond identity/role (sizing, feature flags, CIDR) belongs in the account's own `infra/terragrunt.hcl` `inputs`.

## Directory shape

```text
root.hcl
accounts/
  management/<setup-name>/{account.hcl, infra/terragrunt.hcl}   # e.g. management/github-oidc
  workloads/
    <workload-type>/
      dev/{account.hcl, infra/terragrunt.hcl}
      stg/{account.hcl, infra/terragrunt.hcl}
      prod/{account.hcl, infra/terragrunt.hcl}
templates/
  management/<setup-name>/   # Terraform root module(s) for management-account setup (OIDC, StackSets, ...)
  workloads/<workload-type>/ # Terraform root module for that workload type, shared by its dev/stg/prod instances
modules/
  account-factory/ organizational-units/ vpc/ ...  # reusable building blocks
```

**Workload type is the top-level key, tier (`dev`/`stg`/`prod`) sits under it** — not the other way around. This groups an account's dev/stage/production instances next to each other (useful when comparing sizing across tiers, and it matches how CI names units: `<workload-type>-<tier>`). Each account's `infra/terragrunt.hcl` sets `terraform { source = "${get_path_to_repo_root()}//templates/workloads/<workload-type>" }` — the actual reusable Terraform lives under `templates/`, shared across all tiers of that workload type; `accounts/` holds only the thin per-account wiring (`account.hcl` + `infra/terragrunt.hcl`), never a copy of the module code itself.

**`modules/` holds reusable Terraform modules referenced from `templates/`**, not resources duplicated inline — a `templates/workloads/<workload-type>/main.tf` references a module via a relative `source = "../../../modules/<name>"`. A new workload type should reuse an existing module (starting with `modules/vpc` for networking — see `new-account-scaffold.md`) rather than re-implementing equivalent resources by hand; only add a new `modules/<name>` when no existing module already covers that concern.

## Tier-specific defaults: keep them inline unless duplication actually hurts

A separate `env/<tier>/<workload-type>/terragrunt.hcl` include layer (populated with per-tier sizing/redundancy/retention defaults, included between `root.hcl` and the account-level `terragrunt.hcl`) is a reasonable pattern **once an org has enough accounts per tier that repeating the same `inputs` block in each one becomes real duplication**. It is not required by default — a production Loka repo running exactly this multi-account pattern skips it entirely and just sets tier-appropriate values directly in each account's own `infra/terragrunt.hcl` `inputs`, which is simpler to read for a small number of accounts per tier. Default to inline `inputs`; only introduce a shared `env/` include when you're actually looking at 3+ accounts of the same workload type in the same tier with identical defaults, and say so explicitly to the user before adding the extra indirection.
