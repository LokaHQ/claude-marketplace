# CI/CD: GitHub Actions with OIDC + StackSet-propagated execution role

This is the primary CI/CD pattern for a GitHub-hosted Terragrunt repo — no static CI credentials, no manual connection handshake, and new accounts pick up their execution role automatically. Use `cicd-gitlab-codebuild.md` instead for a GitLab-hosted repo.

## Shape

- **One GitHub OIDC entrypoint role in the management account** (`phin-github-actions` in the source example — name it per org), assumed via `id-token: write` + `aws-actions/configure-aws-credentials`. No IAM user, no long-lived access keys anywhere.
- **A CloudFormation StackSet, deployed from the management account, auto-provisions the per-account execution role** (`phin-terragrunt-execution`) into every account in the target OU(s) — including accounts created *after* the StackSet exists. This is the key scaling win over deploying an execution-role module per account template (`org-bootstrap.md`'s alternative): onboard a new workload account via Account Factory into the right OU, and it already has its execution role, no separate apply required for that role.
- **Terragrunt itself performs the second assume-role hop** into each account's execution role, driven by an optional `assume_role_name` field in that account's `account.hcl` — see `architecture.md`. The workflow only ever holds the management-account OIDC role; it never touches a workload account's credentials directly.
- **Plan runs on every PR** (matrix across units); **apply runs on push to `main`**, gated per unit by a **GitHub Environment** — this is a real, native approval gate (required reviewers), unlike the CodeBuild/GitLab pattern which has none.

## Management-account setup: OIDC provider + hub role + StackSets

```hcl
resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
  # Thumbprints omitted deliberately — AWS trusts GitHub's OIDC issuer via its own CA library.
}

resource "aws_iam_role" "github_actions" {
  name               = "<org>-github-actions"
  assume_role_policy = jsonencode({
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Condition = {
        StringEquals = { "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com" }
        StringLike   = { "token.actions.githubusercontent.com:sub" = ["repo:<org>/<repo>:*"] }
      }
    }]
  })
}
```

Scope the `sub` condition to `repo:<org>/<repo>:*` for every repo that needs to assume this role — a trailing wildcard covers all refs/environments for that repo. Don't scope it any broader than the repos that actually need it.

This role's own permissions are narrow — only enough to chain-assume further, plus read/write the shared state bucket:

```hcl
statement {
  sid       = "AssumeMemberRoles"
  actions   = ["sts:AssumeRole", "sts:TagSession"]
  resources = ["arn:aws:iam::*:role/<execution-role-name>"]
}
```

Then a service-managed StackSet deploys the execution role to every account in the target OU:

```hcl
resource "aws_cloudformation_stack_set" "terragrunt_execution_role" {
  permission_model = "SERVICE_MANAGED"
  capabilities     = ["CAPABILITY_NAMED_IAM"]
  template_body    = file("${path.module}/cfn/member-account-role.yaml")
  auto_deployment { enabled = true }
}

resource "aws_cloudformation_stack_set_instance" "terragrunt_execution_role" {
  stack_set_name = aws_cloudformation_stack_set.terragrunt_execution_role.name
  deployment_targets { organizational_unit_ids = ["<workloads OU id>"] }
}
```

The CFN template's role trust allows only two principals: the management GitHub Actions role ARN (CI) and the management account root (so a local admin can still assume it directly for manual/debug work) — not a wildcard, not every account in the org. Its managed policy defaults to `AdministratorAccess`; tighten to a scoped policy per org risk tolerance once the pattern is proven.

**Why a StackSet instead of a per-account Terraform module:** `auto_deployment { enabled = true }` means any account added to the target OU later — including ones Account Factory provisions going forward — gets the execution role without a second apply. The `modules/terragrunt-execution-role`-per-template approach in `org-bootstrap.md` works too and is simpler to reason about for a small, static set of accounts, but doesn't self-extend to new accounts the way a StackSet does. Prefer the StackSet once the org expects to add accounts routinely.

## State bucket policy must anticipate future accounts

Because the execution role is auto-deployed to any account added to the OU, the state bucket's resource policy should grant access by **role name pattern + org ID**, not by a maintained list of account IDs — otherwise every new account needs a manual bucket-policy edit before its first apply can read/write state:

```hcl
statement {
  sid       = "AllowMemberTerragruntExecution"
  effect    = "Allow"
  actions   = ["s3:ListBucket", "s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
  resources = [aws_s3_bucket.state.arn, "${aws_s3_bucket.state.arn}/*"]
  principals { type = "AWS"; identifiers = ["*"] }
  condition {
    test     = "StringEquals"
    variable = "aws:PrincipalOrgID"
    values   = [data.aws_organizations_organization.this.id]
  }
  condition {
    test     = "ArnLike"
    variable = "aws:PrincipalArn"
    values   = ["arn:aws:iam::*:role/<execution-role-name>"]
  }
}
```

Keep an explicit per-account-ID statement too if some principals (e.g. local admin sessions assuming account root) need access without going through the execution role — the two approaches are complementary, not exclusive.

## Workflow: plan on PR

A composite action (`.github/actions/setup-infra`) wraps credential setup + tool install so both plan and apply workflows share it:

```yaml
runs:
  using: composite
  steps:
    - uses: aws-actions/configure-aws-credentials@v6
      with: { role-to-assume: <management OIDC role arn>, aws-region: <region> }
    - uses: hashicorp/setup-terraform@v4
      with: { terraform_version: <pinned>, terraform_wrapper: false } # wrapper=false: Terragrunt needs to parse raw stdout
    - uses: gruntwork-io/terragrunt-action@v3
      with: { tg_version: <pinned>, tf_path: terraform } # tf_path=terraform: keeps HashiCorp Terraform, not the action's default OpenTofu
```

The plan workflow triggers on `pull_request` (path-filtered to the terragrunt root), matrixes over each unit (one entry per `<workload>-<tier>`, e.g. `hpc-dev`, `platform-stg`, `platform-prod` — a management/org-bootstrap unit is typically excluded from PR plans since it touches OIDC/StackSets and needs admin judgment, not an automatic plan), and for each unit: `terragrunt init` → `terragrunt plan -out=tfplan`, uploads the plan as a build artifact, and upserts a single PR comment per unit (matched by an HTML comment marker so re-runs update the same comment instead of piling up new ones). A final aggregate job requires every matrix leg to have succeeded — set that aggregate job, not the matrix job itself, as the required status check on `main`.

Share a `terragrunt-unit-<unit>` concurrency group between the plan and apply workflows so a plan and an apply for the same unit's state can never race each other.

## Workflow: apply on push to main, gated by GitHub Environments

The apply workflow triggers on `push` to `main` and runs one job per unit, each pinned to a **GitHub Environment named after the unit** (`environment: hpc-dev`, `environment: platform-stg`, …). Configure required reviewers on each environment in repo settings — that protection rule *is* the approval gate; nothing in Terraform enforces it. Chain jobs with `needs:` to apply in a deliberate order (e.g. dev before stage before production):

```yaml
jobs:
  apply-dev:
    environment: hpc-dev
    steps: [checkout, setup-infra, "terragrunt init && terragrunt apply -auto-approve"]

  apply-stage:
    needs: apply-dev
    environment: platform-stg
    steps: [...]

  apply-prod:
    needs: apply-stage
    environment: platform-prod
    steps: [...]
```

Also add a `workflow_dispatch` path for a manual, single-unit apply — include a required typed `confirm` string input (e.g. must equal literally `apply`) as a cheap extra safety check against a mis-click, and use it as the only way to reach an org-bootstrap/management unit's apply (never on push).

## What this does not cover

Application deploy pipelines (building and shipping app containers/artifacts) are a separate concern from infra apply — if the org also needs that, give it its own, more narrowly-scoped role (chain-assumed from the same OIDC entrypoint, e.g. an ECR/ECS-scoped `<org>-ci-deploy` role via a second StackSet) rather than reusing the Terragrunt execution role for application deploys.
