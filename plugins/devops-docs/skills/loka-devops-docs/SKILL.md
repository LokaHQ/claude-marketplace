---
name: loka-devops-docs
description: "Use whenever the user asks to 'document this infra', 'generate infrastructure handover doc', 'write the runbook', 'DevOps documentation for this repo', or mentions documenting Terraform, CDK, Terragrunt, CI/CD, CodePipeline, GitHub Actions, or GitLab CI for a repository, even if they do not say the word 'documentation'."
metadata:
  version: "1.0.0"
---

# Loka DevOps Documentation Generator

Generate standardized DevOps documentation for an existing repository from
reusable templates. This skill inspects a target repo's Infrastructure-as-Code
and CI/CD and produces **Markdown** (the format Google Docs imports natively and
that is diff-reviewable in a pull request). It does not just describe the repo —
it reconciles its findings against existing in-repo docs and flags drift.

At a high level:

- detect the IaC tool(s) and CI/CD system(s) in the target repo
- gather context by static reading (optional opt-in synth/plan)
- ingest existing in-repo docs/diagrams; treat code as the source of truth
- fill the chosen template, collapsing unused conditional sections explicitly
- emit the Markdown deliverable and report inferred vs. extracted vs. SME-pending

## What this skill produces

Two independent deliverables (generate either or both on request):

1. **Infra & Architecture Handover** — what the IaC provisions and how it is
   wired. Template: `references/infra-handover-template.md` (18-section
   skeleton).
2. **Operational Runbook** — how the system is deployed and operated.
   Template: `references/runbook-template.md` (14-section skeleton).

Each is emitted as a single Markdown file written into the target repo's
`docs/` directory (create `docs/` if it does not exist). Default output paths:
`docs/{repo_name}-infra-handover.md` and `docs/{repo_name}-runbook.md`. If the
file already exists from a previous run, overwrite it in place — the git diff is
the review mechanism. Never write a second copy or a timestamped variant.

## Inputs expected

- A target repo path (defaults to the current working directory).
- Which deliverable(s) to generate (ask if unspecified).
- Optional: explicit opt-in to run read-only synth/plan.

## Analysis model

**Default — static reading only.** Parse `.tf`/`.hcl`, Terragrunt config
(`root.hcl`, `account.hcl`, `terragrunt.hcl`, `dependency`/`generate` blocks),
CDK TypeScript (`bin/`, `stacks/`, `lib/`), CI/CD config (GitHub Actions YAML,
CodePipeline CDK constructs, `.gitlab-ci.yml` and its `include`s), the
application entrypoints the IaC deploys (the
Lambda handlers, container `CMD` targets, or service `main`s the stack points
at), and existing in-repo docs. No credentials, no commands, no side effects.

**Optional opt-in — read-only synth/plan.** Only when the user explicitly asks
and tooling is present, run `cdk synth` / `terraform plan -no-color` /
`terragrunt plan -no-color`. Before doing so, WARN the user that this **may
require credentials, may read or lock remote state, and runs project code**. For
Terraform/Terragrunt operational safety, defer to the `loka-terraform` skill —
do not restate its rules here.

## Workflow

1. Detect IaC tool(s) and CI/CD system(s) in the target repo.
2. Confirm which deliverable(s) to generate.
3. Read `references/extraction-guide.md` for how to map the detected stack into
   template sections.
4. Gather context per the analysis model above.
5. Ingest existing in-repo docs/diagrams. Code is the source of truth; record
   every disagreement in the deliverable's "Doc reconciliation / known drift"
   section.
6. Load the chosen `references/*-template.md` and fill it. Apply the conditional
   and SME rules below.
7. Write the Markdown deliverable to the target repo's `docs/` directory (see
   output paths above; create `docs/` if absent). Summarize what was extracted
   from code, what was inferred, and what was left for SME confirmation.
8. Run the self-check below on every emitted file; fix and re-run until clean.

## Conventions (apply to both templates)

- **Shared skeleton:** Metadata → Overview → body → References, so deliverables
  are structurally consistent.
