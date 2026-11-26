# Reading a SOW for an SMC

The job of this step: turn prose into a list of priceable line items, each with a
sizing config. Two things must come out of the SOW — **which services** and **how much
they will be used**.

## Where things live in a Loka SOW

| You need | Look in |
|---|---|
| The service list | "Recommended Architecture" diagram + "Solution Description / Architecture Components" — these name the AWS services explicitly. |
| Workstream grouping (the `group` field) | The architecture component headings and the in-scope use cases (e.g. a "Knowledge Base" workstream, an "Agent" workstream). **Not** the roadmap epics — epics are effort, not infrastructure. |
| Usage numbers | A "Usage Assumptions" / "Usage Profile" section: daily active users, interactions/day, interactions/user, document counts, avg document size. |
| Region | Stated in the architecture or logistics; default to the SOW's stated region. |
| Data profile | "Input Data Profile" per use case — file formats, volume (≈N files), avg size. Drives S3 storage, Data Automation pages, vector counts. |

## Mapping services → line items

- One architecture component can become **several line items** (e.g. a database with a
  read replica = two RDS lines; a primary + replica each priced separately).
- One use case can span **multiple groups**' worth of services.
- Set each line's `group` to the workstream it serves, so the estimate reads the way the
  architecture does.
- **Mirror the architecture — do not over-infer.** Only price services the SOW names.
  Don't add standalone VPC/NAT/IAM lines the SOW didn't call for. (Cognito, IAM, VPC
  core, IaC tooling are typically free-tier or not line items — see the recipes.)

## From usage assumptions to sizing

Translate the usage profile into the per-service inputs each recipe needs. Examples of
the reasoning (not client data):
- "≈N interactions/day" → requests/month for Bedrock and the agent runtime
  (`interactions/day × 30`), and request counts for S3/KB retrieval.
- "≈N files, avg P pages" → Data Automation pages, vector count (pages × chunks/page),
  and S3 stored GB (files × avg file size).
- "DAU and power-user split" → peak requests/minute and hours/day at that rate for the
  Bedrock token formula.

## Missing-input defaults (the `[ASSUMED-DEFAULT]` table)

When the SOW doesn't state a number a recipe needs, pick a sensible default, price with
it, and **flag the line** so the user knows which figures are soft. Every flagged
assumption must appear in the line item's `assumptions` array (the renderer collects them
into an appendix for review).

| Missing input | Default to assume | Flag |
|---|---|---|
| Bedrock model | Claude Sonnet class, $3 / $15 per 1M tokens | `[ASSUMED-DEFAULT]` |
| Input tokens / request | 5,000 | `[ASSUMED-DEFAULT]` |
| Output tokens / request | 2,500 | `[ASSUMED-DEFAULT]` |
| RDS instance class | db.m5.xlarge, Multi-AZ | `[ASSUMED-DEFAULT]` |
| RDS storage | 100 GB gp3 + backup ≈ provisioned | `[ASSUMED-DEFAULT]` |
| Vector store | S3 Vectors (avoids OpenSearch OCU minimum) | `[ASSUMED-DEFAULT]` |
| Avg document size | 15 pages | `[ASSUMED-DEFAULT]` |
| Fargate task size | 2 vCPU / 4 GB, 2 tasks | `[ASSUMED-DEFAULT]` |
| Region | the SOW's stated region, else us-east-1 | `[ASSUMED-DEFAULT]` |

Keep defaults conservative and explicit. The user reviews and edits them at the approval
gate before any pricing call is made.

## Reading the SOW file

SOWs arrive as PDF or DOCX. The Read tool handles PDFs directly. For a text dump of a
long or image-heavy PDF, or a DOCX, use a one-off extractor, e.g.:
```
uv run --with pymupdf python -c "import fitz,sys; d=fitz.open(sys.argv[1]); print(chr(10).join(p.get_text() for p in d))" path/to/sow.pdf
```
