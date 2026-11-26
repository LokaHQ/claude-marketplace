---
name: loka-terraform
description: "Author, scaffold, and safely operate Loka's AWS Terraform, Terragrunt, and OpenTofu projects. Use when scaffolding a new Terraform repo from the Loka standard layout (S3 backend with native state locking, config/<env>/<region> files, GitHub Actions CI, tflint/trivy/terraform-docs), writing or reviewing reusable modules and their variable/output contracts, pinning provider and external module versions, setting up multi-account layouts, OIDC deploy roles, or MAP and partner tagging, and whenever running terragrunt or terraform init/validate/fmt/plan/apply/destroy, saving or reviewing plan output, or diagnosing and force-unlocking a stuck state lock."
metadata:
  version: "1.0.0"
allowed-tools: Read, Grep, Glob, Bash, Edit, Write, AskUserQuestion
---

# Terraform & Terragrunt — Loka edition

## Overview

Three jobs:

- **Operate** an existing project — plan, validate, apply, unstick a state lock. The highest-risk work, and the most common.
- **Scaffold** a new project from the Loka standard layout.
- **Author a module** — create or change a reusable module and its interface.

Scope is **AWS**: S3 remote state, the `hashicorp/aws` provider, GitHub Actions CI by default.

The Loka standard layout is **plain Terraform** — a single root module with `config/<env>/<region>.hcl` and `.tfvars` pairs, no `terragrunt.hcl`. Terragrunt projects are typically client-owned and inherited: this skill operates them safely but does not scaffold them. OpenTofu is supported throughout and noted where its behaviour differs.

Source of truth for the layout is `references/project-layout.md`. For resource-level API questions, read the AWS provider docs — do not answer from memory.

**When NOT to use this skill:** basic HCL syntax questions, provider API reference lookups, AWS CDK work (use `loka-aws-cdk-ts`), CloudFormation or Pulumi, and cloud questions unrelated to infrastructure as code.

## Critical warnings

