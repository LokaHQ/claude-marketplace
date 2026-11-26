# Troubleshooting — Synth, Deploy, Credentials, V1→V2, and Loka Tooling

Error → cause → fix tables. Cross-references to
`references/critical-warnings.md` for the destroy-data items.

## Synth-time failures

### Cannot find module (TypeScript, synth time)

`cdk synth` fails with `Cannot find module` before producing a template.

**Diagnostic flow:**

1. Run `npx tsc --noEmit`.
   - If `tsc` fails, the problem is in your TS project. Check `tsconfig.json`
     paths/rootDir/typeRoots, missing `yarn install`, duplicate `aws-cdk-lib`
     (`npm ls aws-cdk-lib`), stale `node_modules`
     (`rm -rf node_modules && yarn install`).
   - If `tsc` succeeds, the problem is in how CDK runs the app. Go to step 2.

2. Check `cdk.json` `app`. The Loka template uses `"app": "tsx src/main.ts"`.
   - If your repo uses compiled JS (`node bin/app.js`): ensure `outDir`
     matches the path in `cdk.json`; delete stale `.js` files
     (`rm -rf cdk.out dist && yarn build && yarn synth`).
   - If using `tsx`: confirm the file path; verify `tsx` is installed.
   - Monorepo: verify hoisting; pnpm needs `shamefully-hoist=true`.

**Prevention:**

- Prefer `tsx` over `ts-node` (the Loka template default — native path-alias
  support, faster startup).
- `yarn install --frozen-lockfile` as the first CI step.
- `aws-cdk` CLI pinned as a dev dependency, invoked via `npx cdk` or `yarn`
  scripts.

### Asset errors

| Error                   | Cause                                       | Fix                                                                                              |
| ----------------------- | ------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| `CannotFindAsset`       | Asset path does not exist at synth time     | Use `path.join(__dirname, ...)` relative to the source file, not the working directory          |
| `FailedToBundleAsset`   | Bundling command failed (often: Docker)     | Ensure Docker is running; for Lambda + esbuild, `yarn add -D esbuild` to skip Docker fallback   |
| `AssetBuildFailed`      | esbuild or Docker build returned non-zero   | Run the bundling command manually outside CDK to see the real error                              |
| `AssetPublishFailed`    | Upload to bootstrap bucket / ECR failed     | Verify the CDK publishing role's permissions; re-bootstrap if needed                             |

### AppRequired

```
--app is required either in command-line, in cdk.json, or in ~/.cdk.json
```

Add to `cdk.json` (Loka template default):

```json
{
  "app": "tsx src/main.ts"
}
```

### Annotation errors

An Aspect or construct called `Annotations.of(node).addError()`. Common
sources: `cdk-nag`, custom Aspects, built-in CDK warnings promoted by
`--strict`.

Fix the underlying issue first. Only suppress when the pattern is
intentional AND documented:

```typescript
NagSuppressions.addResourceSuppressions(myBucket, [
  { id: "AwsSolutions-S1", reason: "Access logs not required for ephemeral dev bucket" },
]);
```

Never suppress without a reason.

### Concurrent lock

```
Cannot lock cdk.out: file is locked by another process
```

Single build:

```bash
rm -rf cdk.out
```

Parallel CI (different build IDs hitting the same checkout):

```bash
cdk synth --output ./cdk.out.$BUILD_ID
```

### Dependency cycle

```
Error: 'StackA' depends on 'StackB' depends on 'StackA'
```

Fixes (try in order):

1. Extract the shared resource into a third stack; both consumers depend on
   it (one-way).
2. Use SSM for late-binding so the synth-time dependency disappears:

   ```typescript
   // Producer
   new ssm.StringParameter(this, "Param", {
     parameterName: "/app/resource-arn",
     stringValue: resource.resourceArn,
   });

   // Consumer
   const arn = ssm.StringParameter.valueForStringParameter(
     this,
     "/app/resource-arn",
   );
   ```

3. Pass raw ARN strings instead of construct references when the full object
   is not needed.

**Design rule:** props flow one way, producer → consumer. No reverse refs.

### No stacks matched

```
No stacks match the name(s) $STACK
```

CDK selects stacks by **logical ID** (the second arg to `new Stack(...)`),
not the CloudFormation stack name. List them:

