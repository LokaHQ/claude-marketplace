# OIDC deploy role bootstrap

Scope: creating the GitHub Actions OIDC provider and the IAM roles the pipeline assumes. Not here: how the pipeline uses them (see `ci-github-actions.md`), account topology (see `multi-account.md`).

The pipeline needs a role ARN before it can run anything. This is the file that answers "where does that ARN come from".

## The OIDC provider

One per AWS account. `aws_iam_openid_connect_provider` for `token.actions.githubusercontent.com` **can only exist once per account** — if a second project tries to create it, that apply fails. Check first, and reference the existing one with a data source when it is already there.

```hcl
resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
  # thumbprint_list intentionally omitted — see below
}
```

**Do not set `thumbprint_list`.** AWS validates GitHub's JWKS endpoint against its own library of trusted CAs and ignores configured thumbprints for well-known providers including GitHub. Worse, if you set one and later remove it, Terraform keeps the original list in state rather than prompting IAM to re-fetch. The `6938fd4d...` thumbprint you will find in older blog posts is obsolete; leave the argument out entirely.

## The trust policy

The `sub` claim is what stops other repositories from assuming your role. GitHub requires at least one condition on it — a role trusting the provider with no `sub` condition can be assumed from **any** GitHub repository on the internet.

```hcl
data "aws_iam_policy_document" "github_actions_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${var.github_org}/${var.github_repo}:environment:${var.environment}"]
    }
  }
}

resource "aws_iam_role" "terraform" {
  name                 = "${var.project_name}-terraform-${var.environment}"
  assume_role_policy   = data.aws_iam_policy_document.github_actions_assume.json
  max_session_duration = 3600
}
```

Subject claim formats:

| Trigger | `sub` value |
|---|---|
| Branch | `repo:ORG/REPO:ref:refs/heads/BRANCH` |
| Tag | `repo:ORG/REPO:ref:refs/tags/TAG` |
| GitHub Environment | `repo:ORG/REPO:environment:ENVNAME` |
| Pull request | `repo:ORG/REPO:pull_request` |

**Repositories created after 2026-07-15 use an immutable `sub` format** that embeds numeric owner and repo IDs — `repo:octo-org@123456/octo-repo@456789:ref:refs/heads/main`. A trust policy written in the old format will silently fail to match on a new repo. Check the actual token claim if `AssumeRoleWithWebIdentity` is denied on a freshly created repository.

### Use StringEquals, not StringLike

`StringLike` with a wildcard is the standard footgun:

- `repo:my-org/*` lets **any repository in the org** — including one a contractor creates tomorrow — assume your production deploy role.
- `repo:my-org/my-repo:*` includes `pull_request`, so anyone who can open a PR against the repo can assume it.

Enumerate exact subjects. If you genuinely need several, list them all in `values`.

### Separate plan and apply roles

Plan jobs run on pull requests, and PRs have no GitHub Environment, so their token's `sub` is `repo:ORG/REPO:pull_request`. Do **not** widen the apply role to cover that. Create a second role:

- **plan role** — `sub = repo:ORG/REPO:pull_request`, read-only permissions plus state read/write and lock access
- **apply role** — `sub = repo:ORG/REPO:environment:<env>`, full deploy permissions

A PR from any contributor with write access runs the plan role. That is a good reason for it to be read-only.

## Where the bootstrap lives

The role that lets CI apply Terraform cannot be created by that CI. Something has to run once with human credentials.

**Default: a `bootstrap/` directory in the same repo, with its own state, applied once from an SSO session.** It creates the state bucket (versioning, encryption, public access block), the OIDC provider, and the per-environment roles. Run it in two phases: first apply with local state, then add the backend block pointing at the bucket it just created and `init -migrate-state`. Codified, reviewable, and easy to re-run when a new environment is added.

**When the client already has a landing zone or shared-services account**, the OIDC provider and roles usually belong to that team's repo instead. Ask before creating an OIDC provider in an account you do not own — remember it is a singleton, so creating one can break their stack.

**Click-ops** is acceptable only as an emergency unblock, and the resources must be imported into the bootstrap stack afterwards.

## Workflow side

```yaml
permissions: {}          # deny by default at workflow level

jobs:
  apply-prod-us-east-1:
    environment: prod
    permissions:
      id-token: write     # mint the OIDC JWT
      contents: read      # actions/checkout
```

`id-token: write` belongs on the jobs that authenticate to AWS, not on the whole workflow.

## When AssumeRoleWithWebIdentity is denied

1. Print the token's claims in the failing job and compare `sub` against the trust policy character by character.
2. Confirm `aud` is `sts.amazonaws.com`.
3. On a repo created after 2026-07-15, check for the immutable `sub` format.
4. Confirm the job actually has `id-token: write`.
5. Confirm the OIDC provider exists in the **target** account — in a multi-account setup it must exist in each account holding a role, or the role must be assumed through an account that has one.
