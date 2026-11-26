# Compliance and Drift — cdk-nag, Drift Detection, `--strict`

CDK applications should be scanned for compliance violations before deploy
and monitored for drift after. `cdk-nag` provides compile-time policy
enforcement. `cdk drift` detects runtime configuration changes made outside
CDK.

The Loka `aws-cdk-claude-code-template` does not currently ship `cdk-nag` wired in.
Treat this as an opt-in upgrade for new and existing repos.

## cdk-nag

### Installation

```bash
yarn add -D cdk-nag
```

cdk-nag should be wired in before the first deploy. Adding it later means
working through a backlog of findings.

### Rule packs

| Rule Pack             | Use case                              |
| --------------------- | ------------------------------------- |
| `AwsSolutionsChecks`  | General AWS best practices            |
| `HIPAASecurityChecks` | HIPAA compliance                      |
| `NIST80053R5Checks`   | NIST 800-53 Rev 5 compliance          |
| `PCIDSS321Checks`     | PCI DSS 3.2.1 compliance              |

For SOX, apply `NIST80053R5Checks` + `AwsSolutionsChecks` together.

### Wiring

Apply as a CDK Aspect on the App or a specific Stack:

```typescript
import { App, Aspects } from "aws-cdk-lib";
import { AwsSolutionsChecks } from "cdk-nag";

const app = new App();
Aspects.of(app).add(new AwsSolutionsChecks());
```

Multiple packs at once:

```typescript
Aspects.of(app).add(new AwsSolutionsChecks());
Aspects.of(app).add(new NIST80053R5Checks());
```

cdk-nag scans for:

- over-permissive IAM policies
- open security groups
- unencrypted resources
- missing logging

### Suppressions

When a finding is intentionally accepted, suppress with
`NagSuppressions.addResourceSuppressions()`. Every suppression carries a
documented reason — no exceptions.

Per-resource:

```typescript
import { NagSuppressions } from "cdk-nag";

NagSuppressions.addResourceSuppressions(myBucket, [
  {
    id: "AwsSolutions-S1",
    reason: "Access logs intentionally disabled for ephemeral dev bucket",
  },
]);
```

Per-stack:

```typescript
NagSuppressions.addStackSuppressions(myStack, [
  { id: "AwsSolutions-IAM4", reason: "Managed policy required by Lambda runtime" },
]);
```

By path (for nested resources you don't have a direct reference to):

```typescript
NagSuppressions.addResourceSuppressionsByPath(
  stack,
  "/MyStack/MyLambda/ServiceRole/DefaultPolicy/Resource",
  [{ id: "AwsSolutions-IAM5", reason: "CDK-generated policy scoped to the bucket" }],
);
```

A suppression without a `reason` is itself a finding worth blocking on in
review.

## `cdk drift` vs `cdk diff`

- `cdk diff` compares the local CDK app against the **last deployed
  template**. It shows what a new deployment would change.
- `cdk drift` compares the **deployed template** against the **actual live
  resource state**. It shows out-of-band changes made outside CDK (console
  edits, scripts, other tools). Requires CDK CLI **v2.1017.0 or later**;
  on older CLIs there is no `cdk drift` subcommand (use CloudFormation
  drift detection directly). Note that CloudFormation drift detection
  does not cover every resource type — unsupported resources report no
  drift even when changed.

### Running drift

Single stack:

```bash
cdk drift $STACK
```

All stacks in the app:

```bash
cdk drift
```

CI-friendly (exits non-zero on drift):

```bash
cdk drift --fail
```

### Resolution strategies

Try in this order:

1. **Redeploy** — `cdk deploy $STACK` overwrites drift with the CDK-defined
   state. Simplest resolution.
2. **Adopt the change** — if the out-of-band change is desired, update the
   CDK code to match the live state. Prefer L2 props; fall back to
   `Cfn<Resource>PropsMixin` for L1-only properties.
3. **Fallback overrides** — if no mixin exists, use `addPropertyOverride`
   on `node.defaultChild`.
4. **Handle deleted resources** — if a resource was deleted out-of-band,
   either remove it from CDK code or re-import it (see
   `references/construct-patterns.md`).

### Prevention

Use SCPs (Service Control Policies) that restrict manual changes to
CDK-managed resources in production accounts. Detection-only drift is
useful but reactive; preventing the drift is better.

## `--strict` mode

`--strict` promotes CDK warnings to build failures. It pairs with cdk-nag
to catch both CDK-level issues and compliance violations:

```bash
npx cdk synth --strict
npx cdk deploy $STACK --strict
```

### Rollout on an existing project

If you turn on `--strict` for the first time on a repo that has accumulated
warnings, the build will explode. Adopt incrementally:

1. Run `cdk synth` and collect the current warnings.
2. Triage each — real issue vs. acceptable.
3. Fix the real ones. Suppress the acceptable ones with `NagSuppressions`
   (with reasons).
4. Once the synth is clean, enable `--strict` in CI.

## CI integration (Loka template + opt-in)

The current Loka template runs these gates on PRs:

- `yarn lint`
- `yarn fmt`
- `yarn compile`
- `yarn synth`
- `yarn test`
- FIXME-marker check

Recommended additions for production-grade repos:

- `npx cdk synth --strict` instead of `yarn synth` (or as a parallel gate).
- `npx cdk drift --fail` on a schedule (post-deploy job, not on every PR).
- cdk-nag wired into the App so `synth` fails on findings.
- A second scanning layer for defense-in-depth: Checkov on the synthesized
  template.

### Strict-mode CI step

```yaml
- name: Synthesize with --strict
  run: npx cdk synth --strict
```

### Drift-detection CI step (scheduled)

```yaml
on:
  schedule:
    - cron: "0 6 * * *" # daily

jobs:
  drift:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "24"
      - run: yarn install --frozen-lockfile
      - name: Detect drift
        run: npx cdk drift --fail
```

## Compliance posture summary

| Layer           | Tool        | Where                       |
| --------------- | ----------- | --------------------------- |
| Authoring       | TypeScript strict, oxlint, oxfmt | local + PR CI       |
| Synth-time      | `--strict`, cdk-nag         | PR CI                       |
| Drift detection | `cdk drift --fail`          | scheduled CI                |
| Defense-in-depth | Checkov on cdk.out         | optional PR CI              |
| Org policy      | SCPs                        | AWS account / Organizations |

The Loka template provides the first row out of the box. The rest are
opt-in upgrades — wire them as the project matures.
