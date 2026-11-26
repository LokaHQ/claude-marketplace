# Loka CDK Scaled Project Blueprint

The `scaled` pattern is for multi-domain or multi-account CDK projects.
For single-domain, single-account repos use the `poc` pattern in
[`template-blueprint.md`](template-blueprint.md).

## When to choose `scaled`

Decision rule lives in `SKILL.md` → "Bootstrap path → Step 0: Choose a
pattern". Summary: pick `scaled` if the repo is multi-account,
multi-region, multi-domain, production-bound, owns foundational infra,
or needs an us-east-1 split. Otherwise pick `poc`. No automated
migration exists; bootstrap-time choice is sticky.

## Bootstrap from the skeleton — do not generate from scratch

The `aws-cdk-claude-code-template` repo ships a `scaled/` directory with pre-built
skeleton files for `config/`, `pipeline/`, and `lib/`. **Copy the skeleton
first, then fill in project values** — see `SKILL.md` → Step 3b for the
full command sequence. Only the domain-specific folders (`foundation/`,
`shared-resources/`, `global/`, `apps/<domain>/`, `constructs/`) require
manual creation; everything in `scaled/` is ready to copy.

## Three principles the layout enforces

1. **Constructs over stacks for reuse.** Reusable patterns are construct
   classes in `src/constructs/`. Stacks are deployment units, not reuse
   units.
2. **Stack boundaries follow lifecycles.** Things that deploy together
   live together; things that change at different rates live apart.
3. **Foundational infrastructure stands alone.** Network, DNS, base IAM
   change rarely and are consumed by many. They live in dedicated stacks,
   referenced — never owned by the things that depend on them.

## Directory layout

```
src/
  main.ts                            # App entry; reads config; instantiates PipelineStack
  config/
    index.ts                         # Config type + getConfig(envName)
    dev.ts                           # { aws, global, dns, githubRepo, ... }
    staging.ts
    prod.ts
  foundation/                        # Rarely-changing regional baseline
    network.stack.ts                 # NetworkStack — VPC, subnets, endpoints
    iam-baseline.stack.ts            # IamBaselineStack — base roles, boundaries
  shared-resources/                  # Cross-domain services in the workload region
    keys.stack.ts                    # KeysStack — shared KMS CMKs
    event-bus.stack.ts               # EventBusStack — EventBridge
    identity.stack.ts                # IdentityStack — shared Cognito user pool
  global/                            # us-east-1 / globally-scoped resources
    dns.stack.ts                     # DnsStack — Route53 hosted zones
    certificates.stack.ts            # CertificatesStack — ACM for CloudFront
    waf.stack.ts                     # WafStack — WebACL (scope: CLOUDFRONT)
  apps/                              # Business-domain application stacks (stateful/stateless split)
    biometrics/
      biometrics.stack.ts            # Stateless — Lambda, API Gateway, ECS
      biometrics-data.stack.ts       # Stateful — DynamoDB, S3 (see patterns.md)
    billing/
      billing.stack.ts
      billing-data.stack.ts
  constructs/                        # ALL reusable constructs, FLAT (no nesting)
    loka-data-bucket.ts              # Loka-flavored S3 default
    biometrics-api.ts                # Domain-local composition (consumed by 1 app is fine)
    base-construct.ts                # Optional shared base class
  lib/                               # Cross-cutting code ONLY — never per-resource
    tagging.ts                       # Mandatory-tag aspect
    naming.ts                        # name() / logical-ID helpers
    types.ts                         # AppContext, shared interfaces
  pipeline/
    pipeline.stack.ts                # PipelineStack — CodePipeline + stages
    application.stage.ts             # ApplicationStage — wraps all stacks per env
test/
  __snapshots__/
  foundation/
  shared-resources/
  global/
  apps/
```

### Folder-to-stack mapping

- Each `*.stack.ts` file exports **exactly one stack class**.
- Folders are grouping mechanisms — there is no fixed N:1 ratio. A
  folder may have 1, 2, or 3 stacks depending on lifecycle.