```bash
cdk list
```

Deploy options:

```bash
cdk deploy $STACK_LOGICAL_ID
cdk deploy "Prefix*"
cdk deploy --all
```

---

## Deploy-time failures

### DeployFailed / DeploymentError

The CDK CLI summary is almost never the root cause. Query failed
CloudFormation events:

```bash
aws cloudformation describe-stack-events \
  --stack-name $STACK \
  --query "StackEvents[?contains(ResourceStatus,'FAILED')]"
```

Then:

```bash
cdk deploy $STACK --verbose
```

Diagnosis checklist:

1. Read `ResourceStatusReason` from the failed event.
2. Map the logical ID back to your CDK construct.
3. Classify: `DeployFailed` (CFN resource-level), `DeploymentError`
   (asset/IAM before CFN), `EarlyValidationFailure` (e.g., bootstrap
   version).
4. For `DeployFailed`: fix the resource config or IAM permissions.
5. For `DeploymentError`: check asset paths, Docker, publishing role.
6. For `EarlyValidationFailure`: check bootstrap version, env, CLI version.

### Deadly embrace / UPDATE_ROLLBACK_FAILED / S3 destroy

See `references/critical-warnings.md`.

### Lambda Cannot find module at runtime

This is a deploy-time-deployable but invoke-time failure. The function
deploys; invocation fails:

```
Cannot find module 'index'
Cannot find module 'aws-sdk'
Runtime.ImportModuleError: No module named 'requests'
```

Causes and fixes:

- Wrong handler value: must match `<file>.<exportedSymbol>`, e.g.,
  `handler: 'index.handler'`.
- `aws-sdk` v2 was removed from Node 18+ Lambda runtimes. Migrate to v3:
  `import { S3Client } from "@aws-sdk/client-s3"`. Remove
  `externalModules: ['aws-sdk']` from bundling.
- Python deps not bundled: use `PythonFunction` from
  `@aws-cdk/aws-lambda-python-alpha`, which runs `pip install`
  automatically.

### API Gateway multi-stage conflicts

`RestApi` creates a default `Deployment` and `Stage` automatically. Adding
extra `Stage` objects without disabling the default causes conflicts.

```typescript
const api = new apigateway.RestApi(this, "Api", { deploy: false });
// define resources and methods
const deployment = new apigateway.Deployment(this, "Deployment", { api });
new apigateway.Stage(this, "Dev", { deployment, stageName: "dev" });
new apigateway.Stage(this, "Prod", { deployment, stageName: "prod" });
```

---

## Credentials and environment

### NoCredentials / ExpiredToken / AssumeRoleFailed

| Error                    | Meaning                                                        |
| ------------------------ | -------------------------------------------------------------- |
| `NoCredentials`          | No AWS credentials in the environment                          |
| `ExpiredToken`           | Credentials exist but the session expired                      |
| `AssumeRoleFailed`       | Found creds but cannot assume the CDK bootstrap role           |
| `AssumeRoleExpiredToken` | Token expired during a role-assumption chain                   |

Diagnose first:

```bash
aws sts get-caller-identity
cdk doctor
```

Common fixes:

- Wrong profile: `cdk deploy $STACK --profile $PROFILE` or
  `export AWS_PROFILE=$PROFILE`.
- Expired SSO: `aws sso login --profile $PROFILE`.
- Missing `sts:AssumeRole` on bootstrap roles: verify the trust policy on
  the bootstrap roles allows your identity.

### BootstrapVersionValidation

- Re-bootstrap: `cdk bootstrap aws://$ACCOUNT/$REGION`.
- Match `--qualifier` if you use a custom one.
- Grant `ssm:GetParameter` on `/cdk-bootstrap/$QUALIFIER/version` to the
  deploying role.
- Pin `aws-cdk` as a dev dependency so the CLI version tracks the library.

### UnresolvedAccount

```
Cannot determine account/region; context providers need concrete values
```

Context providers (`Vpc.fromLookup`, etc.) need a concrete environment.
Env-agnostic stacks cannot use them.

```typescript
new MyStack(app, "MyStack", {
  env: {
    account: process.env.CDK_DEFAULT_ACCOUNT,
    region: process.env.CDK_DEFAULT_REGION,
  },
});
```

