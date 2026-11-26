# Extraction Guide

How to read a target repo's IaC and CI/CD into the template sections, and how to
reconcile against existing docs. Code is always the source of truth.

**No-negation rule (applies to every section).** Describe each section in the
terms of the tool/stack the repo actually uses. Never enumerate, contrast with,
or state the absence of mechanisms specific to a tool the repo doesn't use —
e.g. on a CDK or plain-Terraform repo do not mention Terragrunt `run-all`,
`mock_outputs`, `dependency` blocks, or `--queue-exclude-dir`, and do not write
"there is no Terraform state backend"; on a Terragrunt/Terraform repo do not
talk about the CDK bootstrap stack. Absence of an unused tool is not a finding.

**Lead-in label format (applies to every section).** When a paragraph opens
with a bold lead-in label, put the label on its own line with NO trailing
period, then start the description on the next line (blank line between). Never
run the label and description together on one line. So write:

```
**Stage order**

The pipeline runs Synth → self-mutate → Development stage → ...
```

not `**Stage order.** The pipeline runs ...`.

**Large-repo strategy (when linear reading won't fit).** On repos too large to
read end-to-end in context (rough signal: more than ~30 Terragrunt units /
Terraform root modules / CDK stacks, or hundreds of IaC source files), fan the
deep read out to read-only subagents instead of skimming or skipping sources —
the read-the-source rule (§5) still applies in full. Split by domain
(networking, compute/platform, data, IAM/security, CI/CD, Kubernetes addons) or
by orchestration-unit group. Each subagent returns, for its slice: declared
resources, dependencies/wiring, config inputs, what the deployed entrypoints
actually do, and anything flaggable (doc drift, security deficiencies, dead
structure) — all with file paths. Read the top-level wiring yourself
(`root.hcl` / `bin/` + stack instantiation / the pipeline definition), and do
all template filling and convention enforcement yourself at synthesis —
subagents gather facts; they never write sections.

## 1. Detect the stack

| Signal | Conclusion |
|---|---|
| `cdk.json`, `bin/*.ts` instantiating `App()` | AWS CDK (TypeScript) |
| `*.tf` + `backend.tf`/`providers.tf`, no `terragrunt.hcl` | Plain Terraform |
| `root.hcl`/`terragrunt.hcl`, `accounts/`/`env/` dir tree | Terragrunt |
| `.github/workflows/*.yml` | GitHub Actions |
| `.gitlab-ci.yml` | GitLab CI |
| CDK `CodePipeline` constructs | AWS CodePipeline |
| `kubernetes/`/`k8s/` + ArgoCD `Application`/app-of-apps | GitOps (ArgoCD) → enables `⟂` GitOps sections |
| None of the IaC or CI/CD signals above match | Unsupported stack — see below |

A repo may combine these (e.g. CDK + EKS + GitHub Actions + ArgoCD). Detect all.

**No supported stack detected.** If none of the IaC signals and none of the
CI/CD signals match, do not force-fit a template. State plainly that the repo
has no IaC or CI/CD stack this skill supports, document only what is actually
readable (what the repo contains, the entrypoints it ships, any existing docs),
and stop. Never emit a template skeleton padded with `{{operator-confirm}}`
tags or empty sections for a stack that is not there.

## 2. Map IaC into sections

**CDK:** `bin/` = app entry & top-level stacks; `stacks/` = stack definitions;
`stacks/stages/` = environment/stage wiring; `lib/` = constructs. CDK Pipelines
(`pipelines.CodePipeline`) → Deployment & promotion + Dependency/bootstrap.
`ManualApprovalStep` = prod gate. IaC state model = CloudFormation-managed
state (held by the CloudFormation service, not a file/bucket the repo owns)
plus the CDK bootstrap stack (`cdk.json` qualifier, the `cdk-*` assets S3
bucket + ECR repo, and the deploy/file-publish/lookup IAM roles).
For the dependency/bootstrap section, the CDK equivalents are: stack & stage
dependency order, CDK Pipelines stage waves / `addStage` / `dependsOn`, the
self-mutating pipeline, and the bootstrap-stack prerequisite.

**Terraform:** root module `.tf` files by domain; `backend.tf` = state model
(bucket/key/region/lock table — flag a **missing lock table** as a risk);
registry vs local modules (note resources are encapsulated inside upstream
modules and not visible inline). `variable "env"` used only for naming = "no
environment isolation" (flag the shared-state risk).

**Terragrunt:** `root.hcl` `remote_state` = state model; `accounts/`/`env/` =
environment isolation model (classify explicitly: dir-per-account /
dir-per-env / workspaces / shared-state / none — flag empty/dead dirs);
`dependency` blocks + `mock_outputs` = the inter-unit dependency graph;
`generate` blocks = provider/backend injection (security-relevant); the
`accounts/*` orchestration layer vs `templates/*` root-module layer split must
be stated; `--queue-exclude-dir` in the pipeline = silently excluded units (flag).

## 3. Map CI/CD into sections

- GitHub Actions: triggers, jobs, and whether any job **deploys** or is
  validation-only. State "does CI deploy? Y/N" explicitly.
- GitLab CI: stages/jobs from `.gitlab-ci.yml` plus any `include`d templates or
  child pipelines; `rules`/`only` triggers; `environment` targets; manual jobs
  (`when: manual`) as approval gates; apply-on-merge behavior. Same explicit
  "does CI deploy? Y/N" statement.
- CodePipeline (CDK): stages, sources, approval steps, self-mutation,
  post-steps (e.g. EKS bootstrap). Note if the pipeline is itself defined in
  this repo (self-hosted IaC) and the bootstrap paradox that creates.

## 4. Declared vs runtime-managed

Distinguish resources **declared in IaC** from those **runtime-managed**
(GitOps/ArgoCD-reconciled, CRD-provisioned e.g. ACK RDS, autoscaled Karpenter
nodes, account-factory-vended accounts, externally-owned ECR). The latter are
invisible to static IaC reading — list them under the runtime-managed section
and say where they actually come from.

## 5. Ingest & reconcile existing docs (do not regenerate blindly)

Look for `README.md`, `TFDOCS.md`/terraform-docs output, `pipeline.md`, addon
`README`s, and `*.drawio*`/`*.png` diagrams. Use them as input, but treat code
as authoritative. For every disagreement (stale commands, version drift,
unbacked claims, decommissioned items still documented, structure renamed),
record it in the deliverable's "Doc reconciliation / known drift" section with
the authoritative source cited. This reconciliation is the skill's core value.

**A doc claim the code contradicts is drift — boilerplate included.** A
generated or boilerplate README line is not exempt: if the code contradicts it,
it is a finding. Example: a README saying the project "deploys to your default
AWS account/region" while `src/main.ts` (or the stack's `env`) pins a specific
account/region is drift, and goes in the reconciliation section. Apply this
identically across deliverables — the handover and the runbook must not reach
opposite verdicts on the same claim.

**Exclude this skill's own prior outputs from reconciliation.** On a re-run the
`docs/` directory may already hold this skill's previous deliverables
(`docs/{repo}-infra-handover.md`, `docs/{repo}-runbook.md`). Those are this
skill's own output, not independent in-repo documentation — ignore them when
ingesting docs, and never reconcile against them or count a disagreement with
them as drift. Reconciling a freshly regenerated document against its own prior
version produces meaningless drift. The fresh run rebuilds them from code.

**Any existing doc is corroboration, never a substitute for the source it
describes.** This applies to every doc type above — a `README` narrating handler
behavior, a `pipeline.md` describing deploy stages, a TFDOCS table listing module
inputs, an architecture diagram showing a request path. In each case still open
the thing it describes (the Lambda handler / container `CMD` target / service
`main` the IaC deploys, the pipeline definition, the module source, the wiring in
code) and read it; do not paraphrase the doc in its place. The hazard is specific
and asymmetric: a present doc tempts you to skip the source, and that silently
drops both the runtime detail and the obvious blockers a doc will never contain —
a handler that won't import, an auth/signature check that is defined but never
called, an escalation path hard-coded in code, a pipeline stage the prose omits.
Read the source **whether or not** a doc describes it; existing docs only add the
reconciliation pass on top of that reading, they do not replace it.

## 6. SME-field rule (Runbook)

Operator knowledge the repo cannot encode — contacts/on-call, real account
IDs/SSO URLs/SAML ARNs (when placeholders), cadences/windows, sanctioned
procedures (rollback, force-unlock, partial-apply recovery), external systems
not in the repo, and doc-reconciliation decisions — is tagged inline as
`{{operator-confirm: <specific question>}}`. Never invent these. They form the
bounded checklist for the Damjan + DevOps review.

When content is an operator concern or otherwise outside what the repo can
encode, express it _only_ as `{{operator-confirm: <question>}}`. Never defer in
prose — do not write "this is out of scope here and is an operator question",
"left to the operator", or similar. Convert any such deferral into the tagged
question form so it lands on the review checklist.