- App folders split stateful and stateless resources into two stacks by
  default — `<app>.stack.ts` (stateless) and `<app>-data.stack.ts`
  (stateful). See
  [`patterns.md` → Stateful vs stateless split](patterns.md#stateful-vs-stateless-split).
- `apps/<domain>/` does NOT contain a nested `constructs/` directory.
  Domain-local compositions go in the top-level `src/constructs/`
  with a name that communicates the consumer (`biometrics-api.ts`).

## Stack categories

### `foundation/` — regional baseline

What goes in: VPC, subnets, NAT, route tables, VPC endpoints, transit
gateway attachments, base IAM roles, permission boundary policies, base
S3 logging bucket.

What stays out: anything that changes weekly; per-app resources;
anything global (DNS, CloudFront prerequisites).

Properties: `terminationProtection: true`, stateful resources use
`removalPolicy: RETAIN`. Foundation stacks are deployed once per
workload account and treated as long-lived.

### `shared-resources/` — cross-domain services

What goes in: shared EventBridge bus, shared Cognito user pool, shared
SQS queues, shared KMS CMKs (when not part of foundation), shared API
Gateway custom domain.

What stays out: domain-specific resources; foundation primitives.

Difference from foundation: shared-resources may evolve with product
needs and is consumed by multiple apps. Foundation is the rarely-
changing baseline.

### `global/` — us-east-1 / globally-scoped

What goes in: Route53 hosted zones (DNS is global by nature), ACM certs
for CloudFront (must be in us-east-1), WAF Web ACLs scoped to
CLOUDFRONT, CloudFront `EdgeFunction` (Lambda@Edge).

What stays out: anything that can be deployed regionally.

Required: `env.region: "us-east-1"` on every stack in this folder.
Bootstrap us-east-1 separately:
`cdk bootstrap aws://$ACCOUNT/us-east-1`.

### `apps/` — business-domain application stacks

One folder per business domain. Each folder owns one (or, for
state/lifecycle splits, a few) stacks. Apps consume foundation,
shared-resources, and global via props or lookups — they never produce
them.

### `pipeline/` — CDK Pipelines

`pipeline.stack.ts` defines the `CodePipeline`. `application.stage.ts`
defines the `Stage` that wraps all workload stacks for one
environment. `main.ts` instantiates exactly one `PipelineStack`; it
self-mutates and deploys all environments.

## Config layout — typed, env-keyed, no context flags

The skill's environment handling stays on `process.env.CDK_DEFAULT_*` at
the App entry point only. Everything downstream reads from typed config.

```ts
// src/config/index.ts
export type Environment = "dev" | "staging" | "prod";

export interface AwsEnvironment {
  readonly account: string;
  readonly region: string;
}

export interface DnsConfig {
  readonly zoneName: string;          // e.g. "dev.biometrics.loka.example"
  readonly subdomain: string;         // e.g. "api"
}

export interface EnvironmentConfig {
  readonly env: Environment;
  readonly aws: AwsEnvironment;       // workload region
  readonly global: AwsEnvironment;    // us-east-1 (same account or shared-services)
  readonly dns: DnsConfig;
  readonly githubRepo: string;
  readonly githubBranch: string;
  readonly connectionArn: string;
  readonly tags: {
    readonly Project: string;
    readonly Team: string;
    readonly GitRepository: string;
  };
  // Domain-specific knobs
  readonly biometrics: {
    readonly retainData: boolean;
    readonly minCapacity: number;
  };
}

export type Config = Record<Environment, EnvironmentConfig>;

import { dev } from "./dev";
import { staging } from "./staging";
import { prod } from "./prod";

export const config: Config = { dev, staging, prod };

export function getConfig(env: Environment): EnvironmentConfig {
  return config[env];
}
```

```ts
// src/config/dev.ts
import type { EnvironmentConfig } from "./index";

export const dev: EnvironmentConfig = {
  env: "dev",
  aws:    { account: "111111111111", region: "us-east-2" },
  global: { account: "111111111111", region: "us-east-1" },
  dns: { zoneName: "dev.biometrics.loka.example", subdomain: "api" },
  githubRepo: "loka/biometrics",
  githubBranch: "main",
  connectionArn:
    "arn:aws:codeconnections:us-east-2:111111111111:connection/__FIXME__",
  tags: { Project: "Biometrics", Team: "Platform", GitRepository: "loka/biometrics" },
  biometrics: { retainData: false, minCapacity: 1 },
};
```

Rules:

- **Static, deterministic**. No SSM lookups for env values at synth.
- **`process.env` reads only at `main.ts`**, never inside stacks or
  constructs. This is an AWS-documented anti-pattern.
- **CodeConnections (CodeStar) connection ARN goes in config**, not
  Secrets Manager. The ARN is not a secret; IAM trust gates access. New
  ARNs use the `arn:aws:codeconnections:...` prefix; legacy
  `codestar-connections` ARNs still resolve.
- **`account` is a string** (not a number) — CDK requires it that way.

## Cross-stack references — when to lookup, when to pass

### Default for hosted zones: `HostedZone.fromLookup()`

DNS lifecycle is decoupled from app lifecycle. Apps look the zone up at
synth time; they never own it.

```ts
// inside an app stack
const zone = HostedZone.fromLookup(this, "Zone", {
  domainName: props.dns.zoneName,
});

new ARecord(this, "ApiRecord", {
  zone,
  recordName: props.dns.subdomain,
  target: RecordTarget.fromAlias(new CloudFrontTarget(distribution)),
});
```

Required:

- The consuming stack has explicit `env.account` and `env.region` (lookup
  hits a live AWS API at synth time).
- `cdk.context.json` is committed so synth is reproducible without
  network access.
- The DNS stack must be deployed before the first synth of a consuming
  app.

Cross-account works the same way, but the lookup runs at synth time inside
the pipeline (tooling) account against the DNS account. Bootstrap the DNS
account so the tooling/pipeline account is trusted for lookups:
`cdk bootstrap --trust-for-lookup <pipeline-account> aws://<dns-account>/us-east-1`.
`--trust-for-lookup` is a `cdk bootstrap` flag (distinct from `--trust`,
which grants deploy permissions): it lets the named account synthesize
stacks that read context from this environment without granting deploy
rights. See
[construct-patterns.md → Importing existing resources](construct-patterns.md#importing-existing-resources).

### ACM cert and WAF Web ACL: pass by reference with `crossRegionReferences: true`

ACM certs aren't conveniently looked up by name; WAF Web ACLs aren't
either. Pass them as `IHostedZone`-style references via Stage props.

```ts
// application.stage.ts
const certificates = new CertificatesStack(this, "Certificates", {
  env: config.global,
  crossRegionReferences: true,
  hostedZoneName: config.dns.zoneName,
});

new BiometricsStack(this, "Biometrics", {
  env: config.aws,
  crossRegionReferences: true,         // because it imports the cert
  certificate: certificates.certificate,
  config: config.biometrics,
});
```

Required:

- `crossRegionReferences: true` on **both** the producer (global) and the
  consumer (regional) stacks.
- Both stacks need explicit `env.region` (env-agnostic stacks break the
  SSM-resolve token).
- Deletion order is load-bearing: destroy regional stacks before the
  global stack — the SSM strong-ref tag blocks otherwise.

### Same-app, same-region: pass via props

Foundation and shared-resources produce constructs that apps consume
directly. CDK creates the CFN export/import automatically.

```ts
// application.stage.ts
const network = new NetworkStack(this, "Network", { env: config.aws });
const keys    = new KeysStack(this, "Keys",       { env: config.aws });

new BiometricsStack(this, "Biometrics", {
  env: config.aws,
  vpc: network.vpc,
  dataKey: keys.dataKey,
  config: config.biometrics,
});
```

## Constructs

Construct rules are pattern-agnostic — see
[`patterns.md` → Construct organization](patterns.md#construct-organization--decision-tree).
Two scaled-specific notes:

- `src/constructs/` stays **flat**. No nested `constructs/` inside any
  `apps/<domain>/` folder.
- File name encodes the consumer when the construct is domain-local —
  `biometrics-api.ts`, not `apps/biometrics/constructs/api.ts`.

## Pipeline + Stage wiring

```ts
// src/pipeline/pipeline.stack.ts
import { Stack, type StackProps } from "aws-cdk-lib";
import { BuildSpec, LinuxBuildImage } from "aws-cdk-lib/aws-codebuild";
import {
  CodePipeline,
  CodePipelineSource,
  ManualApprovalStep,
  ShellStep,
} from "aws-cdk-lib/pipelines";
import { Construct } from "constructs";

import { config as allConfigs, type EnvironmentConfig } from "../config";
import { ApplicationStage } from "./application.stage";

export interface PipelineStackProps extends StackProps {
  readonly config: EnvironmentConfig;
}

export class PipelineStack extends Stack {
  constructor(scope: Construct, id: string, props: PipelineStackProps) {
    super(scope, id, props);

    const { config } = props;

    const source = CodePipelineSource.connection(
      config.githubRepo,
      config.githubBranch,
      { connectionArn: config.connectionArn },
    );

    const pipeline = new CodePipeline(this, "Pipeline", {
      pipelineName: `${config.tags.Project}Pipeline`,
      crossAccountKeys: true,              // required for multi-account
      synth: new ShellStep("Synth", {
        input: source,
        commands: ["yarn", "yarn run cdk synth"],
        primaryOutputDirectory: "cdk.out",
      }),
      codeBuildDefaults: {
        buildEnvironment: {
          buildImage: LinuxBuildImage.AMAZON_LINUX_2023_5,
        },
        partialBuildSpec: BuildSpec.fromObject({
          phases: {
            install: {
              "runtime-versions": {
                nodejs: "22.x",
              },
            },
          },
        }),
      },
      selfMutation: true,
    });

    pipeline.addStage(
      new ApplicationStage(this, "Dev", { config: allConfigs.dev }),
    );

    pipeline.addStage(
      new ApplicationStage(this, "Staging", { config: allConfigs.staging }),
      { pre: [new ManualApprovalStep("PromoteToStaging")] },
    );

    pipeline.addStage(
      new ApplicationStage(this, "Prod", { config: allConfigs.prod }),
      { pre: [new ManualApprovalStep("PromoteToProd")] },
    );
  }
}
```

```ts
// src/pipeline/application.stage.ts
import { Stage, type StageProps, Tags } from "aws-cdk-lib";
import { Construct } from "constructs";

import type { EnvironmentConfig } from "../config";
import { NetworkStack } from "../foundation/network.stack";
import { KeysStack } from "../shared-resources/keys.stack";
import { DnsStack } from "../global/dns.stack";
import { CertificatesStack } from "../global/certificates.stack";
import { BiometricsDataStack } from "../apps/biometrics/biometrics-data.stack";
import { BiometricsStack } from "../apps/biometrics/biometrics.stack";

export interface ApplicationStageProps extends StageProps {
  readonly config: EnvironmentConfig;
}

export class ApplicationStage extends Stage {
  constructor(scope: Construct, id: string, props: ApplicationStageProps) {
    super(scope, id, props);

    const { config } = props;

    // Foundation (regional)
    const network = new NetworkStack(this, "Network", { env: config.aws });

    // Shared resources (regional)
    const keys = new KeysStack(this, "Keys", { env: config.aws });

    // Global (us-east-1) — DNS owns the zone; certs reference it
    const dns = new DnsStack(this, "Dns", {
      env: config.global,
      zoneName: config.dns.zoneName,
    });

    const certificates = new CertificatesStack(this, "Certificates", {
      env: config.global,
      crossRegionReferences: true,
      hostedZone: dns.hostedZone,
      domainName: config.dns.zoneName,
    });

    // App — stateful first (data owns the bucket), then stateless (api)
    const biometricsData = new BiometricsDataStack(this, "BiometricsData", {
      env: config.aws,
      dataKey: keys.dataKey,
      retainData: config.biometrics.retainData,
    });

    new BiometricsStack(this, "Biometrics", {
      env: config.aws,
      crossRegionReferences: true,         // imports the cert
      vpc: network.vpc,
      dataBucket: biometricsData.dataBucket,
      certificate: certificates.certificate,
      dns: config.dns,                     // app uses HostedZone.fromLookup
      config: config.biometrics,
    });

    // Mandatory tags at Stage scope — every nested stack inherits.
    Tags.of(this).add("Project", config.tags.Project);
    Tags.of(this).add("Team", config.tags.Team);
    Tags.of(this).add("GitRepository", config.tags.GitRepository);
    Tags.of(this).add("Environment", config.env);
  }
}
```

```ts
// src/main.ts
import { App } from "aws-cdk-lib";

import { getConfig, type Environment } from "./config";
import { PipelineStack } from "./pipeline/pipeline.stack";

const envName = (process.env.CDK_ENV ?? "dev") as Environment;
const cfg = getConfig(envName);

const app = new App();

new PipelineStack(app, "BiometricsPipeline", {
  env: cfg.aws,
  config: cfg,
});
```

## Worked example — BioMetrics

A multi-account project with: VPC foundation, shared KMS, us-east-1
DNS+cert, and a `biometrics` app consuming all three.

### `src/global/dns.stack.ts`

Exposes `hostedZone: IHostedZone`. Creates a `PublicHostedZone` from
`props.zoneName` and a `CfnOutput` with the name servers (description:
"Set these NS records in the parent zone or registrar for the delegated
subdomain").

### `src/global/certificates.stack.ts`

Exposes `certificate: ICertificate`. Takes `hostedZone` and `domainName`
in props. Creates an `acm.Certificate` with
`subjectAlternativeNames: [\`*.${domainName}\`]` and
`validation: CertificateValidation.fromDns(props.hostedZone)`. (Note: do
NOT use `DnsValidatedCertificate` — it's deprecated.)

### `src/apps/biometrics/biometrics-data.stack.ts` (stateful)

Owns the persistent resources. `terminationProtection: true` and
`removalPolicy: RETAIN`. Exposes the bucket as a `readonly` property.

```ts
import { Stack, type StackProps } from "aws-cdk-lib";
import type { IKey } from "aws-cdk-lib/aws-kms";
import { Construct } from "constructs";

import { LokaDataBucket } from "../../constructs/loka-data-bucket";

export interface BiometricsDataStackProps extends StackProps {
  readonly dataKey: IKey;
  readonly retainData: boolean;
}

export class BiometricsDataStack extends Stack {
  public readonly dataBucket: LokaDataBucket;

  constructor(scope: Construct, id: string, props: BiometricsDataStackProps) {
    super(scope, id, { ...props, terminationProtection: true });

    this.dataBucket = new LokaDataBucket(this, "Data", {
      encryptionKey: props.dataKey,
      retainOnDelete: props.retainData,
    });
  }
}
```

### `src/apps/biometrics/biometrics.stack.ts` (stateless)

Consumes the bucket from `BiometricsDataStack` via props. Safe to
destroy and recreate without touching the data.

```ts
import { Stack, type StackProps } from "aws-cdk-lib";
import type { IVpc } from "aws-cdk-lib/aws-ec2";
import type { IBucket } from "aws-cdk-lib/aws-s3";
import type { ICertificate } from "aws-cdk-lib/aws-certificatemanager";
import { HostedZone, ARecord, RecordTarget } from "aws-cdk-lib/aws-route53";
import { CloudFrontTarget } from "aws-cdk-lib/aws-route53-targets";
import { Construct } from "constructs";

import type { DnsConfig } from "../../config";

export interface BiometricsStackProps extends StackProps {
  readonly vpc: IVpc;
  readonly dataBucket: IBucket;
  readonly certificate: ICertificate;
  readonly dns: DnsConfig;
  // Stateless stack takes only stateless knobs; `retainData` is a
  // data-stack concern and is consumed by BiometricsDataStack, not here.
  readonly config: { readonly minCapacity: number };
}

export class BiometricsStack extends Stack {
  constructor(scope: Construct, id: string, props: BiometricsStackProps) {
    super(scope, id, props);

    // ... Lambda / API Gateway / CloudFront wiring; reads from props.dataBucket ...
    // props.dataBucket.grantRead(myLambda);

    // DNS — hosted zone is in the global stack, look it up
    const zone = HostedZone.fromLookup(this, "Zone", {
      domainName: props.dns.zoneName,
    });

    new ARecord(this, "ApiRecord", {
      zone,
      recordName: props.dns.subdomain,
      target: RecordTarget.fromAlias(new CloudFrontTarget(distribution)),
    });
  }
}
```

## Naming conventions

| Element                  | Convention                                                     | Example                         |
| ------------------------ | -------------------------------------------------------------- | ------------------------------- |
| Stack class              | PascalCase noun ending in `Stack`                              | `NetworkStack`, `BiometricsStack` |
| Stack ID (in CDK)        | PascalCase, no env suffix (env is the Stage ID)                | `Biometrics`, `Network`         |
| Stage ID                 | PascalCase env name                                            | `Dev`, `Staging`, `Prod`        |
| Stack file               | kebab-case + `.stack.ts`                                       | `network.stack.ts`              |
| Construct class          | PascalCase noun (Loka prefix for the Loka-flavored ones)       | `LokaDataBucket`, `BiometricsApi` |
| Construct file           | kebab-case                                                     | `loka-data-bucket.ts`           |
| CloudFormation logical ID | Short, descriptive, no type suffix, no redundant prefix       | `Vpc` (not `EKSVPC`)            |
| Stage file               | `application.stage.ts`                                         | n/a                             |
| Pipeline file            | `pipeline.stack.ts`                                            | n/a                             |

## CODEOWNERS — per-folder ownership

A `scaled` repo has natural ownership boundaries that the folder structure
expresses. Set `.github/CODEOWNERS` so PRs touching foundational or shared
infrastructure require approval from the owning team, while app-specific
changes route to the app's team.

Recommended template — replace the team handles with the real ones for the
project:

```
# .github/CODEOWNERS — scaled pattern
# Order matters: later patterns override earlier ones.

# Default: platform/devops owns anything not matched below.
*                            @loka/platform

# Foundational and shared infrastructure (platform-owned).
/src/foundation/             @loka/platform
/src/shared-resources/       @loka/platform
/src/global/                 @loka/platform
/src/pipeline/               @loka/platform
/src/lib/                    @loka/platform
/src/config/                 @loka/platform

# Reusable constructs — shared but app teams may extend.
/src/constructs/             @loka/platform

# App stacks — each domain owned by its team.
/src/apps/biometrics/        @loka/biometrics-team
/src/apps/billing/           @loka/billing-team

# CI and tooling — platform-owned, with security review on workflow changes.
/.github/workflows/          @loka/platform @loka/security
/cdk.json                    @loka/platform
/package.json                @loka/platform

# Test snapshots: code owner is whoever owns the corresponding source.
# (No explicit rule — they inherit from the source-side rules.)
```

Rules: team handles only (never individuals), platform team owns
anything not explicitly assigned, new `apps/<domain>/` folders need a new
CODEOWNERS line. For `poc`, the default repo-wide CODEOWNERS shipped by
the template is fine — don't over-engineer ownership in a single-domain
repo.

## Validation checklist

Before merging a new scaled-pattern repo:

- [ ] `src/config/<env>.ts` exists for every environment with `account`,
      `region`, and `global` (us-east-1).
- [ ] Any `process.env` read (`CDK_ENV`, `CDK_DEFAULT_*`) happens **only**
      in `src/main.ts`, never inside stacks or constructs.
- [ ] Every consuming stack has explicit `env`. No env-agnostic stacks.
- [ ] Stacks in `global/` have `env.region: "us-east-1"`.
- [ ] Stacks that import from `global/` have `crossRegionReferences: true`.
- [ ] `cdk.context.json` is committed (required for `fromLookup` calls).
- [ ] us-east-1 has been bootstrapped:
      `cdk bootstrap aws://$ACCOUNT/us-east-1`.
- [ ] Workload accounts bootstrapped with `--trust <pipeline-account>` and
      `--cloudformation-execution-policies`.
- [ ] Foundation stacks have `terminationProtection: true` on stateful
      sub-stacks.
- [ ] `src/lib/` contains zero per-resource files (only tagging, naming,
      types, aspects, base classes).
- [ ] `src/apps/<domain>/` does NOT contain a nested `constructs/`
      directory.
- [ ] Each app folder has the stateful/stateless split:
      `<app>.stack.ts` + `<app>-data.stack.ts`. Stateful stack has
      `terminationProtection: true` and exposes resources as readonly
      properties.
- [ ] The `CodePipeline` sets `crossAccountKeys: true` and
      `selfMutation: true` (both required for multi-account self-mutating
      pipelines). Workload accounts bootstrapped with `--trust` the
      pipeline account.
- [ ] Stacks that deploy Lambdas / log groups set an explicit `logGroup`
      with a `retention` (not the deprecated `logRetention` prop).
- [ ] Resources that should page someone have CloudWatch alarms wired to
      a per-environment SNS topic.
- [ ] Snapshot tests exist for the pipeline stack and each stack class.
- [ ] `.github/CODEOWNERS` has per-folder ownership rules (platform team
      owns `foundation/`, `shared-resources/`, `global/`, `pipeline/`,
      `lib/`, `config/`; each app folder owned by its team).
- [ ] No `FIXME` placeholders left after bootstrap.

## When NOT to use this pattern

- Single-domain throwaway spike — use `poc`.
- Single-account, single-env CDK starter for a one-engineer project — use
  `poc`.
- A library of constructs published to npm — use a different layout
  (one package, no stacks).

## See also

- [`template-blueprint.md`](template-blueprint.md) — the `poc` pattern
- [`construct-patterns.md`](construct-patterns.md) — L1/L2/L3 ladder, cross-stack refs, importing existing resources
- [`critical-warnings.md`](critical-warnings.md) — deadly embrace, replacement, rollback, S3 destroy
- [`patterns.md`](patterns.md) — Loka TypeScript conventions
