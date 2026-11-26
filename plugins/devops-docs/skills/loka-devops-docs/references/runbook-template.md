# Operational Runbook — {{project_name}}

## 1. Metadata

| Field | Value |
|---|---|
| Project | {{project_name}} |
| Repository | {{git_remote}} |
| Environments / accounts | {{list}} |
| Doc version | 0.1 |
| Date | {{YYYY-MM-DD}} |
| Runbook owner | {{operator-confirm: who owns this runbook}} |
| On-call / escalation | {{operator-confirm: on-call rotation + paging}} |

## 2. Overview & scope

_What this runbook covers, audience, and explicitly what it does NOT cover._

## 3. Access & prerequisites

_Required tooling + versions, credentials/roles, how to authenticate
(assume-role / SSO / aws-vault), local setup._

## 4. Delivery model

_List every delivery path (CI / pipeline / manual / GitOps). State explicitly
**"does CI deploy? Y/N"**. **Mark which path is PRIMARY per artifact type**
(e.g. CDK vs Kubernetes)._

### 4a. ⟂ Promotion & approvals

_Gating: include only if there is environment promotion or an approval gate;
if there is none, note "no promotion; single gate is the merge/MR review"
inline in §4 instead. If included, describe the promotion path and approvers._

### 4b. Deploy procedure

_The actual commands, per environment/account/artifact type._

### 4c. ⟂ Manual deploy

_Gating: include for any CLI-driven IaC (Terraform/Terragrunt/CDK) —
recommended whenever a manual path exists; omit only if there is genuinely no
manual path. Give exact commands. For Terraform/Terragrunt safety,
cross-reference the `loka-terraform` skill — do not restate its rules._

### 4d. Rollback

_For declarative IaC, frame as revert-and-reconverge / targeted apply / state-
version recovery — NOT deploy-artifact rollback. `{{operator-confirm}}` the
sanctioned procedure where not derivable._

## 5. ⟂ Bootstrap / first-time setup

_Gating: include only if first deploy requires out-of-band steps. If so,
REQUIRED sub-fields:_
- **Execution order:** _ordered steps_
- **Out-of-band prerequisites:** _state bucket, exec roles, manual SAML, secrets_
- **Circular-dependency breakers:** _any hard-coded values breaking a cycle_

## 6. ⟂ GitOps operations

_Gating: include only if the repo uses ArgoCD/Flux. If so: reconciliation
model, force-sync / pause / drift handling, any operational conventions (e.g.
ALB ingress group.order)._

## 7. Configuration & secrets changes

_How to safely change variables/secrets/params and apply them._

## 8. Routine operational tasks

_Scaling, restarts, secret rotation, DB ops, cert renewal — task → steps.
`{{operator-confirm}}` where not derivable._

## 9. ⟂ Monitoring & alerts

_Gating: include only if observability infra is defined in the repo. If not,
add a `{{operator-confirm: external dashboards/alerting, SLIs, alert routing}}`
line under Incident response instead. If included: where dashboards/logs/alarms
live and key signals._

## 10. Incident response

_Triage entrypoint, escalation path, common failure modes → remediation. Most
of this is `{{operator-confirm}}` — mark it; include only repo-derivable
failure modes concretely._

## 11. Maintenance

_Backups, patching/upgrade cadence, rotation, cost checks.
`{{operator-confirm}}` cadences/windows._

## 12. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| {{...}} | {{...}} | {{...}} |

_Mix repo-derivable entries with `{{operator-confirm}}` ones._

## 13. Doc reconciliation / known drift

_Where code disagrees with existing in-repo docs (README/pipeline.md/etc.):
each contradiction or staleness, authoritative source cited. If none, output
exactly `_No drift found: in-repo docs consistent with code._` and nothing more
— do not summarize what existing docs cover or note that this deliverable adds
content they lack._

## 14. References & contacts

_Pipeline/workflow links, dashboards, on-call/owners
({{operator-confirm}} the human/contact items)._