- Never run `apply` or `destroy` unless the user asked for that action in that environment. [→](references/terraform-safety.md#mutating-commands)
- Never pipe a plan through `head`, `tail`, or `less` — SIGPIPE kills the process and orphans the state lock, blocking the whole team. [→](references/terraform-safety.md#why-never-pipe-through-headtail)
- Never force-unlock without showing the user the `Lock Info` block and getting explicit confirmation, and never invent a lock ID. [→](references/terraform-safety.md#force-unlocking-a-stale-lock)
- Formatting checks are read-only by default: `terraform fmt -check -diff -recursive`. Only write when the user asked you to fix formatting. [→](references/terraform-safety.md#formatting-check-before-write)
- Plan output and binary plan files contain secrets in cleartext — unique temp path, tell the user the path, remove it when the task ends. [→](references/terraform-safety.md#plan-artifacts-are-sensitive)
- For an authorized apply, apply the plan file you showed the user, not a freshly recalculated one. [→](references/terraform-safety.md#reproducible-plan-to-apply)
- External module sources must be pinned to a registry version, tag, or full commit SHA — never a moving branch. [→](references/module-authoring.md#pinning-external-modules)
- `dynamodb_table` in backend config is legacy; use native S3 locking (`use_lockfile = true`). [→](references/state-backend.md#state-locking)

## Choose the job

| The user says | Go to | Load |
|---|---|---|
| "run plan", "validate this", "the state is locked", "apply to staging" | Operate an existing project | `terraform-safety.md` |
| "set up Terraform for this client", "add a prod environment" | Scaffold a new project | `project-layout.md`, `state-backend.md` |
| "make this reusable", "review this module's variables" | Create or change a reusable module | `module-authoring.md` |

## Operate an existing project

### Terragrunt projects

In order; each step must succeed before the next.

1. `terragrunt init` — required after adding modules or providers
2. `terragrunt hcl fmt` — format HCL files
3. `terragrunt run --all -- fmt` — format `.tf` files across all units
4. `terragrunt validate`
5. Plan, saving output to a unique temp file:
   ```bash
   plan_txt="$(mktemp "${TMPDIR:-/tmp}/tfplan.XXXXXXXX")"
   terragrunt plan -no-color 2>&1 | tee "$plan_txt"
   ```
   Tell the user the path. Remove it when the task ends. Never use a fixed path like `/tmp/plan-output.txt` — concurrent runs overwrite each other and the file outlives the task with secrets in it.

### Terraform projects (no Terragrunt)

1. `terraform init`
2. `terraform fmt -check -diff -recursive` — read-only; use `terraform fmt -recursive` only to fix
3. `terraform validate`
4. Plan as above, with `terraform plan`

`-no-color` is a single dash. Always save plan output to a file rather than truncating it.

### Plan → apply

A plain `apply` recalculates the plan, so what the user approved is not necessarily what runs. For an authorized apply:

```bash
terraform plan -var-file=config/<env>/<region>.tfvars -out=tfplan.binary
terraform show -no-color tfplan.binary     # what the user reviews
terraform apply tfplan.binary              # no -var, no -var-file, no -auto-approve
```

The plan file already records the variables. Passing them again is ignored with a warning on Terraform 1.11+, and `-auto-approve` is a no-op once a plan file is given.

Delete `tfplan.binary` once applied or abandoned, and keep plan files out of git — they hold secrets in cleartext and are only valid against the state that produced them.

### OpenTofu

Terragrunt locates the binary through `TG_TF_PATH=$(which tofu)`. Check the project's version manager (`.mise.toml`, `.tool-versions`) if the path is not obvious. [→](references/terraform-safety.md#opentofu-projects)

### Stuck state locks

Check the lock, read the `Lock Info` from the failed command, show it to the user, confirm, then force-unlock. Full procedure: [→](references/terraform-safety.md#state-lock-management)

## Scaffold a new project

**Step 0 — ask first.** Do not invent any of these: environments and regions; AWS account IDs per environment; state bucket naming; whether an OIDC deploy role already exists; whether this is a MAP engagement and if so the MPE ID; any partner tagging requirement.

1. Load [`references/project-layout.md`](references/project-layout.md) and [`references/state-backend.md`](references/state-backend.md) before generating anything.
2. Generate every file in the layout: `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`, `providers.tf`, `backend.tf`, `.tflint.hcl`, `trivy.yaml`, `.terraform-docs.yml`, `.terraform.lock.hcl`, `modules/README.md`, the `config/` skeleton, and `.github/` (workflow, composite action, dependabot).
3. Use Terraform `~> 1.15.0` and pin the AWS provider to an **exact** version (`6.59.0`), not a range.
4. Backend config uses `use_lockfile = true`. Never scaffold `dynamodb_table`.
5. Adapt the `plan-*`/`apply-*` jobs to the environments and regions given in step 0. Every apply job keeps its `environment:` block — that approval gate is what makes the pipeline safe. [→](references/ci-github-actions.md#plan-artifact-handling)
6. Decide per resource group whether a module is warranted, then follow the module workflow below.
7. Validation gate — all must pass: `terraform fmt -check -diff -recursive`, `terraform init -backend=false`, `terraform validate`, `tflint --init && tflint --recursive`, `trivy config .`, `terraform-docs .`.

### Optional add-ons

Apply on request; none are part of the default scaffold.

| Add-on | When | Reference |
|---|---|---|
| Multi-account | Separate AWS accounts per environment — most Loka projects | [`multi-account.md`](references/multi-account.md) |
| OIDC deploy role | No role exists yet; the pipeline cannot run without one | [`aws-oidc-bootstrap.md`](references/aws-oidc-bootstrap.md) |
| MAP / partner tagging | MAP engagement, or partner attribution is required | [`tagging.md`](references/tagging.md) |
| Non-GitHub CI | Client uses GitLab, Bitbucket, or CodePipeline | [`ci-alternatives.md`](references/ci-alternatives.md) |

## Create or change a reusable module

1. **Decide whether it should be a module at all.** A module represents a meaningful piece of infrastructure — multiple resources working together as a reusable concept. Do not wrap a single resource; put simple project-specific resources directly in root `main.tf` and stop here. [→](references/module-authoring.md#when-to-create-a-module)
2. **Boundaries.** Keep `modules/` flat and let the root module compose. Pass IDs and ARNs in as variables rather than letting a module discover its dependencies with `data` lookups. Nested `modules/` is only for internal decomposition of a single shared module. [→](references/module-authoring.md#module-boundaries)
3. **Files:** `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`, `README.md`, `examples/`. The README is required — terraform-docs injects into it and CI fails on a diff. The example must plan cleanly. [→](references/module-authoring.md#file-checklist)
4. **Interface contract:** every input and output has a `description`; inputs have explicit types and `nullable = false` where null is invalid; `validation` blocks for domain constraints; expose only the outputs callers need; `sensitive = true` on secrets. [→](references/module-authoring.md#interface-contract)
5. **Changing an existing module:** find the callers first. Additive changes are safe; removing or renaming a variable or output, narrowing a type, or tightening a validation is breaking. [→](references/module-authoring.md#changing-an-existing-module)

## Validation

Before calling any job done:

- **Operate** — plan reviewed by the user; temp plan file removed; no lock left behind.
- **Scaffold** — the step 7 gate passes; every file in the layout exists; no `dynamodb_table` anywhere.
- **Module** — `terraform-docs` produces no diff; `examples/` plans clean; every variable and output has a description.

## Resources

| File | Contents |
|---|---|
| [`references/terraform-safety.md`](references/terraform-safety.md) | Why the safety rules exist; state locks and force-unlock; formatting policy; plan artifacts; temp-file hygiene; OpenTofu |
| [`references/project-layout.md`](references/project-layout.md) | Repo tree, version baseline, lock file, `providers.tf`, tflint/trivy/terraform-docs config, Devbox |
| [`references/state-backend.md`](references/state-backend.md) | `backend.tf`, native S3 locking, IAM for state, DynamoDB migration procedure |
| [`references/ci-github-actions.md`](references/ci-github-actions.md) | Default pipeline: composite action, workflow, dependabot, CI failure → local fix |
| [`references/module-authoring.md`](references/module-authoring.md) | Module boundaries, file checklist, interface contract, source pinning, changing a module |
| [`references/multi-account.md`](references/multi-account.md) | Account model, state placement, cross-account providers and bucket policy |
| [`references/aws-oidc-bootstrap.md`](references/aws-oidc-bootstrap.md) | OIDC provider, trust policy, plan vs apply roles, bootstrap chicken-and-egg |
| [`references/tagging.md`](references/tagging.md) | Baseline tags, MAP `map-migrated`, partner attribution, `default_tags` limits |
| [`references/ci-alternatives.md`](references/ci-alternatives.md) | Porting contract and per-platform gaps for GitLab, Bitbucket, CodePipeline |
