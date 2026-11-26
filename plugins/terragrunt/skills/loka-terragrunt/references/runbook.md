# `RUNBOOK.md`: the manual/AI setup checklist every scaffolded repo gets

Every repo this skill scaffolds gets a `RUNBOOK.md` at its root — generated once during org bootstrap (Job 1), then updated (never replaced) each time a new workload account is onboarded (Job 2). It exists because a chunk of standing up this pattern is either genuinely manual (browser/console-only, no Terraform resource for it) or has to happen in a specific order across multiple `terragrunt apply` runs and a slow async AWS process (Control Tower Account Factory) — none of which is obvious just from reading the HCL. Fill in this skill's own placeholders with the org's real values (account IDs, emails, region, repo name) — never leave `<placeholder>` tokens in the generated file.

Mark every step **(manual)** or **(automatable)**:
- **(manual)** — requires a human: browser/console interaction, an irreversible confirmation, or information only a person has (a real email, approving a specific plan).
- **(automatable)** — safe for an AI agent (or a script) to run unattended, in the sense that it's read-only, idempotent, or reversible.

## Prerequisites — confirm before running this skill at all

- AWS Organizations is enabled, with the target management account as the org's payer account.
- **AWS Control Tower is already enrolled** in that org. This skill's Account Factory wiring (`org-bootstrap.md`) assumes a landing zone already exists — it does not set one up. Enrolling Control Tower for the first time is a console-driven, hours-long process; do it before touching this skill. **(manual)**
- IAM Identity Center (AWS SSO) is enabled in the org, with at least one admin permission set, if generated templates reference SSO group/permission-set ARNs.
- Git host access: a GitHub org/repo (GitHub Actions pattern) or a GitLab group/repo (CodeBuild pattern), with admin rights to add environments, secrets, or a CodeConnections integration.
- Local tooling installed and pinned to whatever Step 0 decided: Terraform, Terragrunt, AWS CLI v2, and optionally `gh`/`glab` for scripting repo settings.
- Every `account_email`/`sso_user_email` that will go into the `accounts` map is a real, unique address never used by any other AWS account — AWS Organizations enforces org-wide uniqueness and will reject a reused one at apply time.

## One-time bootstrap: the state bucket has to exist before the first `terragrunt init`

`root.hcl`'s `remote_state` block points at an S3 bucket that Terraform itself is expected to manage — but nothing can `init` against a backend that doesn't exist yet, and this repo has no other bucket to store *that* bucket's own state. Create it out-of-band, once, before anything else:

```bash
aws s3api create-bucket --bucket <bucket-name> --region <region>
aws s3api put-bucket-versioning --bucket <bucket-name> --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket <bucket-name> --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
aws s3api put-public-access-block --bucket <bucket-name> --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

**(manual)** — needs credentials in the management account with bucket-create rights. This is a deliberate, one-time exception to "everything is Terraform-managed."

## Org bootstrap (run once)

1. `cd accounts/management/<setup-name>/infra && terragrunt init && terragrunt plan` — review the plan. **(automatable)**
2. `terragrunt apply` — creates the OIDC provider/hub role (or CodeConnections), the execution-role StackSet, and (if included) the OU tree + Account Factory wiring. **(manual)** — first real-account apply, always confirm with a human first.
3. **GitLab only:** complete the CodeConnections OAuth handshake in the AWS Console (Developer Tools → Settings → Connections) — Terraform leaves the connection `PENDING`; nothing can click through the OAuth prompt on its own. **(manual)**
4. **GitHub Actions only:** create the repo's GitHub Environments (one per CI unit, e.g. `app-dev`, `app-production`) with required reviewers configured, unless the org has separately adopted the `integrations/github` Terraform provider to manage this. **(manual)** by default.
5. Wait for Control Tower Account Factory to actually finish provisioning any new accounts named in the `accounts` map — this can take 20–40 minutes per account. Poll with `aws organizations list-accounts --query "Accounts[?Name=='<account-name>']"` or check the Service Catalog "Provisioned Products" status in the console. **(automatable)** to poll, but don't proceed to the next step until it reports `ACTIVE`.

## New workload account onboarding (repeat per account)

1. Confirm the account landed in AWS Organizations: `aws organizations list-accounts --query "Accounts[?Name=='<account-name>']"`. **(automatable)**
2. Confirm the execution role already exists in the new account — check the StackSet instance status (Option B) or apply the per-account execution-role module first (Option A). The very first `terragrunt init` in the new account's `infra/` dir will fail outright if this role isn't there yet, since `root.hcl`'s `assume_role_name` hop has nothing to assume. **(automatable)** to check, blocking either way.
3. `cd accounts/workloads/<workload-type>/<tier>/infra && terragrunt init && terragrunt plan` — review. **(automatable)**
4. `terragrunt apply`. **(manual)** — always confirm with a human before the first apply on a new account.
5. Register the new CI unit — a matrix entry (GitHub Actions), a GitHub Environment with reviewers, or a `--queue-include-dir` scope (GitLab/CodeBuild) — see `cicd-github-actions.md` / `cicd-gitlab-codebuild.md`. **(manual)** for the GitHub Environment specifically; the workflow YAML edit itself is **(automatable)**.
6. Register the account's CIDR in the central registry (`vpc-cidr-registry.md`). **(automatable)**
7. Update `RUNBOOK.md`'s account list (below) with the new account. **(automatable)**

## Post-setup verification

- `aws sts get-caller-identity` after each assume-role hop, to confirm the second-hop execution role is actually reachable, not just the hub role.
- `terragrunt validate-inputs` in every account directory.
- Open a throwaway PR touching `accounts/**` and confirm the plan workflow triggers and posts a comment — a cheap end-to-end check that the CI wiring itself works, not just the Terraform.

## Accounts in this org

*(Update this table every time a new account is onboarded — don't leave it as a template.)*

| Account | Tier | Account ID | Region | CI unit |
| --- | --- | --- | --- | --- |
| management | — | `<id>` | `<region>` | — |
| `<workload-type>` | dev / stage / production | `<id>` | `<region>` | `<workload-type>-<tier>` |

## Running this runbook with an AI agent

An AI agent can safely execute every step marked **(automatable)** without stopping: read-only checks, `init`/`plan`/`validate-inputs`, file edits, polling account status. For every step marked **(manual)**, the agent should stop and hand back to a human rather than attempting to work around it — there is no API for an OAuth click-through or a first `apply` against a real account that should happen without a person confirming it first. When resuming a partially-completed runbook, re-run the verification checks before continuing rather than assuming a manual step already happened.
