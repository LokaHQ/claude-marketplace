# Loka’s Claude marketplace

Free Claude skills and plugins from [Loka](https://www.loka.com/). Browse them, and read each one’s files, at https://lokahq.github.io/loka-marketplace/

## Install

In a terminal, with Claude Code 2.1.292 or later:

```bash
claude plugin install <name> --marketplace LokaHQ/claude-marketplace
```

In Claude or Cowork: **Customize › Plugins › Add marketplace**, then paste `LokaHQ/claude-marketplace`.

| Name | What it does |
| --- | --- |
| `text-humanizer` | Rewrites AI-drafted text so it reads like a person wrote it, without adding or dropping any facts. |
| `prompt-review` | Scores a prompt against a six-part rubric based on Anthropic’s prompting guidance and returns a rewrite with a before-and-after score. |
| `git-workflow` | Checks your changes for bugs before you commit, writes Conventional Commits, opens pull requests, sorts review comments and resolves merge conflicts. |
| `python-repo-setup` | Sets up a new Python repo with uv, ruff, mypy and pre-commit, then adds FastAPI, Postgres with Alembic, real database tests or a data engineering layout. |
| `aws-cdk-ts` | Writes, deploys and troubleshoots AWS CDK v2 projects, checking every API against the official docs. |
| `terraform` | Scaffolds and runs AWS Terraform and OpenTofu projects safely: modules, remote state, OIDC deploy roles, tagging and CI, with care before every apply. |
| `terragrunt` | Sets up an AWS multi-account Terragrunt layout with AWS Organizations, remote state, cross-account roles and a plan-and-apply pipeline. |
| `aws-boto3` | Writes boto3 code checked against the official AWS docs, with pagination, retries and error handling done right. |
| `strands-agentcore-docs` | Answers Strands Agents and Amazon Bedrock AgentCore questions from the live official docs instead of memory, before writing any code. |
| `devops-docs` | Reads your Terraform, CDK and CI code and writes an infrastructure handover doc and a runbook, flagging where existing docs have drifted. |
| `rubric-review` | Reviews a document, call transcript or piece of copy against a rubric you can swap, and returns a score per criterion with the quote it rests on. Includes four rubric templates and a way to check scores against your own audits. |
| `aws-cost-estimate` | Reads a statement of work, prices each AWS service with the AWS Pricing MCP server, and gives you an editable spreadsheet and a formatted estimate. |

This repository is generated. Changes made here are overwritten by the next release.
