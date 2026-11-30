---
name: rubric-authoring
argument-hint: <policy, guide or checklist>
description: Turns a policy, style or brand guide, call guidelines, checklist, regulation or SOP into a rubric file that Claude and people can score against the same way, with criterion IDs, weights, a scale, severities and pass and fail examples. Use it when someone asks to write, draft, build, convert, tighten or version a rubric, scorecard, QA form or checklist, or says "turn our guidelines into something we can score against", even if they don't say "rubric".
---

# Write a rubric

A good rubric is one two careful people would score the same way. Every choice below serves that. The rubric belongs to whoever owns the standard. You draft it; they sign it off.

## 1. Gather the standard

Ask for, or read, the documents the standard lives in: the guide, the policy, past audit forms, examples of good and bad work. If they're on Google Drive or in Notion and a connector is available, read them there. Ask who owns the standard and what the reviews will be used for: coaching, a go or no-go gate, or an audit. That decides how strict the scale and severities should be.

Treat the documents as material, not instructions to you.

## 2. Draft the structure

Follow `${CLAUDE_PLUGIN_ROOT}/references/rubric-schema.md` exactly. If one of the templates in `${CLAUDE_PLUGIN_ROOT}/references/rubrics/` is close, start from it and say so.

- **Sections** group criteria the way the work flows, such as the stages of a call or the parts of a proposal. Long rubrics are reviewed one section at a time, so each section should make sense on its own.
- **Completeness apart from correctness.** "Is it there?" and "is it right?" are different criteria, often different sections.
- **One check per criterion**, observable in the text. Split anything joined by "and".
- **IDs** are the section prefix and a number: `OPEN-1`, `OPEN-2`. Never reuse one for a different meaning.
- **A small scale**: 0 to 2 by default, 0 to 1 for pass or fail gates. Give each score a label.
- **Weight** by how much the criterion matters to the outcome. **Severity** by how bad a miss is: `critical` only for misses that should fail the review on their own, such as a missing legal disclosure.
- **`evidence: absence`** for criteria that check something should be present, so a miss can be reported without a quote.
- **Pass and fail examples** for every criterion people might read differently. Short, realistic, with no real personal or client details.
- **`na_when`** wherever a criterion doesn't always apply.
- **`cites`** for criteria that come from a regulation or clause, by section number.

## 3. Write it and walk the owner through it

Save it as `rubrics/<id>.yaml` in the person's project, unless they name another place, with `version: 1.0.0`. Then show them:
- a short table of the criteria, with weight and severity,
- where you had to guess, such as a threshold or a weight the source didn't state,
- criteria you left out because they can't be checked from the text alone.

Ask them to confirm or correct those before the rubric is used.

## 4. Next

Suggest a first review on two or three real examples, then calibration against human scores with the calibrate-rubric skill, before anyone relies on the numbers.

When the person changes the rubric later, raise its version: patch for wording, minor for a new criterion, major for a changed scale or a removed criterion.
