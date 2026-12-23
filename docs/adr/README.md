# Architecture decision records

One file per decision: context, decision, consequences, and when to revisit. Status is Accepted, Superseded or Proposed.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-three-terraform-stacks.md) | Three Terraform stacks with separate state (bootstrap, persistent, runtime) | Accepted |
| [0002](0002-guardrail-tier-and-data-residency.md) | Guardrail tier is a variable; Standard tier allowed only because data is synthetic | Accepted, revisit before real data |
| [0003](0003-async-runs-and-polling.md) | Async runs: `POST /runs` + polling `GET /runs/{id}` | Accepted |
| [0004](0004-in-house-model-gateway.md) | Small in-house model gateway, no LiteLLM | Accepted |
| [0005](0005-ports-and-adapters-for-mock-mode.md) | Each stage behind an interface with a local (MOCK) and an AWS adapter | Accepted |
| [0006](0006-private-networking-endpoints-vs-nat.md) | Interface VPC endpoints instead of a NAT gateway by default | Proposed, needs pricing in Phase 4 |
| [0007](0007-semantic-cache-scope.md) | Semantic cache only for general policy questions, partitioned key | Accepted |
