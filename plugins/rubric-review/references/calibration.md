# Calibrating a rubric against human audits

Scores are only worth trusting once they agree with the people who own the standard. Until a rubric version has passed calibration, every report from it says the scores are uncalibrated.

## 1. Collect audited samples

- **At least 20 subjects**, such as calls, emails or documents, that people have already scored with this rubric version. Thirty or more is better for criteria that rarely fail.
- **Pick a spread**: good, bad and borderline. A sample of only good work can't show whether Claude spots a miss.
- **Two people on a few of them**, if you can. If two people agree only 70% of the time on a criterion, Claude can't be expected to beat that. The fix is the wording, not the model.
- **Redact first.** Remove personal data, account numbers and health details before the files reach Claude.
- Put the human scores in a CSV with the columns `subject`, `rubric_id` and `score` (a number, or `na`). `subject` must match the `subject` Claude writes in each `findings.json`, usually the file name without its extension.

## 2. Score the same samples with Claude

Review each sample as usual, into `reviews/calibration/<subject>/findings.json`. Don't show Claude the human scores first: the point is to see where it disagrees on its own.

## 3. Measure agreement

```bash
uv run --script "${CLAUDE_PLUGIN_ROOT}/scripts/agreement.py" --human human.csv --claude reviews/calibration/ --out reviews/calibration/agreement.md
```

For each criterion it reports:

| Measure | What it says |
| --- | --- |
| Exact | Share of subjects where Claude gave the same score as the person. |
| Within one | Share where the scores differ by at most one point. Useful on scales wider than 0 to 2. |
| Kappa | Cohen's kappa: agreement beyond what chance would give. Above 0.6 is good, 0.4 to 0.6 is fair, below 0.4 is weak. It's undefined when everyone gave the same score. |
| Claude − person | The average difference. A steady positive number means Claude is more lenient than the person; negative, stricter. |

A criterion is marked **Reword** when exact agreement is under 70% or kappa is under 0.4, with at least 5 pairs.

## 4. Fix the wording, not the scores

For each criterion marked Reword, read the subjects where Claude and the person disagreed and find out why:

- **The criterion is two checks in one.** Split it.
- **The criterion relies on a judgement nobody wrote down.** Add pass and fail examples taken from the disagreements, with any personal details removed.
- **The person and Claude read the scale differently.** Add labels to the scale, or narrow it.
- **The person was inconsistent.** Ask a second person. If they side with Claude, the human score was the outlier.
- **Claude is steadily more lenient or stricter.** Say so in the criterion, such as "Score 1, not 2, when the disclosure comes after the first minute".

Raise the rubric's version, re-score the samples and run the agreement again. Stop when every criterion is OK or the owner accepts the rest. Record the date and the result in the rubric's folder, such as `calibration-1.3.0.md`.

## 5. Keep checking

Standards drift, and so do models. Re-run calibration when the rubric changes, when the model changes, and on a fresh sample every quarter for a rubric in regular use.
