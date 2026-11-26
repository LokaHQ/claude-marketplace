# CDK TypeScript Patterns — Loka Template Alignment

These patterns capture the current Loka `aws-cdk-claude-code-template` conventions.
Treat them as the default shape for new repos and the target state for
retrofits unless the user asks to preserve an existing pattern.

Project patterns: `poc` and `scaled`. Read this file alongside the
blueprint for the chosen pattern:

- `poc` → [`template-blueprint.md`](template-blueprint.md)
- `scaled` → [`scaled-blueprint.md`](scaled-blueprint.md)

**Resource-creation conventions are identical across both patterns.** The
construct decision tree, the construct-class skeleton, the
no-per-resource-`lib/` rule, the logical-ID rules, the import order, the
toolchain, and the CI gates are the same. The difference between `poc` and
`scaled` is **structural** — folder shape, stack count, pipeline shape,
config layout, and tag scope (stack in `poc`, Stage in `scaled`). When you
write code for a resource, the pattern doesn't change; only where the file
lives does.

## Canonical repo structure

Per-pattern trees live in the blueprints:

- `poc` → [`template-blueprint.md`](template-blueprint.md)
- `scaled` → [`scaled-blueprint.md`](scaled-blueprint.md)

For existing repos, adopt the pieces that buy consistency without forcing a
large rewrite.

## TypeScript and package defaults

- Use Yarn classic and keep `engine-strict = true` in `.npmrc`.
- Keep the Node engine pinned high enough for the template toolchain.
- Use `tsx src/main.ts` as the CDK app entrypoint in `cdk.json`.
- Keep `tsconfig.json` strict and `noEmit: true`; use `yarn build` or `yarn compile` only as validation.
- Prefer `oxlint` and `oxfmt` for linting and formatting because that is the template standard.

Representative `package.json` scripts:

```json
{
  "scripts": {
    "compile": "tsc --pretty --noEmit",
    "deploy": "cdk deploy",
    "diff": "cdk diff",
    "synth": "cdk synth",
    "lint": "oxlint",
    "lint:fix": "oxlint --fix",
    "fmt": "oxfmt --check src/ test/",
    "fmt:fix": "oxfmt --write src/ test/",
    "test": "jest",
    "test:fix": "jest --updateSnapshot"
  }
}
```

## Entry point pattern

`poc`: `src/main.ts` constructs the App and ships with two labelled
deployment options — **Option A** (direct deploy, no pipeline) and
**Option B** (CDK Pipelines / `CodePipelineStack`). Delete the one not
needed; don't leave dead code. Stack IDs are project-specific (no env
suffix). `process.env.CDK_DEFAULT_*` is read only here for the `env` prop.

`scaled`: `src/main.ts` reads typed config and instantiates exactly one
`PipelineStack` that self-mutates and deploys all environments. See
`scaled-blueprint.md` → "Pipeline + Stage wiring".

## Stack pattern

Stacks orchestrate. They instantiate constructs (inline L2 for one-offs,
classes from `src/constructs/` for reusable ones) and wire dependencies
via props. No per-resource helper functions.

```typescript
import { Stack, type StackProps, Tags } from "aws-cdk-lib";
import type { IKey } from "aws-cdk-lib/aws-kms";
import { Construct } from "constructs";

import { LokaDataBucket } from "../constructs/loka-data-bucket";

export interface ServiceStackProps extends StackProps {
  readonly dataKey: IKey;
  readonly retainData: boolean;
}

export class ServiceStack extends Stack {
  constructor(scope: Construct, id: string, props: ServiceStackProps) {
    super(scope, id, props);

    // Reusable construct class.
    new LokaDataBucket(this, "Data", {
      encryptionKey: props.dataKey,
      retainOnDelete: props.retainData,
    });

    // One-off: inline L2 is fine.
    // new sqs.Queue(this, "Inbound", { ... });

    // Tags at stack scope (poc); use Stage scope in scaled.
    Tags.of(this).add("Project", "__PROJECT_NAME__");
    Tags.of(this).add("Team", "__TEAM_NAME__");
    Tags.of(this).add("GitRepository", "__GITHUB_REPOSITORY__");
  }
}
```

Rules:

- Thin shell, grow intentionally.
- Inline by default, extract when it pays (see decision tree below).
- Stateful resources need explicit `removalPolicy`.
- Pass dependencies via props. Never read globals (`process.env`,
  config files) inside a stack.

## Stateful vs stateless split

Split stateful and stateless resources into separate stacks so the
stateless side can be destroyed and recreated without data loss.

- **Stateful** (deletion = data loss): RDS, DynamoDB, S3, ElastiCache,
  KMS, Secrets Manager, EFS, OpenSearch.