- **`⟂` conditional sections — omit and renumber:** each `⟂` section has a
  gating question. If the repo uses the capability, fill the section. **If
  not, OMIT the entire section — no heading, no body, no "not applicable"
  line, no placeholder.** A genuinely significant absence (e.g. no
  observability infra, no state locking) is still reported, but as normal
  content in an always-present section ("Assumptions, limitations & known
  gaps", or Incident response in the runbook) — never as a stub section.
  Never fabricate. After deciding which sections apply, **renumber all emitted
  sections from scratch starting at 1** — do not carry the template's
  reference numbers forward; the output's numbering will not match the
  template's, and that is expected. Never leave numbering gaps.
- **Output hygiene:** the template files contain authoring guidance (the
  italic `_..._` lines, the gating instructions, and the `⟂` marker in
  headings). This is guidance FOR you, not document content. The emitted
  deliverable must contain none of it: replace every italic guidance line with
  real content, strip the `⟂` marker from any heading you keep, and never copy
  template instructions into the output.
- **No-negation:** absence of an unused tool is not a finding. Canonical rule
  and examples: the preamble of `references/extraction-guide.md`.
- **Honest gap/drift callouts (core behavior, not optional):** flag
  placeholder-vs-real identifiers, stale docs, version drift, dead/empty
  structure, over-broad IAM/SG, public endpoints, circular dependencies. The
  three rules below govern where each kind of finding is recorded.
- **Drift consolidation:** every deliverable includes a guaranteed **"Doc
  reconciliation / known drift"** section recording where code disagrees with
  existing in-repo docs. Consolidate every drift/reconciliation finding in that
  section alone — do not emit inline `Drift note:` callouts in other sections. A
  section may cite the reconciliation section, but the finding itself lives only
  there. When there is no drift, emit exactly the single no-drift line the
  template specifies and nothing more.
- **Security-finding placement:** record flagged security exposures (over-broad
  IAM/SG, `Principal:"*"`, public endpoints) only in "Assumptions, limitations
  & known gaps" — never as inline `⚠` callouts in other sections.
- **No posture affirmations:** check best practices, but record only actual
  deficiencies or non-best-practice configurations (e.g. missing encryption,
  over-broad IAM); never state that a check passed or that posture is sound
  (e.g. "no `Principal:"*"` found", "all public access blocked", "no public
  endpoints") — absence of a problem is not a finding.
- **Bounded SME fields (Runbook):** content not derivable from the repo is
  tagged inline as `{{operator-confirm: <question>}}` and never invented or
  deferred in prose. Canonical rule: `references/extraction-guide.md` §6.

## Self-check (run on every emitted deliverable)

These greps mechanically enforce the conventions above. Run each against the
emitted file; fix every defect and re-run until clean.

- `grep -n '⟂' <file>` — leaked template marker. Must be empty.
- `grep -n 'Drift note:' <file>` — inline drift callout; the finding belongs in
  "Doc reconciliation / known drift". Must be empty.
- `grep -n '⚠' <file>` — inline security callout; the finding belongs in
  "Assumptions, limitations & known gaps". Must be empty.
- `grep -n '{{' <file> | grep -v '{{operator-confirm: '` — every remaining
  match must be a verbatim quote of the target repo's own content. Any of our
  template fields (`{{project_name}}`, `{{list}}`, …) or a bare
  `{{operator-confirm}}` without a question is a defect.
- `grep -n '^_' <file> | grep -v 'No drift found'` — authoring guidance copied
  into output, or a "Not applicable" stub for a section that should be omitted.
  Must be empty: the no-drift line is the only permitted italic-only line.
- `grep -nE '^##+ ' <file>` — read the listed headings: top-level sections must
  be numbered 1..N with no gaps, subsection letters matching their parent.

## When NOT to use this skill

- SOW / proposal documents
- Terraform/Terragrunt operational safety (plan/apply discipline) →
  `loka-terraform`
- Architecture diagrams

This skill documents an existing repo. It does not author infrastructure or run
deployments.

## References

- `references/extraction-guide.md` — how to read each IaC/CI-CD stack into
  sections, and how to ingest/reconcile existing docs.
- `references/infra-handover-template.md` — the Infra & Architecture Handover
  template.
- `references/runbook-template.md` — the Operational Runbook template.
