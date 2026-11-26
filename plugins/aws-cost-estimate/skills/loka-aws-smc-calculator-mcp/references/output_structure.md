# Output Structure

The skill produces two artifacts from **one** intermediate file, `line_items.json`.
That file is the single source of truth; `scripts/render_smc.py` renders both the
spreadsheet and the document from it, recomputing all totals itself, so the two can
never disagree.

## The intermediate: `line_items.json`

```json
{
  "client_name": "Example Client",
  "project_name": "Example GenAI MVP",
  "currency": "USD",
  "months": 12,
  "export_date": "MM/DD/YYYY",
  "line_items": [
    {
      "name": "Amazon RDS for PostgreSQL",
      "group": "Application Backend",
      "region": "US West (Oregon)",
      "description": "Primary database",
      "config_summary": "Instance Type (db.m5.xlarge), Deployment Option (Multi-AZ), Storage amount (100 GB, gp3), Additional backup storage (100 GB), Pricing Model (OnDemand)",
      "upfront": 0.00,
      "monthly": 0.00,
      "assumptions": ["Instance class not specified in SOW — assumed db.m5.xlarge [ASSUMED-DEFAULT]"],
      "pricing_basis": "AmazonRDS — instance rate x 730h + storage + additional backup"
    }
  ]
}
```

Field notes:
- `name` — the AWS service display name, as it appears in the AWS Pricing Calculator.
- `group` — the workstream / architecture component the line serves (see `sow_extraction.md`).
- `config_summary` — the sizing string, in the same style as an AWS estimate export:
  `Parameter (value), Parameter (value), ...`. This is what makes the estimate auditable.
- `upfront` / `monthly` — USD, computed by the caller from the recipes. The caller sets
  these; the renderer never invents a price.
- `assumptions` — array of strings; flag inferred inputs with `[ASSUMED-DEFAULT]`. The
  renderer gathers all of them into a review appendix in the .docx.
- `pricing_basis` — optional audit trail of how the number was derived.

Totals are **not** stored in the JSON. The renderer computes:
`upfront_total = Σ upfront`, `monthly_total = Σ monthly`,
`total = upfront_total + monthly_total × months`.

## Artifact 1: `{client}_smc_calculator.xlsx`

An editable, itemised calculator:
- Title rows: client — project; export date / currency.
- **Estimate summary** band: Upfront / Monthly / Total-N-months, wired with live formulas
  to the totals row (edit a monthly value and the summary updates).
- **Detailed estimate** table, one row per line item:
  `Name | Group | Region | Description | Config summary | Upfront | Monthly | 12-mo | Assumptions | Pricing basis`.
  The `12-mo` column is a live formula `= upfront + monthly × months`.
- **TOTAL** row (AWS-orange) with `SUM` formulas over the cost columns.
- Freeze panes below the header; currency number formats on cost columns.

## Artifact 2: `{client}_smc_estimate.docx`

A formatted estimate mirroring the AWS Pricing Calculator PDF export:
- Title + export date.
- **Estimate summary** — a 3-cell band (Upfront / Monthly / Total-N-months) in AWS orange.
- **Detailed estimate** — one small table per line item (Name / Group / Region / Upfront /
  Monthly with a squid-ink header row), followed by `Description:` and `Config summary:`.
- **Assumptions & inferred inputs** — every `[ASSUMED-DEFAULT]` collected for client review.
- **Acknowledgement** — standard estimate disclaimer.

## Rendering

```
uv run --with openpyxl --with python-docx python scripts/render_smc.py line_items.json [out_dir]
```
Output filenames are derived from `client_name` (lowercased, spaced→underscore).
The `template/` directory holds a rendered example (synthetic placeholder data) as a
visual reference for the expected structure.
