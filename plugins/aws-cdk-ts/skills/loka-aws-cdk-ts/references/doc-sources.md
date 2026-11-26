# CDK Documentation Sources

No `llms.txt`. Use targeted fetches. Source-of-truth order is in
`SKILL.md` → Overview.

## API Reference (per-module)

Each `aws-cdk-lib` submodule has a readme page with constructs, examples, and properties:

```
https://docs.aws.amazon.com/cdk/api/v2/docs/aws-cdk-lib.{module}-readme.html
```

### Commonly used modules at Loka

| Module | URL suffix | Use case |
|--------|-----------|----------|
| Core | `aws-cdk-lib-readme.html` | Stacks, Apps, Tags, Aspects, CfnOutput |
| EC2 / VPC | `aws-cdk-lib.aws_ec2-readme.html` | VPCs, subnets, security groups, instances |
| ECS | `aws-cdk-lib.aws_ecs-readme.html` | ECS clusters, task definitions, services |
| ECS Patterns | `aws-cdk-lib.aws_ecs_patterns-readme.html` | ALB Fargate, NLB Fargate, Queue processing |
| Lambda | `aws-cdk-lib.aws_lambda-readme.html` | Functions, layers, event sources |
| S3 | `aws-cdk-lib.aws_s3-readme.html` | Buckets, lifecycle, notifications |
| RDS | `aws-cdk-lib.aws_rds-readme.html` | Databases, clusters, proxies |
| DynamoDB | `aws-cdk-lib.aws_dynamodb-readme.html` | Tables, GSIs, streams |
| IAM | `aws-cdk-lib.aws_iam-readme.html` | Roles, policies, service principals |
| Cognito | `aws-cdk-lib.aws_cognito-readme.html` | User pools, identity pools |
| API Gateway | `aws-cdk-lib.aws_apigateway-readme.html` | REST APIs |
| API Gateway v2 | `aws-cdk-lib.aws_apigatewayv2-readme.html` | HTTP/WebSocket APIs |
| Route 53 | `aws-cdk-lib.aws_route53-readme.html` | Hosted zones, DNS records |
| CloudFront | `aws-cdk-lib.aws_cloudfront-readme.html` | Distributions, behaviors |
| SQS | `aws-cdk-lib.aws_sqs-readme.html` | Queues, dead-letter queues |
| SNS | `aws-cdk-lib.aws_sns-readme.html` | Topics, subscriptions |
| Step Functions | `aws-cdk-lib.aws_stepfunctions-readme.html` | State machines |
| Step Functions Tasks | `aws-cdk-lib.aws_stepfunctions_tasks-readme.html` | Task integrations |
| EventBridge | `aws-cdk-lib.aws_events-readme.html` | Rules, event buses |
| EventBridge Targets | `aws-cdk-lib.aws_events_targets-readme.html` | Rule targets |
| CloudWatch | `aws-cdk-lib.aws_cloudwatch-readme.html` | Alarms, dashboards, metrics |
| Secrets Manager | `aws-cdk-lib.aws_secretsmanager-readme.html` | Secrets |
| SSM | `aws-cdk-lib.aws_ssm-readme.html` | Parameters |
| ECR | `aws-cdk-lib.aws_ecr-readme.html` | Repositories |
| ECR Assets | `aws-cdk-lib.aws_ecr_assets-readme.html` | Docker image assets |
| ElastiCache | `aws-cdk-lib.aws_elasticache-readme.html` | Redis/Memcached |
| OpenSearch | `aws-cdk-lib.aws_opensearchservice-readme.html` | Domains |
| Bedrock | `aws-cdk-lib.aws_bedrock-readme.html` | Foundation models (L1 only) |
| SageMaker | `aws-cdk-lib.aws_sagemaker-readme.html` | Endpoints, models |
| EKS | `aws-cdk-lib.aws_eks-readme.html` | Kubernetes clusters |
| CDK Pipelines | `aws-cdk-lib.pipelines-readme.html` | CI/CD for CDK apps |
| Custom Resources | `aws-cdk-lib.custom_resources-readme.html` | Provider framework |

### Specific class reference

For a specific construct class:
```
https://docs.aws.amazon.com/cdk/api/v2/docs/aws-cdk-lib.aws_{service}.{ClassName}.html
```

Example: `aws-cdk-lib.aws_s3.Bucket.html`

## Developer Guide

```
https://docs.aws.amazon.com/cdk/v2/guide/{page}.html
```

| Topic | Page | When to fetch |
|-------|------|---------------|
| Home | `home.html` | CDK overview |
| Getting started | `getting-started.html` | Project setup |
| Core concepts | `core-concepts.html` | Constructs, stacks, apps |
| Stacks | `stacks.html` | Stack configuration |
| Constructs | `constructs.html` | Construct levels (L1/L2/L3) |
| Environments | `environments.html` | Account/region targeting |
| Bootstrapping | `bootstrapping.html` | CDK bootstrap setup |
| Assets | `assets.html` | S3/Docker asset handling |
| Permissions | `permissions.html` | IAM grant patterns |
| Best practices | `best-practices.html` | Production patterns |
| CDK Pipelines | `cdk-pipeline.html` | CI/CD deployment |
| Testing | `testing.html` | Unit/integration tests |
| Troubleshooting | `troubleshooting.html` | Common errors |

Use these pages when the task is about:

- project setup and bootstrapping
- environment selection
- assets and bundling behavior
- permissions patterns
- CDK testing guidance
- CLI troubleshooting

## CLI Reference

```
https://docs.aws.amazon.com/cdk/v2/guide/ref-cli-cmd-{command}.html
```

Key commands: `init`, `synth`, `deploy`, `diff`, `destroy`, `bootstrap`, `watch`, `ls`, `doctor`

For Loka-standard repo scaffolding, prefer the aws-cdk-claude-code-template over AWS `cdk init` output. Use CLI docs to verify command behavior, not to decide the repo layout.

## Third-party

| Resource | URL | Notes |
|----------|-----|-------|
| Construct Hub | `https://constructs.dev/` | Community constructs registry |
| CDK Patterns | `https://cdkpatterns.com/` | Architecture patterns |
| aws-cdk GitHub | `https://github.com/aws/aws-cdk` | Source, issues, RFCs |
