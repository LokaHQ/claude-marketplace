---
name: review-outputs
description: Turns rubric review findings (findings.json files) into the format people need, such as a Markdown report, a spreadsheet with a row per finding and a tab per person or group, a batch summary, or a list of comments anchored to passages in the source. Use it after a rubric review, or when someone asks to export, summarise, roll up, share or turn review findings into a report, scorecard, workbook or document comments.
---

# Review outputs

Every output is built from `findings.json` files that passed the evidence check. Don't re-score or re-word findings here; if something looks wrong, go back to the review. Copy quotes exactly.

Every output says which rubric and version it used, the review date, and, until the rubric has been calibrated, "Scores are uncalibrated: check them against your own audits before acting on them."

## Markdown report (the default)

`report.md` in the run folder:

1. **Title**: the subject and the rubric's name and version.
2. **Result**: the weighted score as a percentage, and any critical misses, each in one line.
3. **What to fix first**: up to five findings, critical misses first, then by weight. Each with its rubric ID, the quote in a blockquote, its location, the rationale and the fix.
4. **All findings**: a table per section with ID, criterion (short), status, score with its label, and location. Quotes stay in the section above, not the table.
5. **Not applicable**: the criteria marked na, with the reason.
6. The uncalibrated note, if it applies.

Keep it to what a reviewer needs to act. No preamble, no restating the rubric.

## Spreadsheet

When the person asks for a spreadsheet, or after a batch, use the xlsx skill if it's available, or write a CSV. One row per finding: subject, group, rubric ID, section, criterion, status, score, severity, quote, location, rationale, fix. Then:
- a **Summary** tab with one row per subject: weighted score, critical misses, count of not met;
- for batches with a `group` (such as an agent or a campaign), one tab per group, and a per-criterion pass rate for the group. These are the coaching sheets.

Freeze the header row, wrap the quote and rationale columns, and add no formulas that restate the findings.

## Batch summary

`reviews/<batch>/summary.md`: how many subjects, the average weighted score, the criteria missed most often with their miss rate, and the subjects with critical misses. Then point to the spreadsheet.

## Comments on the source

When the person wants the findings as comments on their document, list them in `comments.md`, one per not met or partly met finding: the exact quote to anchor on, then the comment text (the criterion, short rationale, fix). If a connector that can add comments to their document is available, offer to post them, and post only once they say yes. Never post to a shared document without that yes.
