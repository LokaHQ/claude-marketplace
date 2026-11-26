# Service Pricing Recipes

How to turn a sizing config into a dollar figure for each AWS service, using the
**AWS Pricing MCP** (`mcp__aws-pricing__*`). These are general AWS pricing facts,
not client data.

## Golden rules (apply to every line item)

1. **Always discover before you price.** Attribute names and valid values differ per
   service and drift over time. Never hard-code a filter value you didn't confirm:
   ```
   get_pricing_service_codes(filter="rds")                      # find the service_code
   get_pricing_service_attributes("AmazonRDS")                  # list filterable fields
   get_pricing_attribute_values("AmazonRDS", ["instanceType"])  # list valid values
   get_pricing("AmazonRDS", "us-west-2", filters=[...])         # price it
   ```
   Use `output_options={"pricing_terms": ["OnDemand"]}` to keep responses small.
2. **Hours per month = 730** for anything billed per instance-hour (EC2, RDS, Fargate,
   NAT, ALB-hours). This is the AWS Pricing Calculator convention.
3. **Days per month = 30** for usage-volume math driven by a daily rate (Bedrock tokens,
   request counts, invocations). Confirmed against a real estimate: a token recipe using
   30 days reproduces the calculator to the cent; 730/24 ≈ 30.42 does not.
4. **Price at the region in the SOW** (default `us-west-2` / "US West (Oregon)" if the
   SOW says Oregon). Pass region names to the MCP as the AWS code (`us-west-2`); the
   API returns the location string ("US West (Oregon)") used in the output.
5. **Never double-count foundation-model cost.** AgentCore Runtime (compute) and Bedrock
   FM inference (tokens) are **separate line items** — list both. But a Bedrock *Agent*
   already includes its FM token cost; don't add a second Bedrock line for the same calls.
6. **Round each line to cents** only at the end. Keep full precision through the formula.
7. **Auth:** the MCP needs valid AWS credentials. If it returns "Token has expired",
   ask the user to run `aws sso login --profile <profile>` before retrying.

---

## Foundation model inference — `AmazonBedrock`

The **highest-leverage line in most GenAI estimates** and the one most often
under-specified in the SOW. The model is frequently unnamed.

**Default when the SOW does not name a model:** Claude **Sonnet class**, priced at
**$3.00 per 1M input tokens / $15.00 per 1M output tokens**. Flag it `[ASSUMED-DEFAULT]`.
(Confirm the current rate via the MCP — query the specific model id.) Sonnet is the
sensible default for an agent that reasons over retrieved context; Haiku ($0.80/$4)
materially under-quotes and Opus ($15/$75) over-quotes.

**Inputs from the SOW / usage assumptions:** requests/minute, hours/day at that rate,
avg input tokens/request, avg output tokens/request. If only daily totals are given,
back into req/min.

**Formula:**
```
requests_per_month = requests_per_minute * 60 * hours_per_day * 30
input_M  = requests_per_month * input_tokens_per_request  / 1_000_000
output_M = requests_per_month * output_tokens_per_request / 1_000_000
monthly  = input_M * price_in_per_M + output_M * price_out_per_M
```
Add a separate term per distinct call pattern (e.g. a cheap classifier call + an
expensive generation call) and sum them.

**Defaults to flag if missing:** input tokens/request ≈ 5,000; output tokens/request
≈ 2,500; one generation call per user turn.

---

## Foundation-model-adjacent Bedrock services

- **Bedrock Knowledge Bases** — billed via its components, not a flat fee: the vector
  store + the embedding model calls (`AmazonBedrock`, embeddings model, per-1M tokens) +
  any retrieval FM calls. Prefer **S3 Vectors** as the vector store for an MVP (see
  below); OpenSearch Serverless carries a **2-OCU minimum ≈ $345/month** floor — only use
  it if the SOW calls for it.
- **Bedrock Data Automation** — per page (documents), per image, or per minute (video).
  Inputs: document count × avg pages. Flag page counts as defaults if the SOW only gives
  a file count and rough page range.
- **AgentCore Runtime** (`AmazonBedrockAgentCore`) — managed compute for agent code,
  billed **consumption-based on vCPU-Hours and GB-Hours**, separate from the FM token
  cost above. This is often the #2 line in an agentic estimate, so price it properly —
  do not treat it as a rounding item. Confirmed rates (us-west-2): vCPU **$0.0895 /
  vCPU-Hour**, memory **$0.00945 / GB-Hour**.
  - Filter on `usagetype` ∈ `{<REGION>-Runtime:Consumption-based:vCPU`,
    `<REGION>-Runtime:Consumption-based:Memory}` (region prefixes are AWS short codes:
    `USW2`, `USE1`, `EU`, …). Other AgentCore dimensions exist (Memory store, Gateway,
    Browser/CodeInterpreter tools) — add them only if the SOW uses those features.
  - Inputs: sessions/month, avg session duration (s), avg vCPU, avg memory GB, I/O-wait %.
  - Formula:
    ```
    session_hours = sessions_per_month * duration_seconds / 3600
    memory_cost = session_hours * memory_GB * 0.00945           # full duration
    vcpu_cost   = session_hours * vCPU * (1 - io_wait) * 0.0895  # active compute only
    monthly = memory_cost + vcpu_cost
    ```
    Memory is charged for the whole session; vCPU only for active (non-I/O-wait) time.
    Re-fetch both rates from the MCP at run time rather than trusting these constants.

