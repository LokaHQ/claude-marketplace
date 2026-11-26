# Central CIDR registry

A single YAML file, checked into the repo, that prevents CIDR collisions across accounts as the org grows — not a full IPAM system, just a lightweight allocation ledger.

```yaml
accounts:
  management:                        { name: "Management",                      cidr: "10.0.0.0/16",  status: "active" }
  workloads_<workload-type>_dev:        { name: "Workloads - <type> - Dev",        cidr: "10.10.0.0/16", status: "active" }
  workloads_<workload-type>_stage:      { name: "Workloads - <type> - Stage",      cidr: "10.20.0.0/16", status: "active" }
  workloads_<workload-type>_production: { name: "Workloads - <type> - Production", cidr: "10.30.0.0/16", status: "active" }
```

Conventions:

- One `/16` per account. Reserve a `/16` block range per tier (e.g. `10.10.0.0/16`–`10.19.0.0/16` for dev, `10.20.x`–`10.29.x` for stage, `10.30.x`–`10.39.x` for production) so a glance at the CIDR tells you the tier, and tiers never collide with each other even as accounts are added independently.
- `status: active | inactive` — set `inactive` rather than deleting an entry for a decommissioned account, so the CIDR isn't accidentally reassigned while references to it might still exist elsewhere (state files, security group rules in peer accounts).

## What this file is for, and what it is not

Consumed to build allow-lists for cross-account connectivity — e.g. a shared-services account's VPC Endpoint Service only needs to accept traffic from the CIDRs of accounts with `status: active`:

```hcl
locals {
  registry              = yamldecode(file("${get_path_to_repo_root()}/config/vpc-cidrs.yaml"))
  active_workload_cidrs = [for k, v in local.registry.accounts : v.cidr if v.status == "active"]
}
```

**It is not the source of truth for an account's own subnetting.** Per-account subnet CIDRs (the actual public/private subnet carve-out within that account's `/16`) still live in that account's own `infra/terragrunt.hcl` inputs — this registry only prevents two different accounts from being handed overlapping `/16` blocks in the first place. Check it before assigning a new account's CIDR (`new-account-scaffold.md` step 6), and add the new entry as part of that same step.
