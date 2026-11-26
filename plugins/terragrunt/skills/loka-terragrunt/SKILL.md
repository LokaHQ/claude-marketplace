---
name: loka-terragrunt
description: "Scaffold and bootstrap Loka's AWS multi-account Terragrunt layout: a management-account-driven AWS Organizations setup (OUs, Control Tower Account Factory), per-account root.hcl/account.hcl wiring with S3 native-lock remote state, cross-account execution-role assumption, and a CI/CD plan/apply pipeline (GitHub Actions with OIDC + StackSet-propagated execution role, or CodeBuild+GitLab). Use when standing up a brand-new multi-account Terragrunt org from scratch, onboarding a new workload account into a dev/stage/production tier (starting infra is VPC + subnets only), wiring the account-factory/OU tree, setting up cross-account execution-role trust, or building the terragrunt validate/plan/apply pipeline. Does not cover day-to-day terragrunt init/plan/apply/fmt/validate/force-unlock on an already-bootstrapped project, or plain single-account Terraform scaffolding — use loka-terraform for those."
metadata:
  version: "1.0.0"
allowed-tools: Read, Grep, Glob, Bash, Edit, Write, AskUserQuestion
---

# Terragrunt multi-account bootstrap — Loka edition

## Overview

Two jobs:

- **Bootstrap a new org** — management account (optionally split into management/security/automation), the OU tree, Control Tower Account Factory wiring, cross-account execution-role trust, and the CI/CD pipeline. One-time, high blast radius.
- **Onboard a new workload account** — add one more account (dev, stage, or production tier) to an org that's already bootstrapped. The common, repeatable job. Starting infra is **VPC + subnets only** — nothing else, by default.

This is the Terragrunt-specific counterpart to `loka-terraform`'s plain-Terraform scaffold. `loka-terraform` explicitly disclaims scaffolding Terragrunt projects ("client-owned and inherited... operates them safely but does not scaffold them") — this skill fills that gap: multi-account layout, org bootstrap, and CI/CD authoring for Terragrunt. Output is **generated in place** from the patterns documented in `references/`, not cloned from an external template repo.

**When NOT to use this skill:**
- Day-to-day `terragrunt init/plan/apply/fmt/validate`, or unsticking a state lock, on a project that's already bootstrapped → `loka-terraform`.
- Plain single-account Terraform scaffolding (no Terragrunt) → `loka-terraform`.
- Raw Terraform or OpenTofu work with no Terragrunt layer — writing/reviewing a bare `main.tf` root module, running `terraform`/`tofu` directly, or any project that isn't organized as a multi-account `root.hcl`/`account.hcl` tree → `loka-terraform`. This skill only applies once Terragrunt is the orchestration layer.
- AWS CDK → `loka-aws-cdk-ts`.

## Step 0 — check current Terraform/Terragrunt releases before generating anything

Before pinning any version or writing any HCL, run a web search for:
- The latest stable Terraform release (and, if OpenTofu is in play, the latest OpenTofu release).
- The latest Terragrunt release.

Compare what you find against the versions this skill's reference docs and any pre-commit/CI config in the target repo currently pin (`required_version` in `architecture.md`, the tool versions in the CI workflow, and any existing `.pre-commit-config.yaml`/workflow file — see `references/quality-gates.md`). Skim each project's changelog between the pinned version and latest for:
- New features relevant to what's being generated here (e.g. changes to `generate` blocks, remote-state locking, the S3 backend's `assume_role` block shape, `--queue-include-dir`/`--queue-exclude-dir` behavior, `hcl fmt` vs `hcl format`).
- Fixes or deprecations that affect a pattern this skill documents.

Don't silently bump a pinned version — if a newer release exists, tell the user what changed and ask whether to adopt it before generating output that pins to it. If nothing has meaningfully changed, say so briefly and proceed with the versions already documented in `references/`.

## Step 1 — gather required inputs (ask, don't assume)

Before generating anything, determine which job this is, then ask only what that job needs. Never invent account IDs, emails, CIDRs, or environment tiers.

**Both jobs:**
- Org/project name, AWS region(s).
- **CI provider — ask, don't default to either.** GitHub → `references/cicd-github-actions.md` (OIDC, no static credentials, execution role auto-propagated via StackSet, GitHub Environments as the real approval gate). GitLab → `references/cicd-gitlab-codebuild.md` (CodeBuild, CodeConnections, no AWS-native approval gate — gating lives entirely in GitLab).

**Org bootstrap only** (`references/org-bootstrap.md`):
- Single management account, or the fuller management/security/automation split — ask, don't default to the more complex shape.
- OU structure (flat `Workloads` OU, or per-tier `Workloads/Dev|Stage|Production` — only worth the extra levels if tier-scoped SCPs are actually planned).
- Management/security/automation account emails, SSO admin email.

