# boto3 Python Patterns — Loka Conventions

Standard patterns used in Loka Python projects that interact with AWS services.

## Client Creation

```python
import boto3

# Simple — uses default session (env vars, IAM role, or profile)
s3_client = boto3.client("s3")

# Explicit region
bedrock_client = boto3.client("bedrock-runtime", region_name="us-east-1")

# Explicit session (when you need credential control)
session = boto3.Session(profile_name="loka-dev", region_name="us-east-1")
dynamodb_client = session.client("dynamodb")
```

## Error Handling

Always catch `ClientError` with error code checking:

```python
from botocore.exceptions import ClientError

try:
    response = s3_client.get_object(Bucket="my-bucket", Key="data.json")
except ClientError as e:
    error_code = e.response["Error"]["Code"]
    if error_code == "NoSuchKey":
        logger.warning("Object not found: %s", key)
        return None
    elif error_code == "AccessDenied":
        logger.error("Permission denied for bucket: %s", bucket)
        raise
    else:
        raise
```

Common error codes to handle:
| Service | Error Code | Meaning |
|---------|-----------|---------|
| S3 | `NoSuchKey`, `NoSuchBucket` | Object/bucket not found |
| DynamoDB | `ConditionalCheckFailedException` | Condition expression failed |
| DynamoDB | `ProvisionedThroughputExceededException` | Throttled |
| Lambda | `ResourceNotFoundException` | Function not found |
| SQS | `QueueDoesNotExist` | Queue not found |
| Any | `ThrottlingException`, `TooManyRequestsException` | Rate limited |
| Any | `AccessDeniedException` | Missing IAM permissions |
| Bedrock | `ModelTimeoutException` | Model inference timeout |
| Bedrock | `ThrottlingException` | Token bucket exhausted |

## Pagination

Never assume a single API call returns all results. Use paginators:

```python
# Good — handles pagination automatically
paginator = s3_client.get_paginator("list_objects_v2")
for page in paginator.paginate(Bucket="my-bucket", Prefix="data/"):
    for obj in page.get("Contents", []):
        process(obj["Key"])

# With filtering (server-side via JMESPath)
paginator = iam_client.get_paginator("list_roles")
for page in paginator.paginate(
    PaginationConfig={"MaxItems": 100, "PageSize": 50}
):
    for role in page["Roles"]:
        print(role["RoleName"])
```

## Waiters

For operations that are eventually consistent:

```python
# Wait for a DynamoDB table to become active
dynamodb_client.create_table(...)
waiter = dynamodb_client.get_waiter("table_exists")
waiter.wait(TableName="my-table", WaiterConfig={"Delay": 5, "MaxAttempts": 25})

# Wait for an ECS service to stabilize
ecs_client.update_service(...)
waiter = ecs_client.get_waiter("services_stable")
waiter.wait(cluster="my-cluster", services=["my-service"])
```

## Bedrock Runtime — Model Invocation

```python
import json

bedrock_runtime = boto3.client("bedrock-runtime", region_name="us-east-1")

# Converse API (recommended — unified across models)
response = bedrock_runtime.converse(
    modelId="anthropic.claude-sonnet-4-20250514",
    messages=[
        {
            "role": "user",
            "content": [{"text": "Explain RAG in one sentence."}],
        }
    ],
    inferenceConfig={
        "maxTokens": 512,
        "temperature": 0.0,
    },
)
answer = response["output"]["message"]["content"][0]["text"]

# Streaming variant
response = bedrock_runtime.converse_stream(
    modelId="anthropic.claude-sonnet-4-20250514",
    messages=[...],
)
for event in response["stream"]:
    if "contentBlockDelta" in event:
        print(event["contentBlockDelta"]["delta"]["text"], end="")
```

## S3 Operations

```python
# Upload with metadata
s3_client.put_object(
    Bucket="my-bucket",
    Key="data/output.json",
    Body=json.dumps(data),
    ContentType="application/json",
    Metadata={"processed-by": "pipeline-v2"},
)

# Download to memory
response = s3_client.get_object(Bucket="my-bucket", Key="data/input.json")
data = json.loads(response["Body"].read())

# Generate presigned URL
url = s3_client.generate_presigned_url(
    "get_object",
    Params={"Bucket": "my-bucket", "Key": "report.pdf"},
    ExpiresIn=3600,
)
```

