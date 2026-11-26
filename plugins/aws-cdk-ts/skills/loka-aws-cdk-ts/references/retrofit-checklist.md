# Retrofit Checklist for Existing CDK TypeScript Repos

Use this checklist when the user wants to align an existing repo with Loka's `aws-cdk-claude-code-template` instead of scaffolding a new one.

## Package and toolchain

- Does `package.json` use Yarn classic-friendly scripts for `lint`, `fmt`, `compile`, `synth`, and `test`?
- Are `oxlint` and `oxfmt` present, or is there an intentional repo-wide alternative?
- Is `.npmrc` enforcing engine checks?
- Is the Node engine compatible with the template toolchain?

## CDK config

- Does `cdk.json` run `tsx src/main.ts` or an equivalent explicit entrypoint?
- Are telemetry and version reporting disabled?
- Are the `cdk.json` feature flags reasonable? **Do not flip feature flags
  on an existing deployed repo to "modernize" it** — changing a flag can
  rename logical IDs and force replacement (data loss). New repos get the
  modern set; existing repos keep whatever they deployed with unless you
  `cdk diff` and accept the replacement consciously. (See
  `patterns.md` → "Feature-flag trap".)
- Does `cdk watch` ignore generated output and tests?

## TypeScript layout

- Is the repo using a clear `src/` entrypoint instead of a scattered bootstrap?
- Are imports aligned with the formatter/import-order rules?
- Are namespace imports used only when the existing repo style requires them?
- Are fake account IDs or regions embedded in examples or defaults?

## Stack conventions

- Are stack names and IDs meaningful and project-specific?
- Are required tags present, especially `Project`, `Team`, and repository metadata?
- Are removal policies explicit for stateful resources?
- Are cross-stack references passed through constructs/props instead of brittle exports when the stacks live in one app?

## Pipeline conventions

- Is there a real need for a CDK pipeline, or is direct deployment sufficient?
- If a pipeline exists, are repo, branch, and CodeConnections (CodeStar) connection values explicit and reviewable?
- Are pipeline tags applied?
- Are pipeline stages named intentionally instead of left generic?

## Testing and safety

- Does Jest synthesize the key stacks?
- Are snapshot tests in place for infra drift review?
- If the repo defines VPC subnets, does it have the subnet-CIDR baseline guardrail?
- Is snapshot refresh explicit instead of silently auto-updating in CI?
- Are logical IDs of stateful resources (DynamoDB, RDS, KMS, S3) locked
  with a unit test? (See
  [ID changes cause replacement](critical-warnings.md#2-construct-id-changes-cause-replacement).)
- Are stateful resources isolated in their own stack with
  `terminationProtection: true` and `removalPolicy: RETAIN`?
- Does each app split stateful from stateless using the `-data` suffix
  convention? (`<app>.stack.ts` stateless + `<app>-data.stack.ts`
  stateful for `scaled`; `src/stack.ts` + `src/data-stack.ts` for `poc`.
  See `patterns.md` → "Stateful vs stateless split".)

## CI and repo hygiene

- Does CI run lint, format, compile, synth, and tests?
- Does CI block leftover template placeholders such as `FIXME`?
- Are CODEOWNERS and Dependabot configured?
- Is the README customized for the actual project rather than the template instructions?
- Is `aws-cdk` pinned as a dev dependency and invoked via `npx cdk` /
  yarn scripts (never globally installed)?
- Is `cdk.context.json` committed?
- For repos using context providers (`Vpc.fromLookup`, etc.), is the
  stack `env` explicitly set?

## Safety wiring (opt-in upgrades)

These are not in the current Loka template but should be considered for
any production-grade repo. See `references/compliance-and-drift.md`.

- Is `cdk-nag` wired into the App? (`AwsSolutionsChecks` at minimum,
  HIPAA/NIST/PCI for regulated workloads.)
- Is `cdk synth --strict` (or `--strict` on every CLI call) used in CI?
- Is `cdk drift --fail` running on a schedule against deployed stacks?
- Is there a defense-in-depth security scanner (e.g., Checkov on
  `cdk.out`) as a second layer?
- Is OIDC used for CI/CD credentials instead of static IAM keys?
- Was the bootstrap stack created with `--custom-permissions-boundary` if
  the org requires one?

## Construct quality

- Are L2 constructs used by default? (See `references/construct-patterns.md`.)
- When L2 doesn't expose a property, does the code follow the escalation
  ladder (Mixin → `Cfn*PropsMixin` → `defaultChild` →
  `addPropertyOverride`) rather than jumping straight to overrides?
- Are physical resource names auto-generated where possible? (Hardcoded
  names block replacement and cause name-collision failures.)
- Are `grant*()` methods used instead of hand-written IAM policy
  statements?
- Are `CfnOutput` descriptions operational (telling the operator the next
  step) rather than just dumping the value?
- Are resources defined inline in the stack (one-offs) or as construct
  classes in `src/constructs/` (when reused)? `src/lib/` should hold
  cross-cutting code only — no per-resource files.

## Upgrade strategy

Prefer this order when implementing changes:

1. Non-functional repo hygiene: scripts, config, CI, placeholders.
2. Tests and regression guardrails (snapshots, subnet baseline,
   logical-ID locking).
3. Stack naming, tags, environment handling, `cdk.context.json`.
4. Safety wiring: cdk-nag in synth, `cdk drift` in CI, `--strict`.
5. Pipeline wiring.
6. Service-level construct refactors (use `cdk refactor` and `cdk diff`
   to catch unintended replacements).