Commit `cdk.context.json` so synth is reproducible without live API calls.

Alternatives when explicit env is impossible:

- `ec2.Vpc.fromVpcAttributes()` with explicit IDs.
- SSM Parameter Store lookups at deploy time.

### Account/Region tokens

`stack.account` and `stack.region` return **Tokens** when the stack is
env-agnostic. This will silently fail:

```typescript
if (stack.region === "us-east-1") {
  // NEVER matches — stack.region is a Token like ${Token[AWS.Region.1234]}
}
```

Tokens resolve at deploy time, not synth time. Set explicit `env` so
synth-time conditionals work, or use `CfnCondition` for deploy-time
branching.

---

## V1 → V2 migration traps

### V1 import paths

```
Cannot find module '@aws-cdk/aws-ec2'
Cannot find module '@aws-cdk/aws-s3'
Cannot find module '@aws-cdk/core'
```

CDK v2 consolidated all `@aws-cdk/*` packages into `aws-cdk-lib`:

```typescript
// Wrong (v1)
import * as ec2 from "@aws-cdk/aws-ec2";
import * as s3 from "@aws-cdk/aws-s3";
import { Construct } from "@aws-cdk/core";

// Correct (v2)
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as s3 from "aws-cdk-lib/aws-s3";
import { Construct } from "constructs";
```

Remove all `@aws-cdk/*` packages from `package.json` and depend on
`aws-cdk-lib`.

### Wrong Construct import

```
Argument of type 'this' is not assignable to parameter of type 'Construct'
```

Same name, different package:

```typescript
// Wrong
import { Construct } from "aws-cdk-lib";
import { Construct } from "@aws-cdk/core";

// Correct
import { Construct } from "constructs";
```

`constructs` must be listed as a dependency.

### Duplicate aws-cdk-lib

```
Argument of type 'Bucket' is not assignable to parameter of type 'IBucket'
```

TypeScript treats two copies of the same class declaration as nominally
distinct (private members differ).

Diagnose:

```bash
npm ls aws-cdk-lib
```

If multiple versions appear, you have duplicates. Fixes:

1. Make `aws-cdk-lib` and `constructs` **peer dependencies** in shared
   construct libraries.
2. `npm dedupe` or `yarn dedupe`.
3. In monorepos, hoist `aws-cdk-lib` to the root workspace.
4. Verify with `npm ls aws-cdk-lib` — only one copy should appear.

---

## Loka tooling failures

### oxlint fails

The Loka template uses `oxlint`. Run the fixer first:

```bash
yarn lint:fix
```

Common causes:

- Import order. The template's import groups: `constructs` → `aws-cdk-lib` →
  `aws-cdk-lib/*` → `@aws-cdk/*` → third-party → Node built-ins → local
  relative.
- Unused imports. Remove them; do not add `// eslint-disable` lines.

### oxfmt fails

```bash
yarn fmt:fix
```

`oxfmt` is the template's formatter. CI runs `yarn fmt` (check only), so a
mismatched local format fails the gate. Always run `fmt:fix` before
committing.

### jest-cdk-snapshot mismatch

A snapshot test failed. Read the diff carefully — this is the moment to
catch unintended replacements.

If the diff is expected:

```bash
yarn test:fix
```

If the diff includes `[-]` markers on stateful resources, do not update the
snapshot — fix the underlying logical ID change first (see
[ID changes cause replacement](critical-warnings.md#2-construct-id-changes-cause-replacement)).

### Subnet CIDR guardrail failed

The Loka template ships a baseline test for VPC subnet CIDRs to catch
destructive reorderings. If this test fails, the VPC subnet layout
changed in a way that would replace subnets and break running workloads.

Don't update the baseline. Investigate why the subnets reordered:

- A new subnet was added in the middle of the array.
- The AZ enumeration order changed.
- The `subnetConfiguration` order changed.

Move the new subnet to the end, or use `Vpc.fromVpcAttributes` for the
existing layout. If subnet replacement is genuinely intentional, do it in
its own deploy with downtime planned.

### FIXME placeholders block CI

See [FIXME placeholders](critical-warnings.md#5-loka-fixme-placeholders-block-ci).
