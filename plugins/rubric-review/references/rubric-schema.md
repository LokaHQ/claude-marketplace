# Rubric file format

A rubric is one YAML file. The person who owns the standard (a QA lead, a brand manager, a compliance officer) edits it like a document. Nothing needs redeploying when it changes: the next review reads the new file.

## Example

```yaml
id: brand-voice
name: Brand voice
version: 1.2.0
description: Checks marketing copy against a brand's tone, words and claims rules.
applies_to: Emails, landing pages, social posts and ads.
scale:
  min: 0
  max: 2
  labels:
    0: Not met
    1: Partly met
    2: Met
sections:
  - id: TONE
    name: Tone
    criteria:
      - id: TONE-1
        criterion: Speaks to the reader as "you" and stays warm without being casual.
        weight: 2
        severity: major
        evidence: quote
        pass: "You'll find three new recipes inside."
        fail: "Customers are advised that new recipes are available."
        na_when: The piece is a legal notice.
```

## Fields

| Field | Required | What it means |
| --- | --- | --- |
| `id` | yes | Short, stable name for the rubric, in kebab-case. |
| `name` | yes | What people call it. |
| `version` | yes | Raise it whenever a criterion changes, so every report says which wording it was scored against. |
| `description` | yes | One sentence: what the rubric checks. |
| `applies_to` | no | What kinds of input it's meant for. |
| `scale.min`, `scale.max` | yes | The score range for every criterion, such as 0 to 2 or 1 to 5. For pass or fail, use 0 to 1. |
| `scale.labels` | no | A word for each score. Reports show the label next to the number. |
| `sections` | yes | Groups of criteria. Long rubrics are reviewed one section at a time, in parallel. |
| `sections[].id`, `name` | yes | The section's ID is the prefix of its criteria IDs. |
| `criteria[].id` | yes | Unique across the rubric, such as `TONE-1`. Findings cite it. Never reuse an ID for a different criterion. |
| `criteria[].criterion` | yes | One checkable statement, written so two reviewers would agree. |
| `criteria[].weight` | no | Relative weight in the overall score. Default 1. |
| `criteria[].severity` | no | `critical`, `major` or `minor`: how bad a miss is. Default `major`. A critical miss fails the review whatever the total. |
| `criteria[].evidence` | no | `quote` (default): a finding must quote the source. `absence`: the criterion checks for something that should be there, so a miss can have no quote, and its rationale says what's missing. |
| `criteria[].pass`, `fail` | no | Short examples. They do more for consistent scoring than any amount of explanation. |
| `criteria[].na_when` | no | When the criterion doesn't apply. A finding marked `na` must say why. |
| `criteria[].cites` | no | A public source the criterion comes from, such as a regulation section. |

## Writing criteria that score consistently

- **One check per criterion.** "Greets the customer and verifies identity" is two criteria.
- **Observable, not inferred.** "States the call may be recorded" can be checked. "Sounds confident" can't, unless the examples show what confident looks like.
- **Pass and fail examples** for any criterion people disagree on. Calibration (see `calibration.md`) shows which ones those are.
- **Keep the scale small.** 0 to 2 agrees far better between people than 1 to 10.
- **Don't change a criterion's meaning under the same ID.** Retire the ID and add a new one, so old reports stay comparable.
