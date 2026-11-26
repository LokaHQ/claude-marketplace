---
name: loka-prompt-optimization
description: Review, score, and rewrite prompts so Claude (or any LLM) gets them right the first time. Scores the prompt against a six-part rubric based on Anthropic's prompting best practices, explains the top issues, and returns a rewritten prompt with a before/after score and a list of what changed and why. Use this whenever the user asks to improve, optimize, tighten, fix, review, or "make better" a prompt, system prompt, agent instruction, or message they plan to send to an AI, or asks "how should I ask Claude to…". Also use it when the user wants their past prompts reviewed for patterns, or pastes a prompt that produced a bad result and asks why. Do not use it for editing ordinary prose meant for people (emails, docs, Slack messages); that's regular editing.
metadata:
  version: "0.1.0"
---

# Prompt Optimization

The goal is a prompt that gets a good answer on the first try, with no round of clarifying questions and no "No, I meant…" corrections. Every change you make should serve that goal. A longer or more "engineered" prompt isn't automatically better. A one-line request that's already clear should stay one line.

## Workflow

1. **Understand the task behind the prompt.** What is the user trying to get? What kind of task is it: a quick question, a text edit, a research question, a document, code, an agent or system prompt? How complex is it? Complexity sets how much structure the rewrite needs.
2. **Look for evidence of failure, if you have it.** If you can see what happened after the prompt was sent, it's the best signal there is. Examples: the assistant asked for missing material, guessed wrong, or the user had to correct it ("No, I meant…"), add a constraint later, or re-explain. Each one points to something the original prompt should have said. Mention it in your review.
3. **Score it** with the rubric below.
4. **Name the top issues.** At most three, most important first. Say what's missing and what it cost or would cost (e.g. "Claude had to ask which comments you meant, which cost a full round-trip").
5. **Rewrite it.** Follow the rewrite rules below.
6. **Re-score the rewrite** and present everything in the output format below.

## Rubric

Score each dimension 0–2, **relative to what this task needs**. Mark a dimension N/A when it doesn't matter for the task. A quick factual question doesn't need an output-format spec, and leaving one out isn't a flaw. Total = points earned / points possible, shown as a percentage.

| # | Dimension | 0 | 1 | 2 |
|---|-----------|---|---|---|
| 1 | **Goal**: is the task and deliverable clear? | Vague verb ("improve", "check", "help with") and no clear deliverable | Task is clear but the deliverable or "done" is fuzzy | Says exactly what to produce |
| 2 | **Context**: does Claude know what it can't infer? | No who/why/audience when it matters | Some background, but key facts are missing (audience, purpose, constraints of the situation) | Enough background that a smart newcomer could do it well |
| 3 | **Inputs**: is the material provided and separated from the instructions? | Refers to material that isn't there ("the following comments…" with nothing following) | Material is present but mixed into the instructions, or it's unclear which part is what | Material is present and clearly marked (quotes, XML tags, headings, "Text:") |
| 4 | **Constraints & success criteria**: what should the result achieve or avoid? | None, when they clearly matter (tone for a client message, length, scope) | Implied, or only partly stated | The important ones are explicit (tone, length, must-keep, must-avoid, what "good" looks like) |
| 5 | **Output format**: shape, length, where it goes | Unspecified when it matters | Partly specified | Clear (e.g. "3 bullets per section", "Markdown file", "one paragraph I can paste into Teams") |
| 6 | **Precision**: are ambiguous terms, comparisons, and multi-part asks pinned down? | Key terms ambiguous ("similar to X", "compare them") or several questions tangled together | Mostly precise, with one ambiguity left | Terms defined, references resolved, multi-part asks separated or numbered |

## What good prompts have (Anthropic best practices)

Condensed from Anthropic's [prompt engineering guide](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview).

- **Be clear and direct.** Say what you want the way you'd brief a sharp new colleague who has no context. The "colleague test": would they need to ask anything before starting?
- **Give the why.** A reason behind a constraint ("this goes to a client, so keep it diplomatic") helps Claude generalize better than a bare rule.
- **Separate instructions from material.** Put pasted text in quotes, a fenced block, or XML tags like `<draft>…</draft>`, so it's obvious what gets edited and what is instruction.
- **Say what to do, not only what to avoid.** "Write in plain prose paragraphs" works better than "don't use bullet points".
- **Specify the output** when it matters: format, length, audience, where it'll be pasted.
- **Use examples** when the style or format is hard to describe. One good example beats a paragraph of adjectives.
- **Break up compound asks.** Two questions in one sentence ("Is there a limit…? Can you also compare…?") get uneven answers. Number them.
- **For complex tasks**, ask for a plan or reasoning first, or split the work into steps.
- **For system or agent prompts**: give the role and goal, describe the tools and when to use them, handle edge cases, and define the output contract.

## Rewrite rules

- **Keep the user's intent and voice.** Don't change what they're asking for. Don't add requirements they didn't imply. If you're guessing, mark it as an assumption.
- **Never invent facts.** When the rewrite needs information only the user has (audience, deadline, the actual comments), put in a clearly marked placeholder like `[paste the comments here]` or `[who is the audience?]`. Don't make up a plausible answer.
- **Fit the length to the task.** A text-edit request usually needs 2–5 lines. A document or agent prompt can need a structured brief. If the original scores 80%+ already, say so and make only small tweaks, or none at all. "This prompt is already good" is a valid result.
- **Pin down "like X" references.** When a prompt says "similar to X" or "in the style of X", the rewrite should say what to carry over (structure, level of detail, format) and what should differ (content, scope). Otherwise Claude tends to copy the reference too closely.
- **Make implicit instructions explicit.** "This is my answer: …" with nothing else relies on Claude guessing the verb. Say "Edit this reply for clarity and tone".
- **Fix typos only if they change meaning.** Typos rarely matter to Claude; don't nitpick them.
- **Use structure (XML tags, headings) only when it helps.** For short prompts, a labeled quote block is enough.

## Output format

For a single prompt, use this structure:

```
**Score:** 42% → 92%

**Top issues**
1. <issue> — <why it matters / what it cost>
2. …

**Rewritten prompt**
<fenced block with the rewritten prompt, ready to copy>

**What changed**
| Change | Why |
|---|---|
| … | … |

<optional one-line tip the user can reuse next time>
```

Show the per-dimension scores only if the user asks or if it's a batch review (below). Otherwise they're noise.

## Batch mode (reviewing many prompts)

When reviewing several prompts, for example "review my last 15 prompts":

1. Handle each prompt as above, but keep each one compact: score before → after, top 1–2 issues, the rewrite, and a short list of changes.
2. Add a **summary table**: #, short title, task type, before %, after %, main issue.
3. Add **recurring patterns**: the 3–5 habits that show up across prompts, each with how often it appears and the evidence (e.g. "Referenced material not attached: 3 of 15 prompts, each costing a round-trip").
4. End with a **personal cheat sheet**: 3–5 short, reusable habits aimed at this user's specific patterns, not generic advice.

Evidence from real conversations (clarifying questions, corrections) matters more than rubric theory. Always use it when you have it.
