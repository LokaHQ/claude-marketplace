# Loka AWS CDK Template Blueprint — `poc` Pattern

This reference describes the **`poc` project pattern**: the file layout of
Loka's `aws-cdk-claude-code-template` repository as it ships (the repository
itself is private, so build from this map when you can't clone it). Use it for
single-domain, single-account CDK projects.

For multi-domain or multi-account work, use the `scaled` pattern instead —
see [`scaled-blueprint.md`](scaled-blueprint.md). See `SKILL.md` →
"Bootstrap path → Choose a pattern" for the decision rule.

## Top-level intent

The template is opinionated about repo bootstrap, not just CDK code:

- Yarn classic package management
- strict TypeScript settings
- `oxlint` and `oxfmt`
- CI that runs lint, format, compile, synth, and tests
- snapshot-based infrastructure regression tests
- a direct-deploy stack plus an optional CDK pipeline stack

## File-by-file map

### `package.json`

- Declares CDK, constructs, TypeScript, Jest, and formatting/linting dependencies
- Defines the standard repo scripts:
  - `compile`
  - `deploy`
  - `diff`
  - `synth`
  - `lint`
  - `lint:fix`
  - `fmt`
  - `fmt:fix`
  - `test`
  - `test:fix`
- Pins engine expectations for Node, Yarn, and package manager behavior

### `tsconfig.json`

- Uses a strict compiler setup
- Keeps `noEmit: true`
- Includes `src/**/*.ts` and `test/**/*.ts` (both are type-checked by `yarn compile`)
- Excludes `cdk.out` and dependency folders

### `cdk.json`

- Uses `tsx src/main.ts` as the app command
- Disables telemetry and version reporting
- Enables a large set of modern feature flags
- Narrows `cdk watch` to source files

### `.npmrc`

- Forces engine checks

### `.oxfmtrc.json`

- Defines import grouping and formatting width

### `.gitignore`

- Keeps generated CDK output, node modules, and local build artifacts out of source control

### `.github/workflows/ci.yaml`

- Runs on PRs and pushes to `main`
- Uses a pinned Node setup
- Installs with `yarn install --frozen-lockfile`
- Runs lint, fmt, compile, synth, and test
- Fails if template `FIXME` markers remain after bootstrap

### `.github/dependabot.yaml`

- Updates GitHub Actions and npm dependencies weekly
- Groups CDK-related updates together
- Groups Jest-related updates together

### `.github/CODEOWNERS`

- Establishes ownership from day one
- Must be customized for the real owning team

### `src/main.ts`

- Creates the CDK `App`
- Ships with two labelled deployment options — **Option A** (direct deploy,
  no pipeline) and **Option B** (CDK Pipelines / CodePipeline). Delete the
  one that is not needed during bootstrap.
- Contains commented-out `DataStack` wiring that is activated when the
  project owns persistent data

### `src/stack.ts`

- Defines the primary application stack (stateless)
- Class is named `FIXMEProjectStack` — rename to `<YourProject>Stack`
  during bootstrap; the CI FIXME check will catch any missed renames
- Starts with the mandatory Loka tag set (all values are FIXME placeholders)

### `src/data-stack.ts` (stub — activate when persistent data is involved)

- Ships as a ready-to-use stub; no need to create from scratch.
- Activate by uncommenting the `DataStack` import and wiring in
  `src/main.ts`.
- Required as soon as the project owns any persistent data — RDS,
  DynamoDB, S3, ElastiCache, KMS, Secrets Manager, EFS, OpenSearch.
- Stateful resources NEVER live in `src/stack.ts`. Splitting from day one
  lets you destroy and recreate the stateless side without data loss.
- Uses `terminationProtection: true` (unconditional) and a `retainData`
  prop that controls `removalPolicy` (`RETAIN` for staging/prod, `DESTROY`
  for dev/poc).
- Exposes resources as `readonly` properties; `src/stack.ts` consumes
  them via props. See
  [`patterns.md` → Stateful vs stateless split](patterns.md#stateful-vs-stateless-split).

### `src/pipeline/codepipeline.ts`

- Defines a `PipelineStage` wrapper and a `CodePipelineStack`
- All project-specific values (`branch`, `githubRepository`, `connectionArn`,
  `pipelineName`, tags) are FIXME-marked and caught by the CI check
- Uses a GitHub source via an AWS CodeConnections (formerly CodeStar)
  connection
- `crossAccountKeys: false` (single-account; set `true` for multi-account), `selfMutation: true`, `AMAZON_LINUX_2023_5` build image

### `test/main.test.ts`

- Uses `jest-cdk-snapshot`
- Snapshots the application stack and the pipeline stack

## Bootstrap rules

When scaffolding from the template:

- Replace all FIXME placeholders — `git grep FIXME -- src/ test/ .github/ package.json` must return empty before merging (`scaled/` is excluded; see `references/critical-warnings.md` § 5)
- The class name `FIXMEProjectStack` in `src/stack.ts` contains "FIXME" intentionally so the CI check catches any missed renames
- **Always delete `scaled/`** on a `poc` bootstrap (`rm -rf scaled/`) — it is only used by the `scaled` pattern and must not ship in a poc repo
- Choose one deployment mode in `src/main.ts` (Option A or Option B) and delete the other, including its import
- Omit the pipeline files and imports if the user does not want CI/CD infrastructure yet
- Activate `src/data-stack.ts` only if the project owns persistent data; delete it if not needed
- For the `scaled` pattern, copy from the `scaled/` skeleton directory (`cp -r scaled/config scaled/pipeline scaled/lib src/`) instead of generating files from scratch — see `SKILL.md` → Step 3b
- Keep the README intentionally short; it is a bootstrap, not the final project documentation

## Retrofit guidance

Use this blueprint as a target state, not as a mandate to rewrite everything. For an existing repo, prioritize:

1. CI and package scripts
2. `cdk.json` and TypeScript strictness
3. stack naming and tagging hygiene
4. snapshot testing and subnet guardrails
5. optional pipeline alignment
