# Infra & Architecture Handover — {{project_name}}

## 1. Metadata

| Field | Value |
|---|---|
| Project | {{project_name}} |
| Repository | {{git_remote}} |
| Environments / accounts | {{list}} |
| Region(s) | {{list}} |
| Doc version | 0.1 |
| Date | {{YYYY-MM-DD}} |

## 2. System overview

_What the system is and its purpose. 1–3 paragraphs._

## 3. Architecture overview

### 3a. Control-plane / deploy flow

_How changes get from source to deployed infrastructure._

### 3b. ⟂ Runtime request flow

_Gating: include only if the repo provisions an identifiable request path. If
so, describe client → edge → service → data flow, and embed/link
`{{existing_diagram_or_placeholder}}`._

## 4. Environments, accounts & governance

_Region/account list. **Environment isolation model:** classify explicitly
(Terragrunt dir-per-account / dir-per-env / TF workspaces / CDK stages /
Kustomize overlays / none) and flag risks (e.g. shared state, dead/empty env
dirs). Per-environment differences._

### 4a. Org governance & cross-account trust

_OUs / account-factory / Control Tower / IAM Identity Center; delegated admins.
**Is there an SCP layer? If not, state what enforces guardrails.** Cross-account
trust matrix (who can assume what, where)._

## 5. Infrastructure as Code

_Layout, including the **orchestration-layer vs root-module-layer split** (which
layer declares resources). Modules table: name, source, version, local vs
registry — note resources encapsulated inside upstream modules. Tooling &
versions (flag any version drift across sources). **IaC state model:** the
state model of the IaC tool this repo uses — Terraform/Terragrunt backend &
locking, or CloudFormation-managed state + the CDK bootstrap stack.
Generated files / provider injection (`generate` blocks). Config inputs. Flag
dead/empty structure._

## 6. Deployment & promotion model

_CI vs CD; pipeline structure (note if the pipeline is itself defined in this
repo); promotion gates/approvals; manual vs automated paths._

## 7. Dependency & bootstrap ordering

_Describe the dependency/ordering model in the terms of the IaC tool this repo
actually uses — apply only the matching bullet below._
_• Terragrunt: inter-unit `dependency` blocks + `mock_outputs`, `run-all`
order, explicitly-excluded units (`--queue-exclude-dir`) and why._
_• CDK: stack/stage dependency order, CDK Pipelines stage waves /
`addStage`/`dependsOn`, the self-mutating pipeline, bootstrap-stack
prerequisite._
_• Plain Terraform: intra-module/resource ordering; multiple root modules &
their apply order if any._
_All: known circular dependencies and how they're broken; out-of-band
bootstrap (state/backend creation, exec/cross-account roles, manual SAML, etc.)._

## 8. ⟂ GitOps / continuous reconciliation

_Gating: include only if the repo uses GitOps (ArgoCD/Flux). If so: app-of-apps
structure, sync/prune/self-heal policies, what is continuously reconciled._

## 9. AWS resource inventory

_Declared resources by domain (networking, compute, registry, data, IAM, DNS,
observability). Note resources are module-encapsulated where applicable._

## 10. ⟂ Kubernetes / platform addons

_Gating: include only if the repo has Kubernetes. If so: addon ↔ namespace ↔
IAM role ↔ config path mapping._

## 11. ⟂ Runtime-managed / out-of-band resources

_Gating: include only if there are resources not declared in this repo's IaC.
If so: GitOps-reconciled, CRD-provisioned, autoscaled, account-factory-vended,
externally-owned resources — and where they actually come from._

## 12. Networking & connectivity

_VPC/subnet/CIDR layout, ingress/egress, DNS, certificates, cross-account
connectivity._

## 13. Security & access

_IAM / IRSA / Pod Identity, secrets management, auth/SSO, code ownership.
Describe the posture here; record any security deficiencies you find as
findings in "Assumptions, limitations & known gaps" — not as inline callouts
here._

## 14. Configuration & secrets

_Context/params, per-stack/per-account inputs, secret/parameter stores._

## 15. External dependencies & integrations

_Third-party services, managed services, cross-repo coupling._

## 16. Assumptions, limitations & known gaps

_What was inferred, what is uncertain, what is missing._

## 17. Doc reconciliation / known drift

_Where code disagrees with existing in-repo docs (README/TFDOCS/pipeline.md/
addon READMEs/diagrams): each contradiction or staleness, with the authoritative
source cited. If none found, output exactly `_No drift found: in-repo docs
consistent with code._` and nothing more — do not summarize what existing docs
cover or note that this deliverable adds content they lack._

## 18. References

_Repo, existing docs, diagrams, key file paths._
