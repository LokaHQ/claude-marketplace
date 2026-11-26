# Critical Warnings — Data-Destroying and Stack-Wedging Failures

These six failure modes either lose data, wedge a stack, or block the CI
gate. Recognize them before acting; recover with the documented procedure
rather than improvising.

## Contents

1. [Deadly embrace (cross-stack reference deadlock)](#1-deadly-embrace-cross-stack-reference-deadlock)
2. [Construct ID changes cause replacement](#2-construct-id-changes-cause-replacement)
3. [UPDATE_ROLLBACK_FAILED — stack wedged](#3-update_rollback_failed--stack-wedged)
4. [Non-empty S3 bucket persists after destroy](#4-non-empty-s3-bucket-persists-after-destroy)
5. [Loka FIXME placeholders block CI](#5-loka-fixme-placeholders-block-ci)
6. [CDK bootstrap stack deletion](#6-cdk-bootstrap-stack-deletion)

## 1. Deadly embrace (cross-stack reference deadlock)

### Symptom

```
Export cannot be deleted while it is in use by another stack.
```

Stack A exports a value that Stack B imports. Removing either side fails:
CloudFormation MUST NOT delete an export while another stack imports it.

### Two-deploy fix

This MUST be done in exactly two deployments.

**Deploy 1 — decouple the consumer:**

1. In the consuming stack (B), remove the `Fn.importValue` or cross-stack
   reference. Replace with a hardcoded value, SSM lookup, or other
   mechanism.
2. In the producing stack (A), keep the export alive during transition:

   ```typescript
   this.exportValue(resource.resourceArn);
   ```

3. Deploy both stacks.

**Deploy 2 — remove the export:**

1. In the producing stack (A), remove the `this.exportValue()` call.
2. Deploy again.

You MUST NOT attempt to remove the export and the import in a single
deployment.

### Prevention

- Prefer passing constructs via stack props in the same app rather than
  exporting/importing.
- For decoupled apps, use SSM Parameter Store for late-binding.

---

## 2. Construct ID changes cause replacement

### Symptom

`cdk diff` shows:

```
[-] AWS::DynamoDB::Table MyTable
[+] AWS::DynamoDB::Table MyRenamedTable
```

or "requires replacement" annotations on properties.

### Cause

The CloudFormation logical ID is derived from the construct ID and path.
Renaming or moving a construct changes its logical ID, which CloudFormation
treats as delete + create. For stateful resources (DynamoDB tables, S3
buckets, KMS keys, RDS instances) this is **data loss**.

### Detection

Run `cdk diff` before every deploy. Look for `[-]` markers and "requires
replacement" annotations. MUST NOT deploy when a stateful resource shows
replacement unless the replacement is intentional and data has been backed
up.

### Recovery (if you already renamed without thinking)

Either:

1. Revert the rename and use `cdk refactor --unstable=refactor` for moves
   and renames, then deploy the refactor in its own change set.
2. Or set the original logical ID explicitly:

   ```typescript
   const bucket = new s3.Bucket(this, "NewId", { ... });
   (bucket.node.defaultChild as s3.CfnBucket).overrideLogicalId(
     "OriginalLogicalId"
   );
   ```

3. Or use `'Default'` as the child ID when extracting an inline resource into
   an L3 wrapper:

   ```typescript
   // Was: new s3.Bucket(this, 'MyBucket', { ... })
   // Now wrap it but keep the same logical ID:
   class MyConstruct extends Construct {
     constructor(scope: Construct, id: string) {
       super(scope, id);
       new s3.Bucket(this, "Default", { ... });
     }
   }
   new MyConstruct(this, "MyBucket");
   ```

### Prevention

- Don't hardcode physical names. Let CloudFormation generate unique names
  so replacement is at least possible if needed.
- Isolate stateful resources in their own stack with `RETAIN` and
  `terminationProtection: true`.
- Lock logical IDs of stateful resources with a unit test:

  ```typescript
  test("DynamoDB table logical ID is stable", () => {
    const template = Template.fromStack(stack);
    const tables = template.findResources("AWS::DynamoDB::Table");
    expect(Object.keys(tables)).toContain("ExpectedLogicalId");
  });
  ```

- `cdk diff` in CI on PRs that touch infra.

---

## 3. UPDATE_ROLLBACK_FAILED — stack wedged

### Symptom

CloudFormation status is `UPDATE_ROLLBACK_FAILED`. Any further deploy
returns the same status; the stack cannot move.

### Root causes

- A resource was deleted out-of-band (e.g., manually in the console).
- Insufficient IAM permissions for the rollback operation.
- Service quota exceeded during rollback.
- Resource operation timed out.

### Recovery

**Standard rollback:**

```bash
cdk rollback $STACK
```

**Orphan a specific resource** (the resource is removed from stack state
without attempting delete or update — use when a resource was deleted
out-of-band):

```bash
cdk rollback $STACK --orphan $LOGICAL_ID
```

**Force rollback:**

```bash
cdk rollback $STACK --force
```

### Post-recovery

1. `cdk diff $STACK` to understand the current drift.
2. Fix the root cause: restore deleted resources, fix IAM, request quota
   increase.
3. Redeploy: `cdk deploy $STACK`.

Don't leave a stack in a recovered-but-drifted state.

---

## 4. Non-empty S3 bucket persists after destroy

### Symptom

`cdk destroy` succeeds, then the next `cdk deploy` fails with "bucket
already exists" — or the bucket simply remains in the account, accruing
cost.

### Cause

`removalPolicy: cdk.RemovalPolicy.DESTROY` does NOT empty the bucket.
CloudFormation cannot delete a non-empty bucket. Versioned buckets are
worse — delete markers and non-current object versions persist even after
the visible objects are gone.

### Fix

```typescript
new s3.Bucket(this, "DevBucket", {
  removalPolicy: cdk.RemovalPolicy.DESTROY,
  autoDeleteObjects: true,
});
```

`autoDeleteObjects` installs a custom-resource Lambda that empties the
bucket (including all object versions and delete markers) before
CloudFormation deletes the bucket.

### Guidance

- `autoDeleteObjects: true` is for **dev and test stacks only**.
- Production buckets keep `removalPolicy: RETAIN` (the default).
- If `autoDeleteObjects: true` was ever deployed and you now want to keep
  the bucket, change to `RETAIN` and `autoDeleteObjects: false` and deploy;
  the bucket survives the stack going away.

---

## 5. Loka FIXME placeholders block CI

### Symptom

The template's CI job fails before any test runs:

```
FIXME placeholder found in src/stack.ts
```

### Cause

`aws-cdk-claude-code-template` ships with `FIXME` markers in `package.json`,
`src/main.ts`, `src/stack.ts`, `src/pipeline/codepipeline.ts`, and the test
files. A CI step greps for `FIXME` and fails if any remain. The `scaled/`
directory is intentionally excluded from the CI check — it ships as a
bootstrap skeleton and is expected to contain FIXME placeholders.

### Fix

After bootstrap:

```bash
git grep FIXME -- src/ test/ .github/ package.json
```

Replace every match with the real project name, team, repo slug, stack ID,
or pipeline name. Real placeholders you don't have a value for yet
(e.g., CodeConnections connection ARN) MUST become explicit named placeholders the
user has to supply — not `FIXME`.

### Prevention

- Do this as the first step of bootstrap, before adding any new code.
- Include the grep in the local checks before pushing the bootstrap commit.

---

## 6. CDK bootstrap stack deletion

### Symptom

Deployments suddenly fail with "bootstrap version not found" or similar
SSM-parameter errors. Investigation reveals the `CDKToolkit` stack is gone.

### Cause

Someone deleted the `CDKToolkit` CloudFormation stack — usually thinking it
was unused. It is the foundation for every CDK deploy in that
account+region.

### Recovery

```bash
cdk bootstrap aws://$ACCOUNT/$REGION
```

If the org uses custom qualifier, permissions boundary, or template, re-run
with the same flags.

### Prevention

- Enable termination protection on the `CDKToolkit` stack.
- Document in the project README that the stack MUST NOT be deleted.
- Use a custom `--qualifier` only when you actually need multiple
  independent CDK environments in the same account+region.