**New-account onboarding only** (`references/new-account-scaffold.md`):
- **Always ask which environment tier this account is: `dev`, `stage`, or `production`.** Never infer it from the account or customer name — a customer called "acme-prod" is not evidence enough on its own.
- Account name, account email, SSO admin email, target OU.
- VPC CIDR — check it against the registry pattern in `references/vpc-cidr-registry.md` before assigning one, to avoid collisions with existing accounts in any tier.

## Job 1: Bootstrap a new org

See `references/org-bootstrap.md` for the management-account OU/account-factory wiring, the two ways to get a cross-account execution role into every account (per-account module vs. self-extending StackSet), and where the CI/CD entrypoint lives. Generate `RUNBOOK.md` at the repo root as the final step — see `references/runbook.md`.

## Job 2: Onboard a new workload account

See `references/new-account-scaffold.md` for the workload-type-then-tier directory layout (`accounts/workloads/<workload-type>/<tier>/`) and the minimal VPC+subnets-only starting Terraform module. Everything else (databases, compute, queues, VPN, frontend, etc.) is an optional catalog entry to add later — only when asked. Update (don't replace) the repo's existing `RUNBOOK.md` with the new account — see `references/runbook.md`.

## Architecture reference

See `references/architecture.md` for how `root.hcl` and `account.hcl` fit together: account discovery, cross-account role assumption (the optional `assume_role_name` field and its provider + remote-state wiring), and remote state.

## CI/CD wiring

- `references/cicd-github-actions.md` — GitHub Actions with OIDC, a StackSet-propagated execution role that self-extends to new accounts, PR-triggered plan (matrixed per unit, with an upserted PR comment), and push-triggered apply gated per unit by a GitHub Environment (a real approval gate).
- `references/cicd-gitlab-codebuild.md` — two CodeBuild projects (validate/plan, apply) sourced via GitLab CodeConnections. No AWS-native approval gate — that lives in GitLab itself.

## Local pre-commit hooks

Every generated repo (org bootstrap or a repo receiving its first workload account) gets a `.pre-commit-config.yaml` plus `trivy.yaml`/`.trivyignore.yaml` mirroring the CI fmt+trivy checks — see `references/quality-gates.md`. Keep the tool version pins in the pre-commit comment, the CI workflow, and Step 0's release check all in agreement; don't let them drift independently.

## Validation

Before considering generated output done:
- `terragrunt hcl fmt` on every new/changed `.hcl` file.
- `terragrunt validate-inputs` and `terragrunt init` (read-only — never run `apply` unless the user explicitly asked for that account in that environment).
- Confirm every generated `generate "provider"` block includes an `allowed_account_ids` guard — this is what stops a misconfigured include from silently applying to the wrong account.
- Confirm no client-specific naming (a client's real project name, account IDs, emails, or CI org/repo) leaked into generated files — everything should read as this org's own values, supplied in Step 1, not a copy-pasted example.
- For new-account onboarding: confirm the account only provisions VPC + subnets, and that the environment tier was asked for explicitly (not inferred) and is reflected consistently in the directory path, `account.hcl`, and the CI unit name.
- Confirm networking is provisioned by a `module "vpc"` call into `modules/vpc` (or an equivalent module the target repo already has), not by VPC/subnet/route-table/NAT resources duplicated inline in the workload template.
- Confirm `RUNBOOK.md` exists at the repo root, is filled in with this org's real values (no leftover `<placeholder>` tokens), and — for new-account onboarding — its accounts table includes the account just added rather than being left as it was.

## Resources

- `references/architecture.md` — root.hcl / account.hcl mechanics, cross-account role assumption, remote state, provider generation.
- `references/org-bootstrap.md` — management account, OUs, Account Factory, cross-account execution-role options.
- `references/new-account-scaffold.md` — onboarding a new dev/stage/production workload account, minimal VPC+subnets scope, optional-modules catalog.
- `references/cicd-github-actions.md` — GitHub Actions + OIDC + StackSet-propagated execution role; PR plan, environment-gated apply.
- `references/cicd-gitlab-codebuild.md` — CodeBuild validate/plan + apply pipeline for a GitLab-hosted repo.
- `references/vpc-cidr-registry.md` — central CIDR allocation registry to avoid collisions across accounts.
- `references/quality-gates.md` — local pre-commit hooks (terraform fmt, terragrunt hcl format, trivy config scan) mirroring CI.
- `references/runbook.md` — the generated `RUNBOOK.md` content: prerequisites, the one-time state-bucket bootstrap, ordered manual/AI-executable setup steps, and an accounts table kept current across onboardings.
