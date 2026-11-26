# State backend

Scope: S3 remote state, native state locking, and the migration off DynamoDB. Not here: the rest of the repo layout (see `project-layout.md`), lock troubleshooting and force-unlock (see `terraform-safety.md`), cross-account state (see `multi-account.md`).

## backend.tf

Empty S3 backend — all configuration arrives from `config/<env>/<region>.hcl` at `terraform init` time, which is what lets one root module serve every environment.

```hcl
terraform {
  backend "s3" {}
}
```

## config/<env>/<region>.hcl

```hcl
bucket       = "<project>-terraform-state"
key          = "<env>/<region>/terraform.tfstate"
region       = "<region>"
encrypt      = true
use_lockfile = true
```

Initialize with:

```bash
terraform init -backend-config=config/<env>/<region>.hcl
```

## State locking

Use **`use_lockfile = true`** — S3 native locking, built on S3 conditional writes. It needs no second service, no table to provision, and no separate IAM surface.

- Requires Terraform **>= 1.10** (introduced), generally available in **1.11**. Our `~> 1.15.0` baseline is well clear of both.
- The lock is an object beside the state: for key `dev/us-east-1/terraform.tfstate` the lock is `dev/us-east-1/terraform.tfstate.tflock`.
- Enable **bucket versioning**. It is not required by the locking mechanism, but it is the only path back from an accidental state deletion or a bad write.

`dynamodb_table` is **deprecated, not removed.** Terraform still accepts it and emits a warning, so an existing project keeps working:

```
The parameter "dynamodb_table" is deprecated. Use parameter "use_lockfile" instead.
```

No removal version has been announced, so never name one. Recommend migrating.

### IAM for the CI/deploy role

`s3:DeleteObject` on the `.tflock` object is the one people forget. Without it the first run leaves a lock behind and every run after it hangs.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "StateBucketList",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::<project>-terraform-state",
      "Condition": { "StringLike": { "s3:prefix": ["<env>/*"] } }
    },
    {
      "Sid": "StateObject",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject"],
      "Resource": "arn:aws:s3:::<project>-terraform-state/<env>/*/terraform.tfstate"
    },
    {
      "Sid": "StateLockfile",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::<project>-terraform-state/<env>/*/terraform.tfstate.tflock"
    }
  ]
}
```

If the bucket uses SSE-KMS with a customer-managed key, the role also needs `kms:Encrypt`, `kms:Decrypt`, and `kms:GenerateDataKey` on that key, and the key policy must allow the role. That is ordinary S3+KMS behaviour rather than anything specific to the backend.

## Migrating an existing project off DynamoDB

Terraform acquires locks from **both** sources when `dynamodb_table` and `use_lockfile` are set together. That overlap is what makes a rolling migration safe: an operator still on the old config cannot collide with one already on the new config. HashiCorp documents the coexistence guarantee but publishes no step-by-step, so treat the sequence below as Loka's procedure.

1. Grant the CI/dev role `s3:GetObject`, `s3:PutObject`, and `s3:DeleteObject` on `<key>.tflock`. Do this **before** touching any config.
2. Add `use_lockfile = true` to every `config/<env>/<region>.hcl`, **keeping `dynamodb_table`**.
3. Re-init every environment and have every operator do the same:
   ```bash
   terraform init -reconfigure -backend-config=config/<env>/<region>.hcl
   ```
   Use `-reconfigure`, not `-migrate-state`. The bucket and key are unchanged, so there is no state to move — `-reconfigure` just accepts the new backend settings without prompting.
4. Run one `plan` per environment. The deprecation warning should be the only new output and no lock errors should appear.
5. Once every operator and pipeline is on the dual config, drop `dynamodb_table` and `init -reconfigure` again.
6. Confirm the DynamoDB table holds no live lock items, then delete it along with the Terraform resource that manages it.

Do not skip step 5's "everyone first" condition. If one laptop is still on a DynamoDB-only config after the table is gone, that operator runs unlocked against shared state.

## OpenTofu

`use_lockfile = true` requires **OpenTofu >= 1.10.0**. On 1.9.x and earlier `tofu init` fails with an unsupported-argument error, so check the project's version before changing its backend config.

Unlike Terraform, OpenTofu has **not** deprecated `dynamodb_table` — its docs state that both locking mechanisms are fully supported with no plans to deprecate either. Migrating an OpenTofu project is therefore a cleanup, not a fix for a deprecation warning, and there is no warning to point at when justifying it.

The dual-lock migration works the same way: with both set, OpenTofu acquires the S3 lock first and then the DynamoDB lock, treating the lock as held only when both succeed.

One caveat if a project points its S3 backend at a non-AWS S3-compatible endpoint (R2, MinIO, Ceph): there is an open OpenTofu bug where `use_lockfile` can 412 against the lock it just created and never release it. It has not been reported against real AWS S3.

## Where state lives

One bucket per account, same name pattern in each. See `multi-account.md` for the trade-offs against a single centralized bucket and for the cross-account bucket policy.
