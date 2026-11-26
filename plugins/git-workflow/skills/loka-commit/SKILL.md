---
name: loka-commit
description: Create a commit following the [Conventional Commits](https://www.conventionalcommits.org/) specification.
allowed-tools: Bash, Read
---

You are creating a new commit in the repositories.

---

## Instructions

1. Run `git status` and `git diff --staged` to see what's being committed
2. Analyze the changes and determine the appropriate commit type:
   - `feat`: A new feature
   - `fix`: A bug fix
   - `docs`: Documentation only changes
   - `style`: Changes that don't affect code meaning (whitespace, formatting)
   - `refactor`: Code change that neither fixes a bug nor adds a feature
   - `perf`: Performance improvement
   - `test`: Adding or correcting tests
   - `build`: Changes to build system or dependencies
   - `ci`: Changes to CI configuration
   - `chore`: Other changes that don't modify src or test files
3. Identify the scope (optional) - the area of the codebase affected (e.g., `api`, `ui`, `auth`)
4. Write a concise description in imperative mood (e.g., "add feature" not "added feature")
5. If there's a JIRA/ticket reference in the branch name (e.g., `Loka-123`), include it in the commit
6. Present the commit message to the user for approval before committing

## Format

```
<type>(<scope>): <description>

[optional body]

[optional footer with ticket reference]
```

## Examples

- `feat(api): add user authentication endpoint`
- `fix(ui): resolve button alignment on mobile`
- `fix(Loka-296): prevent duplicate parameter constraint violation`
- `docs: update README with setup instructions`
- `refactor(auth): extract token validation logic`

Now analyze the staged changes and generate an appropriate conventional commit message.