## DynamoDB Operations

```python
dynamodb = boto3.resource("dynamodb")  # Resource is still good for DynamoDB
table = dynamodb.Table("my-table")

# Put item
table.put_item(Item={"pk": "user#123", "sk": "profile", "name": "Alice"})

# Get item
response = table.get_item(Key={"pk": "user#123", "sk": "profile"})
item = response.get("Item")

# Query with key condition
response = table.query(
    KeyConditionExpression=Key("pk").eq("user#123") & Key("sk").begins_with("order#"),
    Limit=25,
)
items = response["Items"]

# For DynamoDB, import Key and Attr from conditions
from boto3.dynamodb.conditions import Key, Attr
```

## SQS Pattern

```python
# Send message
sqs_client.send_message(
    QueueUrl=queue_url,
    MessageBody=json.dumps(payload),
    MessageGroupId="default",  # for FIFO queues
)

# Receive and process (Lambda-style, or polling)
response = sqs_client.receive_message(
    QueueUrl=queue_url,
    MaxNumberOfMessages=10,
    WaitTimeSeconds=20,  # long polling
)
for msg in response.get("Messages", []):
    process(json.loads(msg["Body"]))
    sqs_client.delete_message(
        QueueUrl=queue_url,
        ReceiptHandle=msg["ReceiptHandle"],
    )
```

## Lambda Invocation

```python
lambda_client = boto3.client("lambda")

# Synchronous invocation
response = lambda_client.invoke(
    FunctionName="my-function",
    InvocationType="RequestResponse",
    Payload=json.dumps({"key": "value"}),
)
result = json.loads(response["Payload"].read())

# Async invocation (fire-and-forget)
lambda_client.invoke(
    FunctionName="my-function",
    InvocationType="Event",
    Payload=json.dumps({"key": "value"}),
)
```

## Session and Credential Patterns

```python
# Assume role (cross-account)
sts_client = boto3.client("sts")
assumed = sts_client.assume_role(
    RoleArn="arn:aws:iam::123456789012:role/CrossAccountRole",
    RoleSessionName="loka-session",
)
session = boto3.Session(
    aws_access_key_id=assumed["Credentials"]["AccessKeyId"],
    aws_secret_access_key=assumed["Credentials"]["SecretAccessKey"],
    aws_session_token=assumed["Credentials"]["SessionToken"],
)
s3_cross = session.client("s3")
```

## Retry Configuration

```python
from botocore.config import Config

# Custom retry config
config = Config(
    retries={"max_attempts": 5, "mode": "adaptive"},
    read_timeout=30,
    connect_timeout=5,
)
client = boto3.client("bedrock-runtime", config=config)
```

## Type Hints (optional but recommended)

```bash
# Install type stubs for services you use
pip install mypy-boto3-s3 mypy-boto3-dynamodb mypy-boto3-bedrock-runtime
```

```python
from mypy_boto3_s3 import S3Client

def upload_file(client: S3Client, bucket: str, key: str, body: bytes) -> None:
    client.put_object(Bucket=bucket, Key=key, Body=body)
```

## Common Anti-Patterns

| Anti-Pattern | Why | Instead |
|-------------|-----|---------|
| Hardcoded credentials | Security risk, rotation nightmare | Use IAM roles, env vars, or profiles |
| `boto3.resource()` for new services | Deprecated/unsupported for many services | Use `boto3.client()` |
| Ignoring pagination | Missing data beyond first page | Always use paginators for list ops |
| Bare `except Exception` | Swallows actionable errors | Catch `ClientError`, check error code |
| Creating client per request | Connection overhead | Create once, reuse (thread-safe) |
| `time.sleep()` polling loops | Fragile, no backoff | Use waiters |
| Snake_case params to API calls | Wrong — boto3 uses PascalCase | `Bucket=`, `TableName=`, `FunctionName=` |
| Global `boto3.client()` at module level | Breaks testability, assumes env | Accept client as parameter or use factory |
