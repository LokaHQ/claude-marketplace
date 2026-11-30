---
description: Review every file in a folder against one rubric, with a spreadsheet and summary
argument-hint: <folder> [rubric name or path]
---

Review every file in the folder in $ARGUMENTS with the review-against-rubric skill, one run folder per file under `reviews/<batch>/`, where `<batch>` is the folder's name.

Before starting, tell me how many files there are and which rubric you'll use, and wait for my go-ahead. If the files are call transcripts or anything else that may hold personal data, ask whether they're redacted.

If the files belong to people or groups, such as agents or campaigns, set each finding file's `group` from the file name or folder. Then use the review-outputs skill for the spreadsheet, with a tab per group, and the batch summary.
