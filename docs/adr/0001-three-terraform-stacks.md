# ADR-0001: Three Terraform stacks with separate state

**Status:** Accepted, 2026-12-23

## Context
The owner pays for hourly resources (ECS tasks, ElastiCache Serverless, interface endpoints) and wants them to
exist only while testing. Destroying them must never risk the data, the login users or the public URL.

## Decision
- `infra/bootstrap`: state bucket, KMS key for state, GitHub OIDC provider and roles. Applied once, by hand.
- `infra/persistent`: everything with near-zero idle cost (S3, DynamoDB on-demand, Knowledge Base on S3 Vectors,
  guardrail, Cognito, HTTP API, CloudFront, Lambda, Step Functions, VPC and gateway endpoints, budgets, auto-stop job).
- `infra/runtime`: everything billed by the hour. Created by `start.sh`, destroyed by `stop.sh` and the auto-stop job.
- Each stack has its own state key in the S3 backend with `use_lockfile = true`. Runtime reads persistent outputs
  through `terraform_remote_state` (read-only), never the other way round.
- `prevent_destroy` on the state bucket and main data stores.

## Consequences
- `stop.sh` can only ever touch runtime state. A mistake there cannot delete data.
- The HTTP API and its URL live in persistent; only routes/integration/VPC link are runtime. So the URL is stable.
- Two applies are needed for a first deployment. Acceptable.
