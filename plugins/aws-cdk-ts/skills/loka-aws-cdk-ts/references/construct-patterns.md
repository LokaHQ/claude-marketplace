# Construct Patterns — Levels, Cross-Stack, Custom Constructs, Testing

This reference covers construct selection, composition, cross-stack wiring,
custom constructs, importing existing resources, and infrastructure testing.

Loka-specific code conventions (file layout, import order, construct
decision tree) live in `references/patterns.md`. This file is the generic
CDK doctrine.

## Choosing construct levels

Prefer L2 by default. L2 constructs provide sensible defaults, `grant*`
methods, and metric helpers.

### Decision tree

| Need                                   | Construct type                             |
| -------------------------------------- | ------------------------------------------ |
| Pure logic, no AWS resource            | Plain TypeScript class                     |
| Single resource with stricter defaults | Extend the L2 class (is-a)                 |
| Composition of multiple resources      | Extend `Construct` (has-a) — this is an L3 |
| Org-wide policy enforcement            | `Aspect`                                   |

### When L1 is viable

L1 (`Cfn*`) constructs are acceptable when no L2 exists or the L2 doesn't
expose a property you need. Combine L1 with Mixins or Facades (wrapping the
L1 in an `from*` import to recover an L2 interface like `IBucket`) to retain
type safety and grant support.

### When using L3

L3 constructs (`aws-cdk-lib/aws-ecs-patterns`, etc.) provision multiple
resources behind a single API. Read what they provision (check the source
or `cdk synth` output) before using in production. Hidden resources may
have cost, security, or operational implications.

### When L2 doesn't expose a property — escalation ladder

Try in order, least invasive first:

1. **L2 prop** — use the built-in property if it exists.
2. **Mixin** — add behavior via a wrapping function or subclass.
3. **CDK Mixins (`.with()`)** — type-safe L1 prop injection on an L2
   construct. The core `.with()` mechanism plus the `Cfn<Resource>PropsMixin`
   classes are GA in `aws-cdk-lib` as of v2.241.0 (March 2026); on older
   versions they live in the developer-preview package
   `@aws-cdk/mixins-preview`. Verify the import path against the version your
   repo pins before using:

   ```typescript
   // aws-cdk-lib >= 2.241.0 (GA):
   import { CfnBucketPropsMixin } from "aws-cdk-lib/aws-s3";
   // older versions (developer preview):
   // import { CfnBucketPropsMixin } from "@aws-cdk/mixins-preview/aws-s3";

   new s3.Bucket(this, "Bucket").with(
     new CfnBucketPropsMixin({
       analyticsConfigurations: [{ id: "full", prefix: "" }],
     }),
   );
   ```

4. **`node.defaultChild`** — access the underlying L1 construct:

   ```typescript
   const cfn = bucket.node.defaultChild as s3.CfnBucket;
   cfn.addPropertyOverride("AnalyticsConfigurations", [
     { Id: "full", Prefix: "" },
   ]);
   ```

5. **`addPropertyOverride`** — untyped, string-keyed last resort.

Exhaust each level before moving to the next.

## Mixing L1 and L2

When a stack contains both, type props with the L2 `I<Resource>` interface
and use facades to bridge an L1 to it. Do not pass L1 `Cfn*` objects directly
to L2 props or vice versa — their types are not interchangeable (an L1
`CfnBucket` is not an `IBucket`).

### `I<Resource>` interfaces

Type props with the L2 interface (`IBucket`, `IFunction`, `ITable`, …) so the
consumer accepts both first-party L2 constructs and resources imported via
`from*` helpers:

```typescript
interface MyProps {
  readonly bucket: s3.IBucket;
}
```

An L1 `CfnBucket` does not implement `IBucket`. To pass one where an `IBucket`
is expected, bridge it with a facade (see "Facades for L1 grants" below).

### Facades for L1 grants