---

## `AmazonS3` (object storage)

**Inputs:** stored GB, avg object size, PUT/COPY/POST/LIST request count, GET/other
request count, data-transfer in/out GB.

**Formula (sum the components):**
```
storage      = stored_GB * price_per_GB_month        # S3 Standard
put_requests = put_count   / 1000 * price_per_1k_PUT
get_requests = get_count   / 1000 * price_per_1k_GET
data_out     = max(0, dt_out_GB - free_tier) * price_per_GB_out   # DT in is free
monthly = storage + put_requests + get_requests + data_out
```
Discover request-tier and data-transfer prices via the MCP (`AmazonS3`,
field `groupDescription` / `transferType`).

**S3 Vectors** (vector store for KB) is priced under S3 as vector storage + query
volume: number of vectors × dimension-based storage + queries/month. Inputs: vector
count, dimensions, metadata KB/vector, queries/month.

---

## `AmazonRDS` (managed relational DB)

**Inputs:** engine (PostgreSQL/MySQL/SQLServer), instance class, deployment
(Single-AZ / Multi-AZ), storage GB + type (gp3), additional backup GB, read replicas.

**Formula:**
```
compute = instance_hourly_rate * 730     # Multi-AZ is already reflected in the rate
storage = storage_GB * gp3_price_per_GB_month   # Multi-AZ storage rate ~2x single-AZ
backup  = max(0, backup_GB - storage_GB) * backup_price_per_GB_month  # 100% of provisioned is free
monthly = compute + storage + backup
```
**Each read replica is its own line item** with the same formula (replica ≈ primary cost).

**Filters:** `databaseEngine`, `instanceType` (e.g. `db.m5.xlarge`), `deploymentOption`
(`Multi-AZ` / `Single-AZ`). **Cross-check the instance-hour math by ratio:** a `4xlarge`
should be ~2× a `2xlarge` of the same family. If the SOW names a deprecated class
(e.g. `db.m2.*`), map it to the current-generation equivalent and flag it.

**Default when class not specified:** `db.m5.xlarge`, Multi-AZ, 100 GB gp3 `[ASSUMED-DEFAULT]`.

---

## `AWSFargate` (serverless containers — ECS/Fargate)

**Inputs:** OS (Linux), CPU arch (x86/ARM), tasks count, avg task duration, vCPU per
task, memory GB per task, ephemeral storage GB.

**Formula:**
```
task_hours = tasks * hours_each_runs_per_month
monthly = task_hours * (vCPU * price_per_vCPU_hour + memory_GB * price_per_GB_hour)
        + ephemeral_over_20GB * price_per_GB_month
```
First 20 GB ephemeral storage per task is free.

---

## Smaller / supporting services

| Service | MCP `service_code` | Key inputs | Formula sketch |
|---|---|---|---|
| CloudWatch | `AmazonCloudWatch` | logs ingested GB, stored GB, metrics, dashboards | ingest_GB × $/GB + storage_GB × $/GB + dashboards × $ |
| ECR | `AmazonECR` | stored GB, data transfer out GB | stored_GB × $/GB-mo + DT out |
| Elastic Load Balancing | `AWSELB` / `ElasticLoadBalancing` | # of ALBs, LCU-hours | ALB_count × 730 × ALB_hour_price + LCU cost |
| Route 53 | `AmazonRoute53` | hosted zones, queries | zones × $0.50/mo + queries/1M × $ |
| EventBridge | `AmazonEventBridge` | events / invocations | usually negligible (often $0.00) |
| Secrets Manager | `AWSSecretsManager` | # secrets, API calls | secrets × $0.40/mo + calls/10k × $ |

Cognito, IAM, VPC core, CDK/CloudFormation, GitHub Actions are **not priced as line
items** in an SMC unless the SOW specifies billable usage (e.g. Cognito MAU above the
free tier). Mirror the architecture's named services; do **not** invent standalone
VPC/NAT lines the SOW didn't call for.

---

## Calibration check (do this once per estimate)

After pricing all lines, sanity-check the shape, not just the total:
- Does the FM inference dominate (often 50–70% of a GenAI estimate)? If a single line is
  90%+ of the total, re-examine its sizing.
- Are replicas ≈ their primaries? Are same-family `4xlarge` ≈ 2× `2xlarge`?
- Did every `[ASSUMED-DEFAULT]` make it into the assumptions list the user will review?
