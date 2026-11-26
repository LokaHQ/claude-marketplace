# CI/CD: CodeBuild validate/plan and apply pipeline (GitLab)

Use this pattern for a GitLab-hosted repo. For a GitHub-hosted repo, use `cicd-github-actions.md` instead — it uses OIDC (no static CI credentials) and a StackSet-propagated execution role that self-extends to new accounts, which this CodeBuild pattern does not do on its own.

## Shape: two independent CodeBuild projects, not one CodePipeline

This pattern uses two standalone AWS CodeBuild projects — not a single `aws_codepipeline` with stages — both living in the **automation** account:

- **validate-plan** — runs on every change (e.g. an MR/PR). Read-only.
- **apply** — a separate project, invoked deliberately, never automatically from the validate-plan run.

Both are sourced from a GitLab or GitHub repo via a CodeConnections/CodeStar connection (`modules/codestar-connection`) — a single `aws_codestarconnections_connection` resource. **Important operational note:** this connection is created in `PENDING` state by Terraform and must be completed once, manually, via an OAuth handshake in the AWS Console — nothing in code automates that handshake. Tell the user this step is required after the first apply.

## `modules/terragrunt-pipeline` — validate + plan

Provisions per CodeBuild project: an S3 artifacts bucket (versioned, SSE, public access blocked), an SNS topic for build notifications, a CloudWatch log group, an IAM role scoped to logs/artifacts/state-bucket/lock/`sts:AssumeRole` on the cross-account CI role/Organizations read/Secrets Manager read (for the git-host API token)/`codeconnections:GetConnectionToken`, a security group, and the `aws_codebuild_project` itself with:

```hcl
source {
  type      = "GITHUB" # or "GITLAB"
  location  = "https://github.com/your-org/your-repo.git"
  buildspec = "buildspecs/validate-plan-buildspec.yml"
  auth = {
    type     = "CODECONNECTIONS"
    resource = var.codestar_connection_arn
  }
}
```

The buildspec: installs pinned Terragrunt/Terraform versions, assumes the cross-account CI role in `pre_build`, then in `build` runs `terragrunt init/validate-inputs/validate/plan --all` from the `accounts/` root — excluding sensitive account directories explicitly (e.g. `--queue-exclude-dir './operations/security/infra'`) — and in `post_build` writes a JSON result artifact and posts a plan summary back to the PR/MR via the git host's API. Pin these same Terraform/Terragrunt versions in the repo's local pre-commit hooks (`references/quality-gates.md`) so a contributor's `fmt` output can't disagree with what CI enforces.

**This targets the whole `accounts/` tree in one run, not a single account directory.** If you need per-account plans, scope with `--queue-include-dir`/`--queue-exclude-dir` rather than standing up one CodeBuild project per account.

## `modules/terragrunt-apply-pipeline` — apply

Structurally the same module shape, `-apply` suffix, buildspec `buildspecs/apply-buildspec.yml`. Two things to get right:

- **No AWS-native approval gate exists in this pattern.** There is no `aws_codepipeline` manual-approval stage, no CodeStar Notifications approval action. The only Terraform-side gate is a feature flag (e.g. `var.enable_terragrunt_apply_pipeline`) controlling whether the IAM permission to `codebuild:StartBuild` on the apply project even exists. **The actual approval gate is a manual/protected job in the CI provider itself** (a GitLab protected manual job, or a GitHub Actions environment with required reviewers) — say this explicitly to the user rather than implying Terraform enforces an approval step it doesn't.
- If the source type delivers a zip archive rather than a git checkout (true for CodeBuild's `GITLAB`/`GITHUB` source types), the buildspec needs `git init && git commit` locally before running terragrunt/git-aware tooling — carry this forward if you hit "not a git repository" errors in a generated buildspec.

## Cross-account role assumption

The CI role assumed in `pre_build` should be the automation account's own cross-account role (`sts:AssumeRole`, org-scoped trust), which is then followed by a **second** hop into the target account's `TerragruntExecutionRole` for the actual `plan`/`apply` — see the recommended pattern in `org-bootstrap.md`. Don't run `terragrunt apply --all` across every account with a single, un-scoped set of credentials.

## If the git host is GitHub

Don't adapt this CodeBuild pattern to a GitHub source — use `cicd-github-actions.md` directly. It documents the equivalent, more idiomatic GitHub setup: OIDC role assumption instead of a static CI IAM user, `pull_request`-triggered plan, and `push`-triggered apply gated per unit by a GitHub Environment with required reviewers (an actual approval gate, unlike this pattern's CI-provider-side-only gating).
