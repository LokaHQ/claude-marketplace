# CI/CD — GitHub Actions

Scope: the default Loka pipeline — composite action, workflow, dependabot, and how to fix CI failures locally. Not here: the deploy role itself (see `aws-oidc-bootstrap.md`), other CI platforms (see `ci-alternatives.md`).

GitHub Actions is the scaffolded default. Generate these files unless the user asked for something else.

## Authentication

Every job that touches AWS assumes a role via OIDC — no static access keys, ever. The role ARNs are workflow-level `env` values; creating the roles is covered in `aws-oidc-bootstrap.md`.

Grant `id-token: write` at **job level**, not workflow level. A workflow-level grant lets every job — including `ci`, which never authenticates to AWS — mint an OIDC token.

## .github/actions/terraform/action.yaml

Reusable composite action. Every plan/apply job delegates to it.

```yaml
name: Terraform Action
description: Run Terraform Plan or Apply

inputs:
  action:
    description: "Terraform action to perform. Allowed values: plan, apply"
    required: true
  environment:
    description: "Account name that is being deployed. Allowed values: DEV, PROD"
    required: true
  aws_region:
    description: AWS region to deploy resources to
    required: true
  tfconfig_path:
    description: Path to the HCL file that configures the Terraform backend
    required: true
  tfvars_path:
    description: Path to the TFVARS file that contains the values for variables
    required: true
  aws_role_arn:
    description: AWS IAM Role assumed via OIDC
    required: true
  github_token:
    description: GitHub Token used to comment the plan on the PR (plan action only)
    required: false
  terraform_version:
    description: Version of Terraform to install
    required: true

runs:
  using: "composite"
  steps:
    - name: Install Terraform
      uses: hashicorp/setup-terraform@v4.0.1
      with:
        terraform_version: ${{ inputs.terraform_version }}

    - name: Configure AWS Credentials
      uses: aws-actions/configure-aws-credentials@v6.2.3
      with:
        role-to-assume: ${{ inputs.aws_role_arn }}
        role-session-name: gha-${{ github.run_id }}
        aws-region: ${{ inputs.aws_region }}

    - name: Initialize Terraform
      shell: bash
      run: terraform init -backend-config=$GITHUB_WORKSPACE/${{ inputs.tfconfig_path }}

    - name: Terraform Plan
      if: ${{ inputs.action == 'plan' }}
      shell: bash
      run: terraform plan -var-file=$GITHUB_WORKSPACE/${{ inputs.tfvars_path }} -out .planfile

    - name: Comment Terraform Plan in PR
      if: ${{ inputs.action == 'plan' && github.event_name == 'pull_request' }}
      uses: borchero/terraform-plan-comment@v3.0.0
      with:
        token: ${{ inputs.github_token }}
        planfile: .planfile
        header: "[${{ inputs.environment }} - ${{ inputs.aws_region }}] Terraform Plan"

    - name: Terraform Apply
      if: ${{ inputs.action == 'apply' }}
      shell: bash
      run: terraform apply -auto-approve -var-file=$GITHUB_WORKSPACE/${{ inputs.tfvars_path }}
```

### Plan artifact handling

Read this before changing the plan or apply steps. The apply step **re-plans**; it does not apply the `.planfile` produced by the plan job. That is deliberate, and it is a trade-off rather than a free choice:

- Plan and apply are separate jobs on separate runners, so applying the reviewed plan would mean passing the plan file between them as an artifact. Plan files store sensitive values **in cleartext** (see `terraform-safety.md#plan-artifacts-are-sensitive`), so that artifact becomes a secret in CI storage, and it also requires the apply job to re-`init` with a byte-identical Terraform version.
- The cost of re-planning is a time-of-check/time-of-use gap: infrastructure can drift between the reviewed plan and the apply.
- What closes that gap here is the **GitHub Environment protection gate** on the apply job — a human approves at apply time, seeing the plan job's output for the same commit. Keep the `environment:` block on every apply job; without it this pipeline applies unreviewed changes.

Two things that were wrong in earlier versions of this pipeline and must stay fixed:

- The plan step must **not** be gated on `github.ref != 'refs/heads/main'`. It was, while apply runs only on pushes to main — so on main the plan never ran and apply proceeded with nothing reviewed.
- `-auto-approve` is a no-op the moment a plan file is passed to `apply`. If you switch to applying a saved plan, drop the flag and the `-var-file` with it.

Locally, always use the reproducible flow instead: `plan -out` → `show` → `apply <file>`. See `terraform-safety.md#reproducible-plan-to-apply`.

## .github/workflows/main.yaml

The `ci` job runs on PRs; plan runs on PRs and on main; apply runs only on push to main behind an Environment gate. Adapt the `plan-*`/`apply-*` jobs to the environments and regions the project actually has.

