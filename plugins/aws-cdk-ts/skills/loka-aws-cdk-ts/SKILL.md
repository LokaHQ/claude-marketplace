---
name: loka-aws-cdk-ts
description: "Author, deploy, and troubleshoot AWS CDK v2 TypeScript projects using Loka's aws-cdk-claude-code-template conventions while verifying APIs against the official CDK docs. Use when bootstrapping a new CDK repo from the Loka template, retrofitting an existing CDK TypeScript repo to Loka standards, adding CI/lint/fmt/synth/test wiring, setting up a CDK Pipelines stack, writing or reviewing CDK constructs and stacks, importing existing resources, refactoring without resource replacement, debugging cdk synth/deploy/diff/drift/bootstrap failures, resolving drift, wiring cdk-nag, or migrating from CDK v1 to v2."
---

# AWS CDK with TypeScript — Loka edition

## Overview

This skill helps the agent work on AWS CDK v2 projects in TypeScript the way
Loka's devops team expects them to look and behave.

Use it for three jobs:

- `bootstrap`: create a new CDK TypeScript repo from the Loka template layout
  and shape it for one of two patterns — `poc` or `scaled` (see below)
- `retrofit`: audit and upgrade an existing CDK TypeScript repo so it matches
  the template's tooling, CI, testing, and project conventions
- `feature work`: write or review CDK constructs, stacks, and pipelines inside
  an existing CDK repo, including import/migrate/refactor flows

Two project patterns:

- **`poc`** — single-domain, single-account, single-environment. The Loka
  `aws-cdk-claude-code-template` repo ships in this shape. Use for spikes, demos, and
  small projects. See [`references/template-blueprint.md`](references/template-blueprint.md).
- **`scaled`** — multi-domain or multi-account. Foundation + shared-resources +
  global + apps + CDK Pipelines with a Stage per environment, driven by typed
  config. Use for production-bound projects, multi-region apps, or repos that
  own foundational infra. See
  [`references/scaled-blueprint.md`](references/scaled-blueprint.md).

The pattern is chosen **at bootstrap time** and shapes the entire repo. There
is no automated migration from `poc` to `scaled` — when in doubt, default to
`poc`.

Two sources of truth:

- Loka's `aws-cdk-claude-code-template`, described file by file in
  [`references/template-blueprint.md`](references/template-blueprint.md), defines
  Loka's preferred repo shape, tooling, CI gates, and conventions.
- AWS CDK docs remain the source of truth for construct APIs, props, feature
  flags, and CLI semantics.

If the template and AWS docs disagree on API details, trust AWS docs. If the
choice is house style (scripts, file layout, formatter rules, tags), trust
the template.

**When NOT to use:** raw CloudFormation YAML/JSON, SAM, Terraform/Pulumi,
non-CDK CI/CD, Python CDK projects, generic JavaScript projects that import
`aws-cdk-lib` only as a transitive dependency.

## Critical warnings

Six failure modes destroy data, wedge stacks, or block CI. Recognize
before acting; full detail in `references/critical-warnings.md`.

