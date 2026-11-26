---
name: loka-aws-boto3
description: "Ground-truth documentation and best-practice patterns for AWS SDK for Python (boto3). Use when the user needs to interact with any AWS service from Python using boto3 — creating clients, calling API operations, handling responses, pagination, error handling, or configuring sessions/credentials. Trigger on: 'boto3', 'botocore', 'boto3.client', 'boto3.resource', 'boto3.Session', 'aws sdk python', or any Python code importing 'boto3' or 'botocore'. Also trigger when writing Python code that interacts with AWS services like S3, DynamoDB, Lambda, Bedrock, SageMaker, SQS, SNS, ECS, EC2, IAM, Secrets Manager, SSM, CloudWatch, Step Functions, EventBridge, etc."
---

# AWS SDK for Python (boto3)

## Overview

This skill provides ground-truth documentation and patterns for boto3 — the AWS SDK for Python. boto3 is the primary tool for interacting with AWS services from Python at Loka, used in Lambda functions, ECS containers, SageMaker jobs, Strands agent tools, and backend services.

**Key principle**: boto3 has two interface levels — **clients** (low-level, 1:1 with AWS API) and **resources** (high-level, object-oriented). Prefer clients for most work; resources are deprecated for many services.

## Quick Start

1. Identify which AWS service(s) the user needs to interact with.
2. Fetch the service-specific API reference from `references/doc-sources.md`.
3. Verify method names, parameters, and response shapes against the fetched docs.
4. Write idiomatic Python following the patterns in `references/patterns.md`.

## Documentation Fetch Strategy

boto3 does not publish `llms.txt`. Use targeted fetches of per-service API pages.

### For service-specific questions

Every AWS service has a dedicated boto3 reference page:
```
https://docs.aws.amazon.com/boto3/latest/reference/services/{service-name}.html
```

Each service page contains:
- **Client** — All API operations with request/response shapes
- **Paginators** — For paginated list operations
- **Waiters** — For polling until a condition is met
- **Service Resource** — High-level OOP interface (where available, increasingly deprecated)

### For specific client methods

Fetch the service page, then find the operation. The pattern for direct method links:
```
https://docs.aws.amazon.com/boto3/latest/reference/services/{service-name}/client/{method_name}.html
```

### For SDK concepts (sessions, credentials, config)

```
https://docs.aws.amazon.com/boto3/latest/guide/{topic}.html
```

See `references/doc-sources.md` for the complete URL catalog.

## Workflow

### 1) Identify the boto3 service client needed

Map the user's requirement to a boto3 service name. Common mappings:

| AWS Service | boto3 client name |
|-------------|------------------|
| S3 | `s3` |
| DynamoDB | `dynamodb` |
| Lambda | `lambda` |
| ECS | `ecs` |
| EC2 | `ec2` |
| Bedrock | `bedrock` |
| Bedrock Runtime | `bedrock-runtime` |
| Bedrock Agent | `bedrock-agent` |
| Bedrock Agent Runtime | `bedrock-agent-runtime` |
| Bedrock AgentCore | `bedrock-agentcore` |
| SageMaker | `sagemaker` |
| SageMaker Runtime | `sagemaker-runtime` |
| IAM | `iam` |
| STS | `sts` |
| Secrets Manager | `secretsmanager` |
| SSM Parameter Store | `ssm` |
| CloudWatch | `cloudwatch` |
| CloudWatch Logs | `logs` |
| SQS | `sqs` |
| SNS | `sns` |
| Step Functions | `stepfunctions` |
| EventBridge | `events` |
| Route 53 | `route53` |
| CloudFormation | `cloudformation` |
| ECR | `ecr` |
| EKS | `eks` |
| Cognito Identity Provider | `cognito-idp` |
| OpenSearch Serverless | `opensearchserverless` |
| OpenSearch Service | `opensearch` |
| Athena | `athena` |
| Glue | `glue` |
| RDS | `rds` |
| ElastiCache | `elasticache` |
| CloudFront | `cloudfront` |
| API Gateway V2 | `apigatewayv2` |
| Textract | `textract` |
| Kinesis | `kinesis` |

### 2) Fetch the service API docs

- Fetch the service reference page to verify method names and parameter shapes
- **Do not guess parameter names** — boto3 uses PascalCase for parameters (not snake_case), and the names often differ from what you'd expect
- Check if the operation supports pagination (look for `can_paginate()`)

### 3) Write idiomatic Python

Follow the patterns in `references/patterns.md`:
- Use `boto3.client()` over `boto3.resource()` for new code
- Always handle `ClientError` from botocore
- Use paginators for list operations
- Use waiters for async operations

### 4) Validate

- Verify all API method names are exact (case-sensitive, PascalCase params)
- Check response structure — boto3 returns dicts, not objects
- Ensure error handling covers common cases (throttling, not-found, access-denied)
- Check if the region matters for the service (some are global, most are regional)

## Code Generation Guardrails

- **Always verify method names and parameters against fetched docs** — boto3 param names are PascalCase and often non-obvious (e.g., `TableName` not `table_name`, `FunctionName` not `function_name`)
- **Response shapes are dicts** — always check the exact response key names in the docs
- **Use `botocore.exceptions.ClientError`** for error handling, not generic exceptions
- **Never hardcode credentials** — use environment variables, IAM roles, or AWS profiles
- **Use `boto3.Session`** when you need explicit credential/region control
- **Use paginators** for any list/describe operation that might return more than one page
- **Type hints**: Use `mypy-boto3-{service}` stub packages for type checking, but don't import them at runtime
- **Thread safety**: boto3 clients are thread-safe; sessions are NOT. Create one client and share it across threads.

## Resources

### references/
- `references/doc-sources.md` — URL catalog for boto3 documentation
- `references/patterns.md` — Loka-standard boto3 Python patterns and conventions
