# Terraform safety reference

Scope: why the operational rules exist, and the procedures too long for SKILL.md — stale locks, formatting policy, plan artifacts, temp-file hygiene. Not here: the canonical validation command sequence, which lives in SKILL.md → *Operate an existing project*. Do not restate it here; two copies is how the `-no-color` typo got in last time.

## Why never pipe through head/tail

When you pipe `terragrunt plan` or `terraform plan` through `head`, `tail`, `less`, or anything else that closes the pipe early, the process receives SIGPIPE and dies mid-execution. If it held a state lock at that moment, the lock stays. Every teammate running plan or apply against that state is blocked until someone force-unlocks.

```bash
# Do not do this
terragrunt plan | head -50       # kills process, orphans state lock
terraform plan | tail -20        # same problem
```

Save to a file and read the file instead. `-no-color` (single dash — it is a Terraform flag, not a GNU long option) keeps ANSI escapes out of the saved output.

## Mutating commands

`apply` and `destroy` change live infrastructure. Do not run them unless the user asked for that specific action in that specific environment. "Fix the drift" is not authorization to apply.

Always plan first and let the user read the plan. Let plan and apply run to completion — use a generous timeout rather than interrupting, and allow graceful termination if you must stop one.

## Formatting: check before write

Formatting checks are **read-only by default**. Reviewing a repo, validating a change, or running in CI must not rewrite the user's files.

```bash
terraform fmt -check -diff -recursive
```

- `-check` reports without writing. `-diff` prints the actual change. **`-check` alone prints only filenames** — you need both to tell the user what is wrong.
- Exit codes matter for CI and for deciding what to do next:

  | Code | Meaning | Action |
  |---|---|---|
  | `0` | Formatted correctly | Nothing to do |
  | `1` | Bad command-line flags | Fix the invocation |
  | `2` | Diagnostics — the file does not parse | A human needs to fix the HCL; formatting cannot proceed |
  | `3` | `-check` set and files need formatting | Fixable with `terraform fmt -recursive` |

Only run the writing formatter — `terraform fmt -recursive` — when the user asked you to change formatting, or as the explicit fix step after a failed check.

## Plan files and plan output

### Reproducible plan to apply

A plain `apply` after a reviewed `plan` recalculates the plan. What the user approved is not necessarily what gets applied. For any authorized apply, save the plan and apply that exact file:

```bash
terraform plan -var-file=config/prod/us-east-1.tfvars -out=tfplan.binary
terraform show -no-color tfplan.binary        # what the user reviews
terraform apply tfplan.binary                 # no -var, no -var-file, no -auto-approve
```

Delete the plan file once it has been applied or abandoned, and keep it out of git:

```bash
trap 'rm -f tfplan.binary' EXIT INT TERM     # or rm -f it explicitly once applied
```

Add `*.tfplan`, `tfplan.binary`, and `.planfile` to `.gitignore`. A plan file is short-lived by design — it is only valid against the state it was generated from, and it holds secrets in cleartext, so a stale one on disk is pure risk.

- The plan file records the input variables along with the planned changes, so the tfvars do not need re-supplying — and must not be.
- On Terraform >= 1.11 (our baseline), passing `-var`, `-var-file`, or `TF_VAR_*` alongside a saved plan is **ignored with a warning**, not rejected. Older 1.10 hard-errored. Either way the plan file's values win, so never pass them and never rely on the behaviour.
- `-auto-approve` is a no-op once a plan file is passed — handing over the file *is* the approval. Passing both signals a misunderstanding worth correcting.
- `terraform show -json tfplan.binary` is the machine-readable form for policy checks. It renders sensitive values in plain text.

### Plan artifacts are sensitive

> If your plan includes any sort of sensitive data, even if obscured in Terraform's terminal output, it will be saved in cleartext in the plan file.

That applies to the binary plan file and to any text or JSON render of it. Consequences:

- Do not paste plan contents into commit messages, PR descriptions, comments, issues, chat, or any external service. Share by path with teammates who already have equivalent access.
- Do not commit plan files or saved plan output.
- Do not upload a plan file as a long-retention or public CI artifact. If one must cross jobs, use short `retention-days` and treat it as a secret.

## Temp-file hygiene

Never write plan output to a fixed path like `/tmp/plan-output.txt`. Two concurrent runs overwrite each other, and the file outlives the task with sensitive contents in it.

Create a unique file with restrictive permissions, tell the user the path while they need it, and remove it when the task ends:

```bash
set -euo pipefail

umask 077
plan_txt="$(mktemp "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/tfplan.XXXXXXXX")"
trap 'rm -f "$plan_txt"' EXIT INT TERM

terraform plan -no-color 2>&1 | tee "$plan_txt"
# tell the user: "full plan saved to $plan_txt"
```

Use an explicit template with a directory prefix. Bare `mktemp -t foo` means different things on BSD/macOS (filename prefix) and GNU (deprecated template mode); `mktemp "$DIR/prefix.XXXXXXXX"` behaves the same everywhere. `RUNNER_TEMP` is the right base inside GitHub Actions; `TMPDIR` covers macOS local dev.

The lifecycle rule is *report while it exists, delete at end of task, never leave it across sessions* — not "delete immediately", which would defeat the point of saving it.

## State lock management

### Checking for an existing lock

Query S3 directly rather than running plan, which would itself try to take the lock:

```bash
aws s3api head-object \
  --bucket <state-bucket> \
  --key <state-path>.tflock
```

If the object exists, someone holds the lock. Find out who and when before touching it.

### Force-unlocking a stale lock

Only when you are certain the locking process has terminated and will not resume. If someone's apply is still running, force-unlocking corrupts state.

A failed plan or apply prints a `Lock Info` block with `ID`, `Path`, `Operation`, `Who`, and `Created`.

1. Read the error output from the failed command.
2. Extract the `ID` **verbatim** from `Lock Info`. Never invent or guess a lock ID.
3. Show the user the full `Lock Info` — especially `Who`, `Operation`, and `Created` — and ask for explicit confirmation.
4. Only after they confirm:
   ```bash
   terragrunt force-unlock <ID-from-Lock-Info>
   ```

If the error output is not available, run the failed command again to capture it. Do not proceed from a guessed ID. When in doubt, escalate to the team.

## OpenTofu projects

Terragrunt finds the tofu binary through `TG_TF_PATH`:

```bash
TG_TF_PATH=$(which tofu) terragrunt init
TG_TF_PATH=$(which tofu) terragrunt plan
```

The path varies by project — check the version manager config (`.mise.toml`, `.tool-versions`) or ask a teammate. OpenTofu also lags Terraform on some backend features; see `state-backend.md#opentofu` before changing backend configuration in an OpenTofu project.

Every rule above applies unchanged: no piping through head/tail, save plan output to a unique file, let commands finish.