L1 lacks `grant*()` methods. Wrap with `fromCfn<Resource>()` or
`from<Resource>Attributes()` to get an L2 interface:

```typescript
const cfnTable = new dynamodb.CfnTable(this, "Table", { /* ... */ });
const table = dynamodb.Table.fromTableArn(this, "TableRef", cfnTable.attrArn);
table.grantReadData(myFunction);
```

## Cross-stack references

### Same app, same region

Pass via stack props. CDK creates CloudFormation exports/imports
automatically:

```typescript
interface ConsumerProps extends cdk.StackProps {
  readonly bucket: s3.IBucket;
}

class ConsumerStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props: ConsumerProps) {
    super(scope, id, props);
    props.bucket.grantRead(myFunction);
  }
}
```

### Cross-region (same app)

Set `crossRegionReferences: true` on **both** the producer and the consumer
stack, and give both stacks an explicit `env.region` (env-agnostic stacks
cannot resolve the SSM token CDK uses to carry the value across regions):

```typescript
const producerStack = new ProducerStack(app, "Producer", {
  env: { account: "111111111111", region: "us-east-1" },
  crossRegionReferences: true,
});

new ConsumerStack(app, "Consumer", {
  env: { account: "111111111111", region: "us-east-2" },
  crossRegionReferences: true,
  bucket: producerStack.bucket,
});
```

Deletion order is load-bearing: destroy the consumer (regional) stacks
before the producer (global) stack, or the SSM strong-reference will block
the delete.

Cross-region references rely on a custom-resource SSM reader/writer rather
than native CloudFormation exports. Cross-**account** references are not
supported by `crossRegionReferences` — for cross-account sharing use SSM
Parameter Store, or `CfnOutput` + `Fn.importValue` within the same account.

### Different apps

Auto-exports don't work across apps. Use one of:

- `CfnOutput` + `Fn.importValue`:

  ```typescript
  // Producer
  new cdk.CfnOutput(this, "BucketArn", {
    value: bucket.bucketArn,
    exportName: "MyApp-BucketArn",
  });

  // Consumer (different app)
  const arn = cdk.Fn.importValue("MyApp-BucketArn");
  ```

- SSM Parameter Store for decoupled lookups (see
  `references/troubleshooting.md`, "Dependency cycle").

### Fixing cycles

Extract the shared resource into a third stack so dependencies flow one
way. See `references/troubleshooting.md`, "Dependency cycle".

### Deadly embrace warning

