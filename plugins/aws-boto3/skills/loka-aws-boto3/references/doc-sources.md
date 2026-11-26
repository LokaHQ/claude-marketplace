# boto3 Documentation Sources

No `llms.txt` is available for boto3. Use targeted fetches from these sources.

## Base URL

```
https://docs.aws.amazon.com/boto3/latest/
```

## Per-Service API Reference

Every AWS service has a dedicated reference page:

```
https://docs.aws.amazon.com/boto3/latest/reference/services/{service-name}.html
```

### Commonly used services at Loka

| Service | URL suffix | Use case |
|---------|-----------|----------|
| S3 | `reference/services/s3.html` | Object storage |
| DynamoDB | `reference/services/dynamodb.html` | NoSQL database |
| Lambda | `reference/services/lambda.html` | Serverless functions |
| ECS | `reference/services/ecs.html` | Container orchestration |
| EC2 | `reference/services/ec2.html` | Virtual machines, VPCs |
| Bedrock | `reference/services/bedrock.html` | Foundation model management |
| Bedrock Runtime | `reference/services/bedrock-runtime.html` | Model invocation |
| Bedrock Agent | `reference/services/bedrock-agent.html` | Agent management |
| Bedrock Agent Runtime | `reference/services/bedrock-agent-runtime.html` | Agent invocation |
| Bedrock AgentCore | `reference/services/bedrock-agentcore.html` | AgentCore services |
| SageMaker | `reference/services/sagemaker.html` | ML platform |
| SageMaker Runtime | `reference/services/sagemaker-runtime.html` | Model invocation |
| IAM | `reference/services/iam.html` | Identity management |
| STS | `reference/services/sts.html` | Temporary credentials |
| Secrets Manager | `reference/services/secretsmanager.html` | Secret storage |
| SSM | `reference/services/ssm.html` | Parameter Store, Run Command |
| CloudWatch | `reference/services/cloudwatch.html` | Metrics, alarms |
| CloudWatch Logs | `reference/services/logs.html` | Log groups, streams |
| SQS | `reference/services/sqs.html` | Message queues |
| SNS | `reference/services/sns.html` | Pub/sub messaging |
| Step Functions | `reference/services/stepfunctions.html` | Workflow orchestration |
| EventBridge | `reference/services/events.html` | Event bus, rules |
| Route 53 | `reference/services/route53.html` | DNS |
| CloudFormation | `reference/services/cloudformation.html` | IaC stacks |
| ECR | `reference/services/ecr.html` | Container registry |
| EKS | `reference/services/eks.html` | Kubernetes |
| Cognito IDP | `reference/services/cognito-idp.html` | User pools |
| OpenSearch Serverless | `reference/services/opensearchserverless.html` | Vector search |
| OpenSearch Service | `reference/services/opensearch.html` | Search domains |
| Athena | `reference/services/athena.html` | SQL queries |
| Glue | `reference/services/glue.html` | ETL, Data Catalog |
| RDS | `reference/services/rds.html` | Relational databases |
| ElastiCache | `reference/services/elasticache.html` | Redis/Memcached |
| CloudFront | `reference/services/cloudfront.html` | CDN |
| API Gateway V2 | `reference/services/apigatewayv2.html` | HTTP APIs |
| Textract | `reference/services/textract.html` | Document extraction |
| Kinesis | `reference/services/kinesis.html` | Data streams |
| Lake Formation | `reference/services/lakeformation.html` | Data governance |
| Batch | `reference/services/batch.html` | Batch processing |

### Specific method reference

```
https://docs.aws.amazon.com/boto3/latest/reference/services/{service-name}/client/{method_name}.html
```

Example: `reference/services/s3/client/put_object.html`

## Developer Guide

```
https://docs.aws.amazon.com/boto3/latest/guide/{page}.html
```

| Topic | Page | When to fetch |
|-------|------|---------------|
| Configuration | `configuration.html` | SDK config, retries, timeouts |
| Credentials | `credentials.html` | Auth methods, profiles, IAM roles |
| Clients | `clients.html` | Low-level client usage |
| Resources | `resources.html` | High-level interface (deprecated for many services) |
| Sessions | `session.html` | Session management |
| Collections | `collections.html` | Resource collections |
| Paginators | `paginators.html` | Handling paginated results |
| Error handling | `error-handling.html` | Exception handling patterns |
| Retries | `retries.html` | Retry configuration |
| Events / Extensibility | `events.html` | Hooks and customization |

## Code Examples

```
https://docs.aws.amazon.com/boto3/latest/guide/examples.html
```

Per-service example pages exist for: S3, SQS, DynamoDB, EC2, CloudWatch, IAM, and more.