```yaml
name: "Terraform"

on:
  push:
    branches:
      - main
  pull_request:

permissions: {}

env:
  TERRAFORM_VERSION: 1.15.8
  DEV_TERRAFORM_ROLE: arn:aws:iam::<dev-account-id>:role/<role-name>
  PROD_TERRAFORM_ROLE: arn:aws:iam::<prod-account-id>:role/<role-name>

jobs:
  ci:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: write
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.ref }}

      - name: Install Terraform
        uses: hashicorp/setup-terraform@v4.0.1
        with:
          terraform_version: ${{ env.TERRAFORM_VERSION }}

      - name: Setup TFLint
        uses: terraform-linters/setup-tflint@v6.2.2
        with:
          github_token: ${{ github.token }}

      - name: Terraform Init (no backend)
        run: terraform init -backend=false

      - name: Check Terraform Format
        run: terraform fmt -check -diff -recursive

      - name: Terraform Providers Lock Check
        run: |
          terraform providers lock \
            -platform=linux_amd64 \
            -platform=linux_arm64 \
            -platform=darwin_arm64 \
            -platform=darwin_amd64

          if ! git ls-files --error-unmatch .terraform.lock.hcl >/dev/null 2>&1; then
            echo ".terraform.lock.hcl is missing — add it and commit."
            exit 1
          fi

          if git diff --exit-code .terraform.lock.hcl; then
            echo "Lock file is up to date."
          else
            echo "Lock file has changed — update and commit."
            exit 1
          fi

      - name: Terraform Validate
        run: terraform validate

      - name: Terraform Docs
        uses: terraform-docs/gh-actions@v1.4.1
        with:
          config-file: .terraform-docs.yml
          fail-on-diff: true

      - name: Trivy Security Scan
        uses: aquasecurity/trivy-action@0.35.0
        with:
          scan-type: config
          output: trivy-result.txt

      - name: Process Trivy Results
        run: |
          cat trivy-result.txt
          if [ -s trivy-result.txt ]; then
            echo -e "## :warning: Vulnerabilities Found!\n<details><summary>Fix the issues below</summary>\n\n\`\`\`\n$(cat trivy-result.txt)\n\`\`\`\n</details>" > trivy-result.txt
            echo "vulnerabilities=true" >> $GITHUB_ENV
          else
            echo "vulnerabilities=false" >> $GITHUB_ENV
          fi

      - name: Comment PR with Trivy Results
        if: env.vulnerabilities == 'true'
        uses: marocchino/sticky-pull-request-comment@v2
        with:
          path: trivy-result.txt

      - name: Remove PR Comment if Clean
        if: env.vulnerabilities == 'false'
        uses: marocchino/sticky-pull-request-comment@v2
        with:
          delete: true

      - name: TFLint
        run: |
          tflint --init
          tflint --recursive

  plan-dev-us-east-1:
    name: "[DEV - us-east-1] Terraform Plan"
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
      pull-requests: write
    steps:
      - uses: actions/checkout@v4
      - name: Terraform Plan
        uses: ./.github/actions/terraform
        with:
          action: plan
          environment: DEV
          aws_region: us-east-1
          tfconfig_path: config/dev/us-east-1.hcl
          tfvars_path: config/dev/us-east-1.tfvars
          aws_role_arn: ${{ env.DEV_TERRAFORM_ROLE }}
          github_token: ${{ github.token }}
          terraform_version: ${{ env.TERRAFORM_VERSION }}

  apply-dev-us-east-1:
    needs: plan-dev-us-east-1
    name: "[DEV - us-east-1] Terraform Apply"
    runs-on: ubuntu-latest
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    environment:
      name: dev
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - name: Terraform Apply
        uses: ./.github/actions/terraform
        with:
          action: apply
          environment: DEV
          aws_region: us-east-1
          tfconfig_path: config/dev/us-east-1.hcl
          tfvars_path: config/dev/us-east-1.tfvars
          aws_role_arn: ${{ env.DEV_TERRAFORM_ROLE }}
          terraform_version: ${{ env.TERRAFORM_VERSION }}
```

`plan-prod-*` and `apply-prod-*` follow the same shape with the prod config paths and `PROD_TERRAFORM_ROLE`. Chain `apply-prod-*` on `needs: [apply-dev-us-east-1, plan-prod-us-east-1]` so prod never applies before dev has.

Every apply job needs its `environment:` block — that is the human approval gate, and it is what makes the re-plan trade-off above acceptable.

## .github/dependabot.yaml

Watch **both** ecosystems. Actions alone is not enough: the AWS provider is pinned to an exact version, so without the `terraform` ecosystem that pin quietly rots and nobody notices until an upgrade is a large one.

```yaml
version: 2
updates:
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"

  - package-ecosystem: "terraform"
    directory: "/"
    schedule:
      interval: "weekly"
```

Add a `directory` entry per module if `modules/` declares its own provider constraints.

## CI failure → local fix

| CI failure | Local fix |
|---|---|
| Format check (exit 3) | `terraform fmt -recursive` |
| Format check (exit 2) | HCL does not parse — read the diagnostic, fix by hand |
| Trivy scan | `trivy config . --severity CRITICAL,HIGH --quiet && cat trivy-result.txt` |
| terraform-docs | `terraform-docs .` — and make sure each module has a `README.md` with the marker comments |
| providers lock | `terraform providers lock -platform=linux_amd64 -platform=linux_arm64 -platform=darwin_arm64 -platform=darwin_amd64` |
| tflint | `tflint --init && tflint --recursive` |