- **Stateless** (safe to recreate): Lambda, ECS/EKS, EC2, ALB/NLB,
  API Gateway, Step Functions, EventBridge.

File naming:

- `scaled` apps: `<name>.stack.ts` (stateless) + `<name>-data.stack.ts`
  (stateful) inside `src/apps/<name>/`.
- `poc`: `src/stack.ts` (stateless) + `src/data-stack.ts` (stateful) —
  add `data-stack.ts` as soon as any persistent data exists.

The stateful stack exposes resources as `readonly` properties; the
stateless stack consumes them via props. The Stage (in `scaled`) or
`src/main.ts` (in `poc`) wires them together. Stateful stacks use
`terminationProtection: true` and `removalPolicy: RETAIN`.

This applies to **both patterns**. The split is the primary defense
against accidental data loss when iterating on stateless code.
Foundation, shared-resources, and global stacks in `scaled` are already
split by function (`network.stack.ts`, `keys.stack.ts`) — no `-data`
suffix needed.

## Construct organization — decision tree

The rule replaces the older "one helper function per resource in `src/lib/`"
pattern, which doesn't survive at scale. Resources go inline by default and
get promoted to construct classes when reuse, strict defaults, or
testability justify it.

| Situation                                                          | Where it lives                              | Form                                                  |
| ------------------------------------------------------------------ | ------------------------------------------- | ----------------------------------------------------- |
| One-off resource used only in this stack                           | Inline in the app/service stack             | `new s3.Bucket(this, "X", {...})`                     |
| Composition reused across ≥2 apps **or** carries Loka defaults     | `src/constructs/<name>.ts`                  | L2 subclass (`extends Bucket`) or L3 (`extends Construct`) |
| Domain-local composition used by one app, complex enough to unit-test independently | `src/constructs/<name>.ts` (flat) | L3 class                                              |
| Cross-cutting code (tagging aspect, naming helpers, base class, shared types) | `src/lib/<name>.ts`                         | function / class / type                               |

**`src/lib/` is never per-resource.** No `lib/s3-bucket.ts`,
`lib/lambda.ts`, etc. If you find yourself reaching for one, it's either
inline in the stack or a class in `src/constructs/`.

**`src/constructs/` is flat.** No subdirectories. The file name
communicates the consumer when the construct is domain-local
(`biometrics-api.ts`).

**`src/apps/<domain>/` does NOT contain a nested `constructs/`
directory** in the `scaled` pattern. Domain-local constructs live in the
top-level `src/constructs/`.

### Construct class skeleton

```typescript
// src/constructs/loka-data-bucket.ts
import { RemovalPolicy } from "aws-cdk-lib";
import {
  BlockPublicAccess,
  Bucket,
  type BucketProps,
  BucketEncryption,
} from "aws-cdk-lib/aws-s3";
import type { IKey } from "aws-cdk-lib/aws-kms";
import { Construct } from "constructs";

export interface LokaDataBucketProps extends Partial<BucketProps> {
  readonly encryptionKey?: IKey;
  readonly retainOnDelete: boolean;
}

/**
 * Loka-flavored S3 bucket: KMS encryption, versioning, TLS required,
 * public access blocked.
 *
 * @see https://docs.aws.amazon.com/cdk/api/v2/docs/aws-cdk-lib.aws_s3.Bucket.html
 */
export class LokaDataBucket extends Bucket {
  constructor(scope: Construct, id: string, props: LokaDataBucketProps) {
    // Pull out the custom props so they aren't passed to BucketProps, and so
    // the security defaults below cannot be clobbered by the `...rest` spread.
    const { encryptionKey, retainOnDelete, ...rest } = props;
    super(scope, id, {
      ...rest, // caller overrides first…
      // …then non-negotiable Loka security defaults win:
      encryption: encryptionKey
        ? BucketEncryption.KMS
        : BucketEncryption.KMS_MANAGED,
      encryptionKey,
      versioned: true,
      enforceSSL: true,
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      removalPolicy: retainOnDelete
        ? RemovalPolicy.RETAIN
        : RemovalPolicy.DESTROY,
      autoDeleteObjects: !retainOnDelete,
    });
  }
}
```

> **Ordering matters.** Put `...rest` (caller-supplied props) **first** and
> the security-critical defaults (`enforceSSL`, `blockPublicAccess`,
> `encryption`) **last**, so a caller can't silently disable them by passing
> a looser value. If `...props` is spread last (as in many starter
> examples), a caller can override `blockPublicAccess` and reopen the bucket
> — the opposite of what a hardened default should allow.

Guidance:

