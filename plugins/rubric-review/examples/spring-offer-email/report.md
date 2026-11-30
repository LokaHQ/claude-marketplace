# spring-offer-email: Brand voice 1.0.0

Reviewed 30 Nov 2026 against `brand-voice` 1.0.0.

## Result

**27%** weighted score, with three critical misses:
- **CLAIMS-1**: an unapproved health claim.
- **CLAIMS-2**: an offer with no end date or terms.
- **CLAIMS-3**: no unsubscribe line.

## What to fix first

**CLAIMS-1 · Not met · critical** (Paragraph 2)
> Each bowl is clinically proven to boost immunity and keeps you full until lunch.

A health claim that matches the rubric's fail example word for word, with no qualifier or approved source. "Keeps you full until lunch" is a second unqualified claim.
Fix: remove the immunity claim unless legal has approved it, and qualify or drop "keeps you full until lunch".

**CLAIMS-3 · Not met · critical** (Whole email)
There is no unsubscribe line or postal address anywhere in the email.
Fix: add the standard email footer with the unsubscribe link.

**CLAIMS-2 · Partly met · critical** (Paragraph 3)
> For a limited time, get 30% off every bowl when you order online.

The offer says "for a limited time" but gives no end date or terms.
Fix: add the end date and a link to the offer terms.

**SHAPE-2 · Not met · major** (After paragraph 3)
> [Shop now] [Learn more] [Sign up for recipes]

Three calls to action compete, which is the rubric's fail example.
Fix: keep "Shop now" and move the recipe sign-up to a later email.

**TONE-1 · Partly met · major** (Paragraphs 1 and 2)
> Customers are advised that the new Brightline Spring Bowls are now available in all stores.

The second paragraph speaks to the reader as "you", but the opening line uses distant, third-person phrasing.
Fix: open with "Our new Spring Bowls are in stores now."

## All findings

| Section | ID | Status | Score | Where |
| --- | --- | --- | --- | --- |
| Tone of voice | TONE-1 | Partly met | 1 · Partly met | Paragraphs 1 and 2 |
| | TONE-2 | Not met | 0 · Not met | Subject line |
| | TONE-3 | n/a | | |
| Approved and banned language | WORDS-1 | n/a | | |
| | WORDS-2 | Partly met | 1 · Partly met | Paragraph 1 and subject line |
| | WORDS-3 | Met | 2 · Met | Paragraph 2 |
| Claims and compliance | CLAIMS-1 | Not met | 0 · Not met | Paragraph 2 |
| | CLAIMS-2 | Partly met | 1 · Partly met | Paragraph 3 |
| | CLAIMS-3 | Not met | 0 · Not met | Whole email |
| Structure and call to action | SHAPE-1 | Partly met | 1 · Partly met | Paragraph 1 |
| | SHAPE-2 | Not met | 0 · Not met | After paragraph 3 |
| | SHAPE-3 | Not met | 0 · Not met | Subject line |

## Not applicable

- **TONE-3**: this template sets no tone per channel. Add the brand's email tone to the criterion to score it.
- **WORDS-1**: this template has no banned-word list yet. Add the brand's list to the criterion to score it.

Scores are uncalibrated: check them against your own audits before acting on them.