Removing a cross-stack reference requires a two-deploy fix. See
[deadly embrace](critical-warnings.md#1-deadly-embrace-cross-stack-reference-deadlock).

## Creating custom constructs

### Extend L2 (is-a)

For a single resource with stricter defaults:

```typescript
import { Construct } from "constructs";
import * as s3 from "aws-cdk-lib/aws-s3";

export class SecureBucket extends s3.Bucket {
  constructor(scope: Construct, id: string, props?: s3.BucketProps) {
    super(scope, id, {
      ...props, // caller props first…
      // …security defaults last so they can't be overridden away:
      encryption: s3.BucketEncryption.S3_MANAGED,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      enforceSSL: true,
    });
  }
}
```

Spread `...props` **before** the hardened defaults, not after. If `...props`
comes last, a caller can pass `blockPublicAccess: BlockPublicAccess.NONE` and
silently defeat the construct's entire purpose.

### Compose L3 (has-a)

For multiple resources behind a single API:

```typescript
import { Construct } from "constructs";
import * as sqs from "aws-cdk-lib/aws-sqs";

export class ApiWithQueue extends Construct {
  public readonly queue: sqs.Queue;

  constructor(scope: Construct, id: string) {
    super(scope, id);

    this.queue = new sqs.Queue(this, "Queue");
    // ... additional resources
  }
}
```

### Stable logical IDs in L3 wrappers

The default child ID determines the CloudFormation logical ID. Use
`'Default'` as the child ID for the primary resource in an L3 wrapper if
you want to preserve the logical ID when retrofitting an inline resource
into a wrapper:

```typescript
class MyConstruct extends Construct {
  constructor(scope: Construct, id: string) {
    super(scope, id);
    new s3.Bucket(this, "Default", { ... });
  }
}

// Old: new s3.Bucket(this, 'MyBucket', { ... })
// New: new MyConstruct(this, 'MyBucket') — same logical ID
```

Don't change construct IDs after deployment unless you accept replacement
(see [ID changes cause replacement](critical-warnings.md#2-construct-id-changes-cause-replacement)).

### Escape via defaultChild

When extending an L2, you can access the underlying CFN resource:

```typescript
const cfn = this.node.defaultChild as s3.CfnBucket;
cfn.addPropertyOverride("ObjectLockEnabled", true);
```

## Refactoring without replacement

### `cdk refactor`

`cdk refactor --unstable=refactor` safely moves or renames constructs
without triggering replacement. Currently an unstable feature.

Workflow:

1. Deploy a baseline (`cdk deploy $STACK` from the current code).
2. Edit code — **moves and renames only**, no property changes in the same
   step.
3. Generate the mapping:

   ```bash
   cdk refactor --unstable=refactor
   ```

4. Review the proposed logical ID mappings.
5. Deploy the refactor in its own change set.
6. Property changes go in a subsequent deploy.

Constraints:

- Still in preview; the `--unstable=refactor` flag is mandatory and the
  behavior is subject to breaking changes.
- Environments bootstrapped before `cdk refactor` launched (Sept 2025)
  must be **re-bootstrapped** to pick up the new permissions before the
  command works.
- Stays within the same environment (account + region).
- Moves/renames only — property changes must be a separate deploy.
- `--dry-run` shows the proposed logical-ID mapping without applying it —
  use it to review before committing the change set.

### `overrideLogicalId`

When `cdk refactor` is not viable, set the logical ID explicitly:

```typescript
const bucket = new s3.Bucket(this, "NewId", { ... });
(bucket.node.defaultChild as s3.CfnBucket).overrideLogicalId("OldLogicalId");
```

Use sparingly — it creates a maintenance burden and bypasses CDK's
automatic ID generation.

### Prevention via tests

Lock the logical IDs of stateful resources with a unit test — see
[ID changes cause replacement → Prevention](critical-warnings.md#2-construct-id-changes-cause-replacement)
for the test pattern.

## Importing existing resources

### Read-only references (`from*` methods)

```typescript
const bucket = s3.Bucket.fromBucketName(this, "ImportedBucket", "my-bucket");
const vpc = ec2.Vpc.fromLookup(this, "ImportedVpc", { vpcId: "vpc-abc123" });
```

Constraints:

- `from*` references are read-only; CDK will not modify or delete them.
- `fromLookup` methods need explicit `env` on the stack (they make synth-
  time API calls). Commit `cdk.context.json`.

### Full adoption — `cdk import`

Adopt existing resources so CDK fully manages their lifecycle.

Interactive:

```bash
cdk import $STACK
```

Non-interactive (CI-friendly):

```bash
cdk import $STACK --record-resource-mapping mapping.json
# fill in physical IDs, then:
cdk import $STACK --resource-mapping mapping.json
```

Workflow:

1. Add the construct to CDK matching the existing resource's properties.
2. Run `cdk import`.
3. CloudFormation executes an import change set — no resource is created.

### CI-friendly — `--import-existing-resources`

For deploys that may need to adopt existing resources by name:

```bash
cdk deploy $STACK --import-existing-resources
```

Matches by **custom physical name** (explicit `bucketName`, `tableName`,
etc.). Auto-generated names cannot be matched. Mixed operations supported
(new + imported in one change set).

### Migration — `cdk migrate`

Generate CDK code from an existing CloudFormation stack, template file, or
live account scan:

```bash
cdk migrate --from-stack --stack-name $STACK_NAME
cdk migrate --from-path $TEMPLATE_FILE_PATH --stack-name $STACK
cdk migrate --from-scan --stack-name $STACK
```

Constraints:

- Output is **L1 only**. Refactor to L2/L3 incrementally afterward.
- One stack per invocation.
- Assets (inline code, S3 references, Docker images) must be handled
  manually.
- A `migrate.json` file is generated and is required for the first
  post-migration deploy.

### Post-import verification

1. `cdk drift $STACK` — confirm imported state matches CDK definition.
2. Lock logical IDs with unit tests where stateful resources are involved.
3. `cdk diff` — confirm no unexpected changes pending.

## Testing CDK infrastructure

### Fine-grained assertions

```typescript
import { Template } from "aws-cdk-lib/assertions";

const template = Template.fromStack(stack);

template.hasResourceProperties("AWS::SQS::Queue", {
  VisibilityTimeout: 300,
});
```

### Partial matching with `Match.*`

```typescript
import { Match, Template } from "aws-cdk-lib/assertions";

template.hasResourceProperties("AWS::Lambda::Function", {
  Runtime: Match.stringLikeRegexp("nodejs"),
  Environment: Match.objectLike({
    Variables: Match.objectLike({
      TABLE_NAME: Match.anyValue(),
    }),
  }),
});
```

### Snapshot tests (Loka default)

The Loka template uses `jest-cdk-snapshot`. Snapshot tests catch infra drift
between PRs:

```typescript
import "jest-cdk-snapshot";

test("ServiceStack snapshot matches", () => {
  expect(stack).toMatchCdkSnapshot({
    ignoreAssets: true,
    ignoreCurrentVersion: true,
    ignoreMetadata: true,
  });
});
```

Snapshot tests are necessary but not sufficient — they are brittle and hard
to review for security/compliance. Pair with `hasResourceProperties` for
critical resources.

### Logical-ID stability tests

Already shown above — assert critical IDs in a test so accidental renames
fail before deploy.

### Integration tests

For real-deploy verification:

```typescript
import { ExpectedResult, IntegTest } from "@aws-cdk/integ-tests-alpha";

const integ = new IntegTest(app, "MyIntegTest", {
  testCases: [stack],
});

integ.assertions
  .awsApiCall("DynamoDB", "DescribeTable", { TableName: "MyTable" })
  .assertAtPath("Table.TableStatus", ExpectedResult.stringLikeRegexp("ACTIVE"));
```

Integration tests run in a dedicated test account. Never against production.

## Application best practices

- **Make decisions at synth time** — use explicit `env` to enable
  synth-time logic.
- **Give every Lambda an explicit, expiring log group.** The `logRetention`
  prop is **deprecated** (since aws-cdk-lib 2.122.0) — it provisions a
  custom-resource Lambda with a broad IAM role (a cdk-nag finding) and will
  be removed in the next major. Instead create a `logs.LogGroup` with a
  `retention` and pass it via the `logGroup` prop:

  ```typescript
  import { LogGroup, RetentionDays } from "aws-cdk-lib/aws-logs";
  import { RemovalPolicy } from "aws-cdk-lib";

  const logGroup = new LogGroup(this, "FnLogs", {
    retention: RetentionDays.ONE_MONTH,
    removalPolicy: RemovalPolicy.DESTROY,
  });

  new lambda.Function(this, "Fn", { /* ... */ logGroup });
  ```

  Note: migrating an existing function from `logRetention` to `logGroup`
  changes the log group name (and forces a new group) — plan for it.
- **Separate stateful resources into their own stack** with
  `terminationProtection: true`.

Other rules (Loka tags, `grant*()`, no hardcoded physical names,
`cdk.context.json`, `process.env` only at App entry) live in
`SKILL.md` → "Security baseline" and
`patterns.md` → "Common anti-patterns".