- A JSDoc with `@see` link to the AWS docs is required — reviewers and
  future agents trace claims to the official source.
- Configuration arrives via the `props` argument. Construct classes do
  not import from `config/`.
- The CloudFormation logical ID (the second arg) is short and descriptive
  — `Data`, not `DataBucketS3`, not `BiometricsDataBucket`.

## Construct level — escalation ladder

Prefer L2. When L2 doesn't expose a property, escalate in this order
(least invasive first):

1. **L2 prop** — use the built-in property if it exists.
2. **Mixin** — add behavior via a wrapping function or subclass.
3. **`Cfn<Resource>PropsMixin`** — type-safe L1 prop injection.
4. **`node.defaultChild`** — access the L1 directly.
5. **`addPropertyOverride`** — untyped, string-keyed last resort.

Full details in `references/construct-patterns.md`.

## CloudFormation logical IDs

Logical IDs come from construct IDs and path. Two rules:

1. **Short and descriptive.** Don't repeat the resource type or stack
   name. `EKSVPC` → `Vpc`. `LokaServicesEKS` → `Cluster`. `NS1` →
   `ArgocdNamespace`.
2. **Stable.** Renaming an existing construct changes its logical ID and
   triggers replacement (data loss for stateful resources). See
   [ID changes cause replacement](critical-warnings.md#2-construct-id-changes-cause-replacement).

## Cross-stack references

Pass constructs via stack props within the same app. CDK creates the
CloudFormation export/import automatically. For cross-region or
cross-account, set `crossRegionReferences: true` on the consumer. For
different apps, use `CfnOutput` + `Fn.importValue` or SSM. Full details in
`references/construct-patterns.md`, "Cross-stack references".

## Pipeline pattern

Loka pipelines use `aws-cdk-lib/pipelines` with a GitHub connection via
AWS CodeConnections (formerly CodeStar Connections — the service and ARN
prefix were renamed from `codestar-connections` to `codeconnections`;
existing `codestar-connections` ARNs remain valid, but new connections use
the `codeconnections` prefix). Shape per pattern:

- `poc` — one `CodePipeline` + one `Stage` wrapping the single
  application stack. `crossAccountKeys: false` (single-account; set
  `true` for multi-account), `selfMutation: true`, AL2023_5 build
  image (CodeBuild: Node 22; CI runner: Node 24).
- `scaled` — one `CodePipeline` + one `Stage` per environment, each
  wrapping all workload stacks. `crossAccountKeys: true`. Full code in
  `scaled-blueprint.md` → "Pipeline + Stage wiring".

Guidance for both:

- Leave the CodeConnections (CodeStar) connection ARN as an explicit
  placeholder unless the user provides the real value.
- Don't silently invent branch, repo, or pipeline names.
- Apply Loka tags at the stack scope (`poc`) or Stage scope (`scaled`).

## Testing pattern

Use `jest-cdk-snapshot` for full-stack regression coverage and
`Template.fromStack(stack)` to confirm synth still works. Snapshot
options: `ignoreAssets: true, ignoreCurrentVersion: true,
ignoreMetadata: true`.

- Snapshot updates only via `yarn test:fix`, never silent auto-update in CI.
- If the repo defines VPC subnets, add the subnet-CIDR baseline test
  from the template to catch replacement-causing reorderings.
- Skip the subnet baseline for stacks that don't create subnets.

For finer-grained assertions (`Match.*`, integration tests) see
[`construct-patterns.md` → Testing CDK infrastructure](construct-patterns.md#testing-cdk-infrastructure).

## CI pattern

The template CI job runs these gates on pull requests:

- `yarn lint`
- `yarn fmt`
- `yarn compile`
- `yarn synth`
- `yarn test`

It also fails if `FIXME` placeholders remain in non-template repos. Preserve that intent when bootstrapping or retrofitting.

## Formatting and import order

The template formatter groups imports in this order:

1. `constructs`
2. `aws-cdk-lib`
3. `aws-cdk-lib/*`
4. `@aws-cdk/*`
5. third-party modules
6. Node built-ins
7. local relative imports

Use named imports by default. Avoid namespace imports in the canonical examples because the template's style leans toward direct imports.

## `cdk.json` expectations

Keep these behaviors when possible:

- `app` points to `tsx src/main.ts`
- `watch.include` targets `src/**`
- `watch.exclude` omits generated output, dependency folders, tests, and metadata files
- modern feature flags stay enabled unless a repo has a specific compatibility reason to opt out
- `cli-telemetry` and `versionReporting` stay disabled

**Feature-flag trap — never edit `context` flags on a deployed stack.** The
`context` block in `cdk.json` (the `@aws-cdk/...` feature flags) changes how
CDK synthesizes — flipping one can rename logical IDs or restructure
resources, causing **replacement** (data loss on stateful resources) on the
next deploy. Set flags once at project creation (a fresh `cdk init` or the
Loka template ships a curated set) and leave them. When upgrading CDK, read
the changelog: new flags default to the *old* behavior for existing projects
precisely so a library upgrade doesn't silently rewrite your infra. Only
enable a new flag deliberately, and `cdk diff` first. Do not add or remove
flags to "fix" a synth issue without understanding the replacement impact.

## `CfnOutput` operational descriptions

Outputs are read by operators on the other end of a deploy. Don't dump the
raw value — tell them what to do with it:

```typescript
new CfnOutput(this, "ClusterEndpoint", {
  value: cluster.clusterEndpoint,
  description:
    "EKS cluster endpoint. Update kubeconfig with: aws eks update-kubeconfig --name <cluster> --region <region>.",
});
```

Don't use bare outputs:

```typescript
// Worse
new CfnOutput(this, "ClusterName", { value: cluster.clusterName });
```

## Common anti-patterns

| Anti-pattern | Why it is a problem | Preferred alternative |
| --- | --- | --- |
| Hardcoded account IDs in starter examples | Encourages unsafe copy-paste into real repos | Use `CDK_DEFAULT_ACCOUNT`, `CDK_DEFAULT_REGION`, or placeholders |
| Hardcoded physical resource names | Blocks replacement; causes name-collision failures | Let CloudFormation generate names; use explicit names only when required for cross-stack/cross-app refs |
| Generic `cdk init` output left mostly untouched | Misses Loka CI/tooling guardrails | Reshape it to match `template-blueprint.md` |
| Namespace-style examples everywhere | Drifts from current template style | Use named imports |
| Raw wildcard IAM policies (`resources: ['*']`) | Broad and hard to review | Prefer `grant*` helpers or scoped statements |
| One file per resource with an exported helper function (`createDataBucket(scope)`) | Doesn't survive at scale; `src/lib/` fills up with per-resource files; helpers can't be subclassed | Inline L2 in the stack for one-offs; construct class in `src/constructs/` when reused or when defaults must be enforced |
| Nested `constructs/` inside `apps/<domain>/` | Splits reusable code by domain when reuse is exactly what `constructs/` is for; harder to discover | Keep `src/constructs/` flat; encode the consumer in the file name (`biometrics-api.ts`) |
| Flat `src/stacks/` on a multi-domain repo | Loses the "lifecycle and ownership" signal that folder structure carries | Use the `scaled` tree: foundation / shared-resources / global / apps |
| `process.env.X` reads inside stacks or constructs | Hidden dependency on whatever machine runs synth; CI and laptop diverge | Read only at `src/main.ts`; pass everything else via props (see `scaled-blueprint.md` config layout) |
| Stateful and stateless resources in the same stack | Can't tear down the stateless side without risking the data | Split: `<app>.stack.ts` (stateless) + `<app>-data.stack.ts` (stateful). See "Stateful vs stateless split" above |
| Inventing `Project`, `Team`, or `GitRepository` values during bootstrap | Wrong tags break cost attribution and incident response; wrong repo slug breaks the CodeConnections source | ASK the user before scaffolding — see `SKILL.md` → "Step 1: Gather required inputs" |
| Verbose / redundant logical IDs (`EKSVPC`, `LokaServicesEKS`) | Hard to scan in CFN console | Short and descriptive (`Vpc`, `Cluster`) |
| Placeholder-style logical IDs (`NS1`, `Resource1`) | Tells the operator nothing | Name what they are (`ArgocdNamespace`) |
| Bare `CfnOutput` with no description | Forces the operator to guess what to do | Description tells the operator the next operational step |
| Pipeline placeholders left vague | Hides required org-specific setup | Keep repo, branch, and connection placeholders explicit |
| Snapshot tests without update discipline | Makes infra drift harder to review | Use `jest-cdk-snapshot` plus deliberate `test:fix` updates |
| VPC subnet changes without regression guard | Can trigger destructive replacements | Add the subnet CIDR baseline test when subnet layout exists |
| Suppressing cdk-nag findings without a reason | Becomes invisible debt | Every suppression carries a documented `reason` |
| `if (stack.region === "us-east-1")` on env-agnostic stacks | Tokens never match string literals at synth time | Set explicit `env` on the stack, or use `CfnCondition` |
| Missing `DependsOn` between resources with implicit ordering | Race conditions at deploy time (e.g., EKS addons before OIDC provider) | Add `addDependency()` or `dependsOn:` explicitly |
