---
name: calibrate-rubric
argument-hint: <human scores CSV> <samples folder> [rubric]
description: Compares Claude's rubric scores with scores people gave the same samples, reports agreement per criterion (exact, within one point, Cohen's kappa and which way Claude leans), and proposes rewording for the criteria where they disagree. Use it when someone asks whether rubric scores can be trusted, wants to calibrate, validate, benchmark or tune a rubric against human audits, QA scores or ground truth, or asks why Claude's scores differ from their team's.
---

# Calibrate a rubric against human audits

Scores are worth trusting only once they agree with the people who own the standard. Calibration finds the criteria where they don't, and fixes the wording, not the scores.

Read the full method in `${CLAUDE_PLUGIN_ROOT}/references/calibration.md` before you start.

## 1. Get the audited samples

You need:
- **The samples**: at least 20 calls, documents or pieces people have already scored with this rubric version. Fewer than 20 gives a rough read only; say so.
- **Their scores**: a CSV with the columns `subject`, `rubric_id` and `score` (a number or `na`). If the scores are in a spreadsheet or another layout, convert them, and show the person the first rows to confirm the mapping.
- **The rubric file and its version.** Scores from an older version can't be compared.

If the samples hold personal data that looks unredacted, stop and ask before reading them.

## 2. Score them without looking at the human scores

Review each sample with the review-against-rubric skill, into `reviews/calibration/<subject>/`. Use the same `subject` names as the CSV, usually the file name without its extension. Don't read the human scores until every sample is scored.

## 3. Measure

```bash
uv run --script "${CLAUDE_PLUGIN_ROOT}/scripts/agreement.py" --human <human.csv> --claude reviews/calibration/ --out reviews/calibration/agreement.md
```

Never compute the numbers yourself; use the script's table.

## 4. Diagnose and propose

For each criterion marked Reword, read the samples where Claude and the person disagreed, side by side with both rationales. Decide which of the causes in `calibration.md` applies, and propose a concrete change: a split criterion, a pass or fail example taken from a disagreement (with personal details removed), a scale label, or a sentence about where the line is.

Where Claude was wrong and the wording is fine, say so plainly. Where the person looks inconsistent with their own other scores, show the examples and suggest a second person scores them. Don't decide that the human was wrong.

## 5. Report

Write `reviews/calibration/calibration-<version>.md` with: the date, the rubric version, how many samples, the agreement table, and the proposed changes, each with the disagreements behind it. Tell the person which criteria are ready to trust, which need rewording, and which need more samples.

The owner of the rubric decides which changes to make. Once they do, raise the rubric's version, re-score the samples and run the agreement again.
