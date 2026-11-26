# CI on platforms other than GitHub Actions

Scope: what a Terraform pipeline must do regardless of platform, and what changes per platform. Not here: the default GitHub Actions pipeline (see `ci-github-actions.md`), which is what to generate unless the user asked otherwise.

This file is a porting contract, not a set of templates. Write the pipeline in the target platform's idiom and check it against the invariants below.

## Invariants

Any Terraform pipeline, on any platform, must:

1. **Authenticate without static credentials.** OIDC federation to an IAM role, or a platform-native equivalent. Never long-lived access keys in CI variables.
2. **Scope the deploy role to one repository and one environment.** Whatever the platform's identity claim is, pin it exactly — see `aws-oidc-bootstrap.md` for why wildcards are dangerous.
3. **Use separate plan and apply roles.** Plan runs on untrusted-ish triggers (any PR/MR author); it should be read-only.
4. **Init with the environment's backend config**: `terraform init -backend-config=config/<env>/<region>.hcl`.
5. **Check formatting without writing**: `terraform fmt -check -diff -recursive`. Exit 3 means unformatted; exit 2 means the HCL does not parse.
6. **Run the full validation gate on every change**: `validate`, `tflint --init && tflint --recursive`, `trivy config .`, terraform-docs with fail-on-diff, and the provider lock check.
7. **Plan on every proposed change and surface the plan to the reviewer** in the code-review UI.
8. **Gate apply behind a protected branch plus explicit human approval.** This is what substitutes for applying the exact reviewed plan file.
9. **Treat plan output and plan files as secrets.** Short retention, restricted access, never in a public artifact or an unfiltered comment. See `terraform-safety.md#plan-artifacts-are-sensitive`.

Anything that satisfies all nine is an acceptable port. Anything that skips 1, 2, 8, or 9 is not.

## Per-platform gaps

| | Identity | Approval gate | Plan comment |
|---|---|---|---|
| **GitHub Actions** (default) | OIDC → IAM role, `sub` claim per repo/environment | GitHub Environment protection rules | `borchero/terraform-plan-comment` |
| **GitLab CI** | OIDC via CI job JWT (`id_tokens`), `sub` scoped to project + ref | Protected environments + manual `when: manual` job | No drop-in — post to the MR notes API from the job |
| **Bitbucket Pipelines** | OIDC via Pipelines identity token, `sub` scoped to workspace/repo/step | Deployment environments with admin approval | No drop-in — post via the Bitbucket PR comments API |
| **CodeBuild / CodePipeline** | **No OIDC needed** — runs inside AWS with a service role | CodePipeline manual approval action | No native PR comment; post from the build via the VCS API |

Notes that actually matter when porting:

- **CodeBuild/CodePipeline is the odd one out.** It already runs in AWS, so the whole OIDC federation layer disappears — attach an IAM service role to the build project instead. It also has no built-in concept of a pull-request plan comment, so plan visibility has to be built. Cross-account applies use `sts:AssumeRole` from the build role rather than a federated identity.
- **No platform has an equivalent of `borchero/terraform-plan-comment`.** Every port needs its own "render the plan and post it to the review thread" step. Render with `terraform show -no-color <planfile>` and remember the output can contain secrets — filter or truncate before posting.
- **GitLab and Bitbucket both federate fine to AWS**, but their `sub` claim formats differ from GitHub's. Read the actual token claims when building the trust policy rather than adapting GitHub's string.

## Repo layout

The Terraform files themselves do not change. `config/<env>/<region>.{hcl,tfvars}`, the root module, and `modules/` are platform-independent — only `.github/` is replaced by the target platform's config. Keep the environment/region matrix expressed in the same `config/` structure so the layout stays recognizable across clients.
