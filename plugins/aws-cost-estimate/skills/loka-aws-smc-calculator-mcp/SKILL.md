---
name: loka-aws-smc-calculator-mcp
description: "Generate an AWS SMC (Simple Monthly Calculator) cost estimate from a Statement of Work. Reads a SOW, extracts the AWS services and usage assumptions, prices every line via the AWS Pricing MCP, and produces an editable .xlsx calculator plus a formatted .docx estimate that mirrors the AWS Pricing Calculator export. Use this skill whenever the user wants to turn a SOW into an AWS cost estimate, build an SMC, size AWS infrastructure costs for a proposal, produce a monthly/12-month AWS cost breakdown, or estimate AWS spend for a project. Also trigger when the user mentions 'SMC', 'AWS cost estimate', 'pricing calculator', 'estimate AWS costs', 'cost breakdown', or 'price out the architecture'."
---

# AWS SMC Calculator Generator

This skill turns a **Statement of Work** into an **AWS SMC** (Simple Monthly Calculator)
cost estimate. It reads the SOW's architecture and usage assumptions, prices each AWS
service through the AWS Pricing MCP, and produces two artifacts from one source of truth:

- `{client}_smc_calculator.xlsx` — an editable, itemised calculator with live total formulas.
- `{client}_smc_estimate.docx` — a formatted estimate mirroring the AWS Pricing Calculator export.

## Prerequisites

- The **AWS Pricing MCP** (`mcp__aws-pricing__*`) must be available and authenticated.
  If a pricing call returns "Token has expired", ask the user to run
  `aws sso login --profile <profile>` before continuing. Do not fabricate prices.
- Python with `openpyxl` and `python-docx` (the render script uses `uv run --with ...`).

## How to generate

### Step 1: Read the references

Read these before doing anything else:
- `references/sow_extraction.md` — how to pull services + usage numbers out of a SOW, and
  the default-values table for missing inputs.
- `references/service_pricing_recipes.md` — per-service MCP service code, filter fields,
  and cost formula. **This is the core; follow it exactly.**
- `references/output_structure.md` — the `line_items.json` schema and both artifact layouts.

### Step 2: Extract the architecture and usage

From the SOW (Read tool handles PDFs; see `sow_extraction.md` for DOCX/long PDFs):
1. List every AWS service named in the architecture / solution description.
2. Capture the usage assumptions (DAU, interactions/day, document counts, sizes, region).
3. Map each service to its workstream `group` and expand into line items (e.g. a database
   with a read replica = two lines). Mirror the architecture — do not invent services.

### Step 3: Build the line-item plan with sizing + assumptions

For each line item, write its `config_summary` (sizing parameters) using the recipes.
Where the SOW omits a needed number, apply the default from the table and tag it
`[ASSUMED-DEFAULT]`. The most consequential default is the **Bedrock model** (assume
Claude Sonnet class, $3/$15 per 1M tokens) — it can dominate the estimate.

### Step 4: STOP — present the plan for approval (required)

Before any pricing call, show the user a compact table of the proposed line items and
**every assumption**, and ask them to confirm or edit. Assumptions (model choice,
instance sizes, token counts, usage rates) drive the cost enormously, so this gate is not
optional. Wait for approval. Example shape:

```
Proposed line items + assumptions:
- Bedrock FM inference — group: Agent — N req/min, N h/day, N in / N out tokens [model ASSUMED Sonnet $3/$15]
- RDS primary + read replica — group: Backend — db.m5.xlarge Multi-AZ, N GB gp3 [class ASSUMED]
- S3 corpus — group: Knowledge Base — N GB, request tiers from usage
...
Approve, or edit any assumption before I price?
```

### Step 5: Price every line via the AWS Pricing MCP

Follow the discovery workflow in the recipes (`get_pricing_service_codes` →
`get_pricing_service_attributes` → `get_pricing_attribute_values` → `get_pricing`). For
Bedrock, also consult `get_bedrock_patterns`. Apply each recipe's formula to produce the
`upfront` and `monthly` figures. Keep full precision; round to cents at the end.
Re-verify any filter value against the MCP — never hard-code an unconfirmed one.

### Step 6: Assemble `line_items.json` and render

Write the intermediate `line_items.json` (schema in `output_structure.md`), then:
```
uv run --with openpyxl --with python-docx python scripts/render_smc.py line_items.json [out_dir]
```
This writes both the `.xlsx` and the `.docx`, recomputing totals from the line items so
the two artifacts always agree.

### Step 7: Validate

- Both files open without error and the line count matches the plan.
- `total = upfront + monthly × months`; the spreadsheet's TOTAL row matches the document's
  summary band.
- Run the calibration check in the recipes: does FM inference dominate as expected? Are
  replicas ≈ primaries, and same-family `4xlarge` ≈ 2× `2xlarge`? Did every
  `[ASSUMED-DEFAULT]` reach the assumptions appendix?

## Notes

- **One source of truth.** Always go through `line_items.json` + the render script. Never
  hand-build one artifact independently — that is how the xlsx and docx drift apart.
- **Never fabricate prices.** Every dollar figure traces to an MCP query + a documented
  formula. If the MCP is unavailable, stop and say so rather than guessing.
- **Flag, don't hide, assumptions.** Soft inputs are fine; unmarked soft inputs are not.
- The `template/` directory holds a rendered example built from synthetic placeholder data
  (no client content) as a visual reference for the expected structure.
