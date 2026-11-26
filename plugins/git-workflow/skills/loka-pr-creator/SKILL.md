---
name: loka-pr-creator
description: Stage all changes, commit, push, and either open a new PR with a summary comment or add a follow-up comment to an existing PR.
allowed-tools: Read, Grep, Glob, Bash, Edit, Write
---

You are managing a pull request. First detect whether a PR already exists for this branch, then follow the appropriate flow.

## 0. Detect mode

```
gh pr view --json number,url,title 2>/dev/null
```

- If no PR exists → **New PR flow**
- If PR exists → **Follow-up flow**

---

## New PR flow

### 1. Understand the changes

Run in parallel:
```
git status
git diff
git diff --cached
git log --oneline @{u}..HEAD 2>/dev/null || git log --oneline -5
```

### 2. Create a branch (if not already on one)

Follow [Conventional Branch](https://conventional-branch.github.io/) naming:

```
<type>/<description>
```

- Types: `feature` or `feat`, `bugfix` or `fix`, `hotfix`, `release`, `chore`
- Lowercase letters (a-z), numbers (0-9), and hyphens (-) only
- Optional ticket reference: `feature/issue-123-new-login`

### 3. Stage files

Stage by name. Avoid `git add -A` / `git add .` unless the user asks. Skip `.env`, secrets, large binaries, unrelated formatting changes.

### 4. Commit

Follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

- Types: `feat`, `fix`, and others the team defines (`docs`, `build`, `ci`, `chore`, `refactor`, `test`)
- Use a scope if it helps group the change, e.g. `feat(skills):`, `fix(infra):`, `chore(deps):`
- `feat` correlates with MINOR in semver, `fix` with PATCH
- `BREAKING CHANGE` footer (or `!` after type) correlates with MAJOR
- No "Co-Authored-By", no mention of Claude or AI

```
git commit -m "$(cat <<'EOF'
<type>[scope]: <description>
EOF
)"
```

### Destructive changes

When a change will recreate, replace, or delete infrastructure or data, lead with the impact in the commit body and PR summary.

Good commit body:
```
feat: migrate to bottlerocket AMI for managed node groups

This will recreate all nodes in the cluster. Pods will be
rescheduled during the rolling update. Drain behavior is
controlled by the PDB settings.
```

Good PR summary bullet:
> - Switch node group AMI to Bottlerocket (triggers node replacement, pods will reschedule)

### 5. Push and open PR

```
git push -u origin HEAD
```

```
gh pr create --title "<conventional commit title>" --base develop --body "$(cat <<'EOF'
## Summary
- <bullet 1>
- <bullet 2>
- <bullet 3 if needed>
EOF
)"
```

Body: 2–4 bullets, what changed and why. No checklists, no footers.

If the reviewer or assignee is known (from context, project CLAUDE.md, or the user), add `--reviewer <username>` and/or `--assignee <username>`. If not obvious, ask the user.

### 6. Print the PR URL

---

## Follow-up flow

### 1. Understand what changed since the last push

```
git diff
git diff --cached
git log --oneline @{u}..HEAD 2>/dev/null
```

Read any modified files to understand what review feedback was addressed.

### 2. Stage and commit

Same rules as above. Commit message should reference what review feedback was addressed if relevant.

### 3. Push

```
git push
```

### 4. Post follow-up comment

Post a comment summarising what changed in this follow-up:

```
gh pr comment <number> --body "$(cat <<'EOF'
<2–4 sentence summary of what was changed in response to review, and any decisions made>
EOF
)"
```

### 5. Print the PR URL