- **Deadly embrace** — removing a cross-stack reference deadlocks
  deployment. Two-deploy fix.
  [→](references/critical-warnings.md#1-deadly-embrace-cross-stack-reference-deadlock)
- **Construct ID changes cause replacement** — `cdk diff` before every
  deploy; `[-]` on stateful resources = data loss.
  [→](references/critical-warnings.md#2-construct-id-changes-cause-replacement)
- **UPDATE_ROLLBACK_FAILED** — `cdk rollback $STACK` (or `--orphan
  <LogicalId>` if a resource was deleted out-of-band).
  [→](references/critical-warnings.md#3-update_rollback_failed--stack-wedged)
- **Non-empty S3 buckets persist after destroy** —
  `removalPolicy: DESTROY` + `autoDeleteObjects: true`.
  [→](references/critical-warnings.md#4-non-empty-s3-bucket-persists-after-destroy)
- **Loka FIXME placeholders fail CI** — scrub after bootstrap.
  [→](references/critical-warnings.md#5-loka-fixme-placeholders-block-ci)
- **`CDKToolkit` stack deletion** — breaks every deploy in that
  account/region. Enable termination protection.
  [→](references/critical-warnings.md#6-cdk-bootstrap-stack-deletion)

## Quick start

1. Determine whether the task is `bootstrap`, `retrofit`, or `feature work`.
2. For `bootstrap`, decide pattern: `poc` or `scaled` (see "Bootstrap path"
   below). Load only the references that matter for the task (file index
   in "Resources" at the bottom).
3. If scaffolding is requested, start from the template (see Step 2 below)
   and reshape according to the chosen pattern.
4. If writing or modifying infrastructure code, fetch the specific AWS CDK
   module/class docs before coding.

## Common workflows

| Task                       | Command                                                                  | Reference                                          |
| -------------------------- | ------------------------------------------------------------------------ | -------------------------------------------------- |
| Bootstrap a `poc` repo     | start from the template layout, `yarn install`, replace `FIXME`                      | `references/template-blueprint.md`                 |
| Bootstrap a `scaled` repo  | start from template, reshape into multi-folder tree, add typed config    | `references/scaled-blueprint.md`                   |
| Bootstrap an AWS env       | `cdk bootstrap aws://$ACCOUNT/$REGION`                                   | `references/critical-warnings.md`                  |
| Synth                      | `yarn synth` (template) or `npx cdk synth --strict`                      | `references/compliance-and-drift.md`               |
| Diff before deploy         | `yarn diff` then read `[-]` and "requires replacement" markers           | `references/critical-warnings.md`                  |
| Deploy                     | `yarn deploy` or `npx cdk deploy $STACK_ID`                              | `references/troubleshooting.md`                    |
| Detect drift               | `npx cdk drift $STACK` (use `--fail` in CI)                              | `references/compliance-and-drift.md`               |
| Wire cdk-nag               | `Aspects.of(app).add(new AwsSolutionsChecks())`                          | `references/compliance-and-drift.md`               |
| Adopt an existing resource | `cdk import $STACK` or `cdk deploy --import-existing-resources`          | `references/construct-patterns.md`                 |
| Rename or move a construct | `cdk refactor --unstable=refactor` (no property changes in same deploy)  | `references/construct-patterns.md`                 |
| Update snapshots           | `yarn test:fix`                                                          | `references/patterns.md`                           |
| Lint and format            | `yarn lint && yarn fmt`                                                  | `references/patterns.md`                           |
| Verify FIXMEs gone         | `git grep FIXME -- src/ test/ .github/ package.json`                     | `references/critical-warnings.md`                  |

## Workflow

### Bootstrap path

> **Before scaffolding, ask the user for `Project`, `Team`, and
> `GitRepository`.** These three values become tags, stack IDs, and the
> CodeConnections (formerly CodeStar) source connection — wrong values
> break cost attribution and deploys. Never invent them. Full input list
> in Step 1 below.

#### Step 0: Choose a pattern

Decide between `poc` and `scaled` before cloning. The pattern shapes the
entire repo and cannot be auto-migrated.

Pick `scaled` if **any** of these are true:

- multi-account deployment (workload accounts + shared-services account)
- multi-region deployment
- multiple business domains in one repo
- needs us-east-1 split for global resources (CloudFront, Route53, ACM,
  WAF for CloudFront)
- production-bound from day one
- owns its own foundational infrastructure (VPC, base IAM, KMS)

Otherwise pick `poc`. When in doubt, default to `poc` — a small project
that grows into a `scaled` shape later is cheaper than a `scaled` skeleton
that never gets filled in.

If the user hasn't specified, ask before proceeding. Don't assume.

#### Step 1: Gather required inputs — ASK, don't assume

These values become tags, file names, and stack identifiers. The agent
MUST ask the user for them before cloning. Never invent values like
`"Biometrics"`, `"Platform"`, or `"loka/example-project"` — those are
illustrative examples in this skill, not defaults.

**Always required (both patterns):**

- `Project` — short PascalCase project name (drives the `Project` tag,
  stack IDs, pipeline name)
- `Team` — owning team name (drives the `Team` tag)
- `GitRepository` — `<owner>/<repo>` slug (drives the `GitRepository`
  tag and the CodeConnections source connection)

**Additionally for `scaled`:**

- AWS account ID per environment (`dev`, `staging`, `prod` at minimum)
- Workload region (e.g., `us-east-2`)
- Whether global resources are used (CloudFront / Route53 / ACM / WAF) —
  if yes, the us-east-1 account ID for the global stack
- CodeConnections (formerly CodeStar) connection ARN (or "create one
  later" if not yet provisioned — in which case leave a clearly-labelled
  placeholder, never `FIXME`). New ARNs use the `codeconnections` prefix
  (`arn:aws:codeconnections:...`); legacy `codestar-connections` ARNs
  still work.
- DNS zone name(s) if the project owns a Route53 zone

**Additionally for either pattern when persistent data is present:**

- Whether `data-stack.ts` / `<app>-data.stack.ts` is needed (yes if RDS,
  DynamoDB, S3, ElastiCache, KMS, Secrets Manager, EFS, OpenSearch are
  involved — see
  [`patterns.md` → Stateful vs stateless split](references/patterns.md#stateful-vs-stateless-split))

Use the `AskUserQuestion` tool (or ask in plain text) to collect these
upfront. Don't proceed with placeholders for `Project`, `Team`, or
`GitRepository` — those three are load-bearing.

#### Step 2: Clone and clean

1. Read the blueprint for the chosen pattern:
   - `poc` → `references/template-blueprint.md` + `references/patterns.md`
   - `scaled` → `references/scaled-blueprint.md` + `references/patterns.md`
2. Start the repo. The template repository is private to Loka, so most
   people won't be able to clone it. If the user has their own copy of the
   template (or access to Loka's), shallow-clone that. Otherwise create a
   fresh app and build the template's layout yourself from the blueprint:

   ```bash
   mkdir <target-dir> && cd <target-dir>
   npx cdk init app --language typescript
   ```

   Then rewrite the generated files so they match every file in the
   blueprint (`package.json` scripts, `tsconfig.json`, `cdk.json`,
   `.oxfmtrc.json`, CI workflow, `src/main.ts`, `src/stack.ts`, the
   `data-stack.ts` stub, the pipeline stack and the snapshot test), with
   `FIXME` placeholders where project values go. Fetch the CDK docs for
   anything the blueprint doesn't spell out; don't guess.
3. If you cloned, remove the template's `.git` directory and initialize a
   fresh repo.
4. Install dependencies with `yarn install`.

#### Step 3a: `poc` bootstrap

1. Remove the `scaled/` directory — it is only used for the `scaled` pattern
   and must not ship in a `poc` repo:

   ```bash
   rm -rf scaled/
   ```

2. Replace all `FIXME` placeholders in `package.json`, `src/stack.ts`,
   `src/main.ts`, and `src/pipeline/codepipeline.ts` with project-specific
   values.
3. In `src/main.ts` the template ships with **two deployment options** (Option A:
   direct deploy; Option B: pipeline). Delete the one that is not needed and
   clean up its import.
4. If no pipeline is needed, also remove `src/pipeline/` and strip the
   pipeline import and `test` snapshot from `test/main.test.ts`.
5. If the project owns persistent data (RDS, DynamoDB, S3, ElastiCache, KMS,
   Secrets Manager, EFS, OpenSearch), uncomment the `DataStack` lines in
   `src/main.ts` and fill in the FIXME values in `src/data-stack.ts`. The
   stub is already present — no need to create it from scratch.
6. If no persistent data is needed, delete `src/data-stack.ts` to keep the
   repo clean.
7. If the user also needs infra resources, fetch the relevant AWS docs
   (`references/doc-sources.md`) and add those constructs inline in the
   single stack, following `references/patterns.md`.

#### Step 3b: `scaled` bootstrap

The template ships a `scaled/` directory with pre-built skeleton files.
**Copy the skeleton, then fill in project values — do not generate these
files from scratch.**

1. Copy the skeleton into `src/` and replace the poc entry point:

   ```bash
   cp -r scaled/config scaled/pipeline scaled/lib src/
   cp scaled/main.ts src/main.ts
   ```

2. Remove the poc-pattern files and the now-consumed skeleton directory:

   ```bash
   rm src/stack.ts src/data-stack.ts
   rm -rf scaled/
   ```

3. Create only the domain-specific directories you will populate
   immediately. Do not create empty directories as placeholders — add them
   when you add their first file. At minimum for a working scaled project:

   ```bash
   mkdir -p src/foundation src/apps/<domain>
   ```

   Add `src/shared-resources/`, `src/global/`, and `src/constructs/` only
   when the project actually needs them (shared KMS/EventBridge, us-east-1
   DNS/ACM/WAF, or reusable construct classes respectively).

4. Populate at minimum: one foundation stack (`network.stack.ts`), one
   app stack (`apps/<domain>/<domain>.stack.ts`), and wire them inside
   `src/pipeline/application.stage.ts` (the skeleton has commented-out
   examples showing the correct instantiation order).

5. Replace all `FIXME` placeholders, including the CodeConnections
   connection ARN and the `account` values in `src/config/<env>.ts`.

6. Commit `cdk.context.json` once the first synth populates it.

7. Bootstrap us-east-1 separately if any `global/` stacks exist:
   `cdk bootstrap aws://$ACCOUNT/us-east-1`.

#### Step 4: Validate — blocking gate

**Run these commands now. Do not report the bootstrap as complete until
every command exits 0. Fix any failure before moving on.**

```bash
git grep FIXME -- src/ test/ .github/ package.json   # must print nothing
yarn lint && yarn fmt && yarn compile && yarn synth
yarn test:fix   # regenerate snapshots after FIXME replacement
yarn test        # verify snapshots pass
```

- `git grep FIXME` must return empty — every placeholder was replaced
- `yarn compile` catches TypeScript errors in both `src/` and `test/`
- `yarn synth` catches CDK errors (missing env, unresolved tokens, cdk-nag)
- `yarn test:fix` regenerates snapshots to reflect the replaced FIXME values
- `yarn test` verifies the regenerated snapshots pass

For `scaled`: also run the validation checklist in
`references/scaled-blueprint.md` before considering the bootstrap done.

### Retrofit path

1. Inspect the existing repo structure, scripts, CI, test layout, and CDK
   entry points.
2. Use `references/retrofit-checklist.md` to identify gaps across:
   - toolchain and package metadata
   - `cdk.json` feature flags and app command
   - lint/fmt/compile/synth/test scripts
   - snapshot testing and subnet replacement guardrail
   - tagging and stack naming conventions
   - optional pipeline setup
   - safety wiring (cdk-nag, `cdk drift`, `--strict`, logical-ID locking)
3. Propose or implement the smallest set of changes that gets the repo
   aligned with the template without rewriting unrelated infrastructure.
4. For any service-level construct changes, verify APIs against AWS docs
   before coding.
5. Validate the updated repo with the most relevant local checks.

### Feature work inside an existing CDK repo

1. Inspect the current stack/construct files first.
2. Use `references/patterns.md` for Loka conventions and the construct
   decision tree (inline / `src/constructs/` / `src/lib/`).
3. Use `references/construct-patterns.md` for L1/L2/L3 selection, cross-stack
   references, and escape hatches.
4. Fetch the exact AWS CDK module or class docs from
   `references/doc-sources.md`.
5. Implement with L2 constructs by default; use L1 with Mixins or facades
   only when L2 lacks a property.
6. Preserve or improve template-era safeguards such as tags, snapshot tests,
   subnet baselines, CI gates, and removal policies.
7. Before deploy: `yarn synth`, then `cdk diff` and check for replacement
   markers on stateful resources.

## Troubleshooting — top-of-funnel

Top-of-funnel error → first step. Full tables in
`references/troubleshooting.md` and `references/critical-warnings.md`.

| Error                                                  | First step                                                                                       |
| ------------------------------------------------------ | ------------------------------------------------------------------------------------------------ |
| `DeployFailed` / `DeploymentError`                     | `aws cloudformation describe-stack-events --stack-name $STACK --query "StackEvents[?contains(ResourceStatus,'FAILED')]"`. CLI summary ≠ root cause. |
| `NoCredentials` / `ExpiredToken` / `AssumeRoleFailed`  | `aws sts get-caller-identity` then `cdk doctor`. Usually expired SSO or missing `env` on stack. |
| `AppRequired`                                          | Set `"app": "tsx src/main.ts"` in `cdk.json`.                                                    |
| `AnnotationErrors`                                     | Fix the flagged issue. Suppress with `NagSuppressions` only with a documented reason.            |
| `BootstrapVersionValidation`                           | `cdk bootstrap aws://$ACCOUNT/$REGION`. Match `--qualifier` if you use one.                      |
| `DependencyCycle`                                      | Extract the shared resource into a third stack, or use SSM for late-binding.                     |
| `UnresolvedAccount`                                    | Set explicit `env: { account, region }` on stacks using `fromLookup`. Commit `cdk.context.json`. |
| `NoStacksMatched`                                      | `cdk list` — CDK selects by logical ID, not CFN stack name.                                      |
| `Cannot find module '@aws-cdk/aws-*'`                  | V1→V2: migrate to `aws-cdk-lib/aws-*`, import `Construct` from `constructs`.                     |
| Other errors (asset, V1 dup, Lambda runtime, oxlint/oxfmt, jest-cdk-snapshot, locks) | See `references/troubleshooting.md`.                                            |

## Documentation fetch strategy

CDK has no `llms.txt`. Use targeted fetches of AWS doc pages. URL patterns
and module table in `references/doc-sources.md`.

## Code generation guardrails

Detail lives in the references. The four load-bearing rules:

- **Inline by default; construct class in `src/constructs/` when reused.**
  `src/lib/` is cross-cutting only — never per-resource. Full decision
  tree in `references/patterns.md` → "Construct organization".
- **Logical IDs short and descriptive.** `Vpc` (not `EKSVPC`), `Cluster`
  (not `LokaServicesEKS`), `ArgocdNamespace` (not `NS1`).
- **Physical resource names must be derived, never hardcoded.** When a
  `bucketName`, `tableName`, `queueName`, or similar physical-name prop is
  needed, always derive it via `name(project, env, resource)` from
  `src/lib/naming.ts` (e.g. `name("magic", "dev", "data")`). Never pass a
  literal string — hardcoded names collide across accounts and environments.
  When no physical name is needed, omit the prop and let CDK generate one.
- **Apply the Loka tag set** — `Project`, `Team`, `GitRepository` — at
  the highest sensible scope: stack in `poc`, Stage in `scaled`.

See `references/patterns.md` for code conventions (imports, stack shape,
construct class skeleton, `CfnOutput` descriptions, anti-patterns) and
`references/construct-patterns.md` for the L1→L5 escalation ladder,
`I<Resource>` (L2 interface) prop types, and cross-stack reference rules.

## Validation

Before considering a change done:

- **Generated repos** — bootstrap Step 4 checks (no `FIXME`, all CI gates
  pass). `scaled` adds the checklist in `references/scaled-blueprint.md`.
- **Code generation** — verify construct/class names and props against
  fetched AWS docs; confirm imports follow the template's order.
- **Deploy-impacting changes** — `cdk diff`, look for `[-]` and "requires
  replacement"; prefer `cdk synth --strict` in CI; never suppress
  `cdk-nag` findings without a documented reason.

## Security baseline

- OIDC for CI/CD credentials — no static keys in pipelines.
- `--custom-permissions-boundary` on `cdk bootstrap` when the org requires one.
- `grant*()` instead of hand-written IAM; scope resources, never `['*']`.
- Encryption on by default for stateful resources (S3, RDS, DynamoDB,
  SQS, SNS, EBS, OpenSearch, ElastiCache). Prefer a customer-managed KMS
  key for regulated data; never disable encryption to simplify a stack.
- Block public access on S3 (`BlockPublicAccess.BLOCK_ALL`), enforce TLS
  (`enforceSSL: true`), and keep public-access-block on at the account
  level. Hardened defaults go **last** in a construct's props so callers
  can't spread them away (see `patterns.md` → construct skeleton).
- Stateful resources in their own stack with `terminationProtection: true`
  and `removalPolicy: RETAIN`.
- Commit `cdk.context.json`.
- Loka tags on every stack: `Project`, `Team`, `GitRepository`. Add
  `Environment` at Stage scope in `scaled`. Apply at the highest sensible
  scope so every resource inherits — partial tagging breaks cost
  attribution and incident response.

## Operational baseline

- **Give every Lambda an explicit, expiring log group** via the `logGroup`
  prop (a `logs.LogGroup` with `retention` set). The CDK default is "never
  expire", which silently accumulates CloudWatch cost forever. Do **not**
  use the deprecated `logRetention` prop (removed in the next major; adds an
  over-broad custom-resource IAM role).
- **CloudWatch alarms on the resources that page someone.** At minimum:
  Lambda errors/throttles, queue `ApproximateAgeOfOldestMessage` and DLQ
  depth, ALB/target 5xx and unhealthy hosts, RDS CPU/connections/free
  storage. Wire alarms to an SNS topic per environment.
- **Multi-account / multi-environment bootstrap:** use a custom
  `--qualifier` on `cdk bootstrap` only when you genuinely need multiple
  independent CDK toolkits in one account+region; if you do, set the
  matching `@aws-cdk/core:bootstrapQualifier` context (or
  `qualifier` in the `DefaultStackSynthesizer`) so synth and deploy agree.
  Otherwise keep the default `hnb659fds` qualifier everywhere.
- **Pipeline cross-account:** `crossAccountKeys: true` (KMS key for
  artifacts shared across accounts) and `selfMutation: true` (pipeline
  updates itself) are required for multi-account CDK Pipelines. Bootstrap
  each workload account with `--trust <pipeline-account>` and
  `--cloudformation-execution-policies`.

## Resources

- `references/template-blueprint.md` — `poc` pattern: file-by-file map of
  Loka's aws-cdk-claude-code-template as it ships
- `references/scaled-blueprint.md` — `scaled` pattern: multi-folder tree,
  typed config, CDK Pipelines + Stage, DNS-in-global with lookup, BioMetrics
  worked example
- `references/patterns.md` — Loka TypeScript patterns: imports, stack shape,
  construct-class decision tree, pipeline shape, snapshot tests
- `references/retrofit-checklist.md` — gap analysis for existing CDK repos
- `references/doc-sources.md` — AWS docs index and module-URL patterns
- `references/critical-warnings.md` — data-destroying gotchas: deadly
  embrace, replacement, rollback recovery, S3 bucket deletion, FIXME
  placeholders block CI, CDK bootstrap stack deletion
- `references/troubleshooting.md` — synth, deploy, credentials, V1→V2, and
  Loka-tooling error tables
- `references/construct-patterns.md` — L1/L2/L3 escalation, cross-stack
  references, custom constructs, testing
- `references/compliance-and-drift.md` — cdk-nag rule packs, suppression
  patterns, drift detection, `--strict` rollout, CI integration
