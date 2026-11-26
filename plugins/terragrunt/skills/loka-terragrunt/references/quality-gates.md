# Local pre-commit hooks (mirroring CI)

Every generated repo gets a `.pre-commit-config.yaml` that runs the same checks locally that CI runs, so a bad format or a misconfiguration fails on the developer's machine instead of in a pipeline run. Pattern, adapted from a real Loka repo:

```yaml
# Mirrors .github/workflows/infra-checks.yml's fmt and trivy jobs, so pushes fail locally
# instead of in CI. terraform/terragrunt/trivy must be on PATH (CI pins terraform <X>,
# terragrunt <Y> — match those locally if fmt output ever disagrees).
repos:
  - repo: local
    hooks:
      - id: terraform-fmt
        name: terraform fmt
        entry: terraform fmt -check -recursive -diff <terragrunt-root>
        language: system
        files: ^<terragrunt-root>/.*\.tf$
        pass_filenames: false

      - id: terragrunt-hclfmt
        name: terragrunt hcl format
        entry: terragrunt hcl format --check --diff --working-dir <terragrunt-root>
        language: system
        files: ^<terragrunt-root>/.*\.hcl$
        pass_filenames: false

      - id: trivy-config
        name: trivy config scan
        entry: trivy config --config trivy.yaml --severity CRITICAL,HIGH --exit-code 1 --format table <terragrunt-root>
        language: system
        files: ^(<terragrunt-root>/.*\.tf|trivy\.yaml|\.trivyignore\.yaml)$
        pass_filenames: false
```

Replace `<terragrunt-root>` with the actual root of the generated tree (e.g. `terragrunt`, `accounts`, or `infra` — whatever the repo actually calls it; don't hardcode `infra` if the repo uses a different name). All three hooks are `local`/`system` — they shell out to `terraform`, `terragrunt`, and `trivy` already on `PATH` rather than pulling a pre-commit-hooks mirror repo, so CI and local runs use the exact same binaries.

**Version pins must match CI, not float independently.** Whatever `terraform_version`/`tg_version` the CI workflow pins (see `cicd-github-actions.md`'s `setup-infra` composite action, or `cicd-gitlab-codebuild.md`'s buildspec), the comment at the top of `.pre-commit-config.yaml` should name explicitly, so a contributor knows what to install locally when `fmt` output disagrees. Re-check both against Step 0's release lookup before generating either file — don't let the pre-commit comment and the CI workflow drift to different pins.

## Trivy config

Alongside `.pre-commit-config.yaml`, generate a `trivy.yaml` scoped to the terragrunt root and excluding cache/working directories and downloaded registry modules (scan the org's own wrapper/template code, not `terraform-aws-modules/*` internals):

```yaml
# IaC misconfiguration scan settings, shared by the pre-commit hook and CI.
# Action inputs (severity / exit-code / format) take precedence over this file.

ignorefile: .trivyignore.yaml

scan:
  skip-dirs:
    - "**/.terragrunt-cache"
    - "**/.terraform"

misconfiguration:
  terraform:
    exclude-downloaded-modules: true
```

Add an empty `.trivyignore.yaml` if the repo doesn't have one yet — don't generate suppressions speculatively; only add an entry there when a specific finding has been reviewed and deliberately accepted.

## What this replaces / does not replace

These hooks are a **local, fast pre-flight** — they don't replace the CI plan/apply pipeline (`cicd-github-actions.md` / `cicd-gitlab-codebuild.md`), which is the actual gate before merge. Their job is to catch formatting drift and known-bad misconfigurations before a push, not to validate `terragrunt plan` output (that still requires cloud credentials and belongs in CI, not a local hook).

## Optional: a real `terraform plan` against LocalStack, without cloud credentials

If someone wants to go a step further than `fmt`/`trivy` and actually exercise `terraform plan` against a module before pushing (real provider API calls, not just `validate`'s syntax/type check), `tflocal` (`pip install terraform-local` — install via `pipx` if the system Python is externally managed) plus a local LocalStack container is the fastest way, no AWS credentials or account required. Run it directly against a `templates/` module (bypassing terragrunt, so its S3 backend and `allowed_account_ids` guard don't get in the way), e.g. `cd templates/workloads/<type> && tflocal init && tflocal plan -var '...'`.

**LocalStack's `:latest` image now requires a paid `LOCALSTACK_AUTH_TOKEN`, even for Community-edition services** (a licensing change effective March 2026) — it exits immediately with "License activation failed" otherwise. Without a token, pin to a pre-change image instead: `docker run -d --name localstack -p 4566:4566 localstack/localstack:4.4.0`. Networking resources (VPC, subnets, routing, NAT, IAM, CloudWatch Logs) are Community-tier and work fine on that pinned version; AWS Organizations and CloudFormation StackSets (used in `org-bootstrap.md`'s management-account setup) are Pro-only regardless of image version, so this approach only covers workload-account networking, not the org bootstrap.
