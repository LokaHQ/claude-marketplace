---
name: loka-setup-python-repo
description: Use when initializing a new Python repository from scratch — covers Python version pin, uv project metadata, ruff linting, mypy, and pre-commit hooks. Stack-agnostic; the same base works for backend/API, data, and ML repos (see Project Profiles), and pairs with framework-specific skills (e.g., loka-setup-fastapi) for higher layers.
---

# Setup Python Repo

## Overview

Canonical Python project bootstrap: Python version pin, `uv` for dependency management, `ruff` for lint+format, `mypy` for type checking, and `pre-commit` to gate the lot. Produces a clean base that downstream framework skills (e.g., `loka-setup-fastapi`) can layer on top of.

The base is the same regardless of team — backend/API, data, or ML. Profile differences (extra dev deps, notebook handling) are additive tweaks on top of this base, not a different setup. See [Project Profiles](#project-profiles).

## File Checklist

- `.python-version` — pins Python version
- `pyproject.toml` — project metadata + deps
- `ruff.toml` — linter config
- `.pre-commit-config.yaml` — format/lint/type-check hooks
- `.gitignore`
- `.pre-commit-config.yaml` `nbstripout` hook + `nbstripout`/`ipykernel` deps — data/ML profiles only, if the repo has notebooks

## Key Files

### `.python-version`
```
3.13
```

### `pyproject.toml`
```toml
[project]
name = "your-project"
version = "0.1.0"
description = "..."
readme = "README.md"
requires-python = ">=3.13"
dependencies = []

[dependency-groups]
dev = [
    "pre-commit>=4.6.0",
]
```

### `ruff.toml`
```toml
[lint]
# pyflakes, pycodestyle, isort, bugbear
select = ["F", "E", "W", "I001", "B"]
```

### `.pre-commit-config.yaml`
```yaml
fail_fast: true

repos:
  - repo: https://github.com/charliermarsh/ruff-pre-commit
    rev: v0.15.12
    hooks:
      - id: ruff-format
      - id: ruff-check
        files: .
        args: [--fix, --exit-non-zero-on-fix]

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: "v1.20.2"
    hooks:
      - id: mypy
        args:
          [
            --ignore-missing-imports,
            --explicit-package-bases,
            --install-types,
            --non-interactive,
          ]

  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-json
      - id: check-toml
```

### `.gitignore`
```
__pycache__/
*.py[oc]
build/
dist/
wheels/
*.egg-info
.venv
```

## Bootstrap Commands

```bash
uv init
uv add --group dev pre-commit
uv run pre-commit install
```

## Project Profiles

Same base, additive tweaks per team:

| Profile | Extra dev deps | Config tweaks |
| --- | --- | --- |
| Backend/API | none — layer `loka-setup-fastapi` | none — base `ruff.toml`/mypy hook hold as-is |
| Data | `jupyter`, `ipykernel`, `nbstripout` | add the `nbstripout` pre-commit hook below to keep notebook outputs out of diffs |
| ML | `jupyter`, `ipykernel`, `nbstripout` (+ framework deps at feature time, e.g. `numpy`/`torch`) | same `nbstripout` hook; add `exclude: ^(notebooks/\|experiments/)` to the mypy hook entry if exploratory scripts shouldn't be type-checked |

Add to `.pre-commit-config.yaml` (data/ML profiles only):
```yaml
  - repo: https://github.com/kynan/nbstripout
    rev: 0.8.1
    hooks:
      - id: nbstripout
```
