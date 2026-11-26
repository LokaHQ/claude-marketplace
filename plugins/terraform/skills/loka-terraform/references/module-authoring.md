# Module authoring

Scope: deciding whether a module is warranted, its boundaries, its file layout, its input/output contract, pinning external sources, and changing a module that already has callers. Not here: the root project layout (see `project-layout.md`).

## When to create a module

A module should represent **a meaningful piece of infrastructure**, not a wrapper around a single resource.

Create one when the group of resources:

- Represents a reusable concept — "web service", "database cluster", "network stack" — rather than a single object
- Has multiple resources working together as a unit
- Needs to be reused across environments or projects
- Has non-trivial configuration or logic

### Do not wrap one resource

Avoid `module "s3_bucket"` or `module "iam_role"`. They add indirection with no benefit. Put standalone simple resources directly in root `main.tf`, or fold them into a module that owns the whole concept.

| Module | What it owns |
|---|---|
| `modules/network` | VPC, subnets, route tables, IGW |
| `modules/app_service` | compute (ECS/Lambda), IAM roles, CloudWatch logging |
| `modules/database` | RDS/DynamoDB, backups, security group, parameter group |
| `modules/user_upload_service` | S3 bucket + IAM role + Lambda + bucket policies |

Instead of `module "s3_bucket"` + `module "iam_role"` + `module "lambda"`, write one `module "user_upload_service"` that owns all of it internally.

If the resources are simple, scoped to this project only, and not reused, they belong in root `main.tf`. A module that will never be called twice is ceremony.

## Module boundaries

**Keep the tree flat. The root module composes.** `modules/` holds siblings — `network`, `database`, `app_service` — and root `main.tf` wires them together. Nested `modules/` inside a module is legitimate *only* for internal decomposition of a single shared or published module, never as a project-level hierarchy. A module calling a module calling a module makes the dependency graph unreadable and the blast radius of a change impossible to eyeball.

**Pass dependencies in; do not discover them.** A module receives the IDs, ARNs, and names it needs as variables. It does not look up unrelated infrastructure with `data` sources and it does not create dependencies that belong to another module.

```hcl
# Good — root owns the wiring, the dependency is explicit and testable
module "app_service" {
  source = "./modules/app_service"

  vpc_id             = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
  database_endpoint  = module.database.endpoint
}
```

```hcl
# Bad — module reaches out and finds its own dependencies
data "aws_vpc" "main" {
  tags = { Name = "main" } # implicit coupling to a tag someone can change
}
```

Discovery hides coupling from the graph, breaks in a fresh environment where the target does not exist yet, and makes the module untestable in isolation. Reserve `data` lookups for genuinely external, pre-existing infrastructure the project does not manage — and then take the lookup at root and pass the result in.

## File checklist

HashiCorp's standard module structure:

```
modules/user_upload_service/
├── main.tf        # primary entrypoint — resource definitions
├── variables.tf   # typed, described inputs
├── outputs.tf     # exposed attributes
├── versions.tf    # required_version + required_providers
├── README.md      # terraform-docs injects into this
└── examples/      # at least one runnable example
```

- `main.tf`, `variables.tf`, and `outputs.tf` are the recommended minimum **even when empty**.
- `README.md` is not optional here. `.terraform-docs.yml` runs with `mode: inject` and `recursive.path: modules`, and CI runs it with `fail-on-diff: true` — a module without a README with `BEGIN_TF_DOCS`/`END_TF_DOCS` markers fails the build.
- `examples/` must `terraform plan` cleanly. An example that no longer plans is a module whose interface has silently broken.
- `versions.tf` is a widely-used convention, not part of HashiCorp's published structure. What is required is that the `terraform { required_version, required_providers }` block exists somewhere in the module.
- `LICENSE` matters only for publicly published modules.

Scaffold:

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

```hcl
# variables.tf
variable "environment" {
  description = "Deployment environment."
  type        = string
  nullable    = false

  validation {
    condition     = contains(["dev", "stage", "prod"], var.environment)
    error_message = "environment must be one of: dev, stage, prod. Got \"${var.environment}\"."
  }
}

variable "project_name" {
  description = "Project name used for resource naming."
  type        = string
  nullable    = false
}
```

