# Project layout

Scope: the canonical Loka repo structure, version baseline, and tooling config. Not here: backend and state config (see `state-backend.md`), the CI pipeline (see `ci-github-actions.md`), module internals (see `module-authoring.md`), tags (see `tagging.md`).

This file is the authoritative copy of Loka's Terraform standard. When scaffolding a new project, generate every file listed here.

## Directory structure

```
├── .github/
│   ├── actions/
│   │   └── terraform/
│   │       └── action.yaml       # Reusable composite action for plan/apply
│   ├── workflows/
│   │   └── main.yaml             # CI/CD pipeline
│   └── dependabot.yaml           # Weekly action + provider updates
├── config/
│   ├── dev/
│   │   ├── <region>.hcl          # Backend config
│   │   └── <region>.tfvars       # Variable values for this env/region
│   └── prod/
│       ├── <region>.hcl
│       └── <region>.tfvars
├── modules/
│   └── README.md                 # "Place custom modules here"
├── .terraform-docs.yml
├── .terraform.lock.hcl           # committed
├── .tflint.hcl
├── backend.tf
├── main.tf
├── outputs.tf
├── providers.tf
├── trivy.yaml
├── variables.tf
└── versions.tf
```

Environments are driven by `config/<env>/<region>.hcl` + `.tfvars` pairs, not by separate directories per environment. A single root module is reused across environments through backend config and variable files. This is also what makes the layout multi-account-native — see `multi-account.md`.

## Version constraints

Pin the AWS provider to an **exact** version, not a range, so CI cannot silently pick up a new provider mid-review. Dependabot bumps it deliberately (see `ci-github-actions.md#dependabot`).

```hcl
# versions.tf
terraform {
  required_version = "~> 1.15.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.59.0"
    }
  }
}
```

Keep the three places that carry a version in step: `versions.tf`, the `TERRAFORM_VERSION` env in `main.yaml`, and any module's own `versions.tf`.

## .terraform.lock.hcl

Commit it. It is how a code review can see a dependency change. Regenerate for every platform the team and CI actually use:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=linux_arm64 \
  -platform=darwin_arm64 \
  -platform=darwin_amd64
```

`linux_arm64` covers ARM CI runners and `darwin_arm64` covers Apple Silicon laptops; omitting a platform makes Terraform append hashes to the lock file the first time someone works from it, which then fails the CI lock check.

## providers.tf

```hcl
provider "aws" {
  region = var.aws_region

  default_tags {
    tags = merge(
      {
        Project     = var.project_name
        Environment = var.environment
        ManagedBy   = "terraform"
      },
      var.additional_tags,
    )
  }
}
```

`additional_tags` is the hook for program tags such as `map-migrated`. See `tagging.md` for the values, the validation block, and what `default_tags` silently misses.

## config/<env>/<region>.tfvars

```hcl
aws_region  = "<region>"
environment = "<env>"
```

The matching `.hcl` backend file is documented in `state-backend.md`.

## .tflint.hcl

CI runs `tflint --recursive`, so this file must exist or the run fails on a missing config.

```hcl
config {
  call_module_type = "local"
}

plugin "terraform" {
  enabled = true
  preset  = "recommended"
}

plugin "aws" {
  enabled = true
  version = "0.43.0"
  source  = "github.com/terraform-linters/tflint-ruleset-aws"
}
```

`tflint --init` must run before `tflint --recursive` to install the AWS ruleset.

## trivy.yaml

Scan only CRITICAL and HIGH. Output goes to `trivy-result.txt` so the CI step can read it and post it as a PR comment.

```yaml
severity:
  - CRITICAL
  - HIGH

format: table

output: trivy-result.txt
```

## .terraform-docs.yml

```yaml
formatter: markdown

output:
  file: README.md
  mode: inject
  template: |-
    <!-- BEGIN_TF_DOCS -->
    {{ .Content }}
    <!-- END_TF_DOCS -->

sort:
  enabled: true
  by: name

recursive:
  enabled: true
  path: modules
  include-main: true
```

With `mode: inject`, every module under `modules/` needs a `README.md` containing the `BEGIN_TF_DOCS`/`END_TF_DOCS` markers — CI runs this with `fail-on-diff: true`. If the project has no `modules/`, set `recursive.enabled: false` to avoid a startup error.

## Local dependencies (Devbox)

Run `devbox shell` to install Terraform, TFLint, terraform-docs, and Trivy at the versions the project expects. See [Devbox](https://www.jetify.com/devbox).