```hcl
# outputs.tf — expose stable attributes, ARN and id at minimum
output "arn" {
  description = "ARN of the upload bucket."
  value       = aws_s3_bucket.uploads.arn
}

output "bucket_name" {
  description = "Name of the upload bucket."
  value       = aws_s3_bucket.uploads.id
}
```

```hcl
# root main.tf
module "user_upload_service" {
  source = "./modules/user_upload_service"

  environment  = var.environment
  project_name = var.project_name
}
```

```hcl
# root outputs.tf
output "upload_bucket_arn" {
  description = "ARN of the upload S3 bucket."
  value       = module.user_upload_service.arn
}
```

## Interface contract

The module's variables and outputs are its public API. Callers depend on them, so they need to be deliberate.

**Every input and output carries a `description`.** No exceptions — terraform-docs renders them, and an undescribed variable is an undocumented API.

**Inputs use explicit types.** `type = string` at minimum; `object({...})` for structured input rather than an untyped `map(any)` that fails deep inside a resource.

**`nullable = false` where null is invalid**, which is most of the time. The default is `true`, and a null slipping into a required field produces a confusing downstream error rather than a clear one at the boundary.

**Default only what is genuinely optional.** A variable with no `default` is required, and that is the right choice for anything the caller must decide — environment, VPC ID, instance size for a production database. Give a default when there is a safe, conventional value that most callers should not have to think about (retention days, a log level, an optional feature flag defaulting to off). Never default something whose wrong value is expensive or unsafe: account IDs, CIDR ranges, deletion protection, or anything that silently widens access. A default is a decision you are making on the caller's behalf.

**`validation` blocks for domain constraints** — allowed values, name lengths, CIDR shapes, ID prefixes. Fail at plan time with a sentence the caller can act on. Since Terraform 1.9 conditions and messages can reference other variables and resources, not just the variable being validated.

**Expose only what callers need.** Every output is a promise. Re-exporting an entire resource object means any attribute change becomes your breaking change.

**`sensitive = true` on secret outputs and variables.** It keeps them out of CLI output — but they are still stored in state, and `terraform output -json`/`-raw` prints them in plain text.

**`ephemeral = true`** keeps a value out of state *and* plan files. Terraform >= 1.10. It cannot be used on root-module outputs — child modules only — and the value must come from an ephemeral context. Check support before using it: OpenTofu's equivalence has not been verified here, so on an OpenTofu project confirm the feature exists in that version rather than assuming parity with Terraform.

```hcl
variable "db_password" {
  description = "Database master password. Supplied at runtime; never persisted."
  type        = string
  ephemeral   = true
  sensitive   = true
}
```

## Pinning external modules

An unpinned module source is a supply-chain hole: whoever controls that repo controls what runs in your account, and a `plan` you reviewed yesterday can produce different resources today.

Registry — the **only** source type that accepts `version`:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "6.0.1"
}
```

Git with a tag:

```hcl
module "network" {
  source = "git::https://github.com/your-org/terraform-modules.git//modules/network?ref=v1.2.3"
}
```

Git with a commit SHA — use the **full 40 characters**:

```hcl
module "storage" {
  source = "git::https://example.com/storage.git?ref=51d462976d84fdea54b47d80dcabbf680badcdb8"
}
```

- Never leave `?ref=` off, and never point it at a moving branch like `main`.
- A tag is **not** immutable — anyone with push access can move it. For anything security-relevant, pin the SHA.
- Abbreviated SHAs are not documented as supported. Use the full hash.
- Do not combine `depth` (shallow clone) with a SHA `ref`; a shallow clone fetches only tip commits.
- `//subdir` selects a subdirectory and composes with `?ref=`.
- Prefer exact versions over ranges for third-party modules, matching the exact provider pin, and let Dependabot or Renovate drive the bumps.

## Changing an existing module

Before editing, find the callers — `grep -rn "modules/<name>" --include=*.tf` — and treat the variable and output surface as a contract.

- **Additive changes are safe**: new optional variables with defaults, new outputs.
- **Removing or renaming a variable or output is breaking.** So is narrowing a type, adding `nullable = false` to an existing variable, or tightening a `validation` on values already in use.
- To retire an input, add the replacement first, migrate callers, then remove the old one in a separate change.
- Re-run `terraform-docs` so `README.md` matches, and re-plan `examples/`.
- For a versioned/shared module, bump the tag and update callers deliberately. Callers pinned to the old tag keep working, which is the point.
