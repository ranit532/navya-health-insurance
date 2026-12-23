# ADR-0006: Interface VPC endpoints instead of a NAT gateway (proposed)

**Status:** Proposed, 2026-12-23. Final once Phase 4 prices are looked up with the AWS Pricing API.

## Context
ECS tasks in private subnets need Bedrock, ECR, CloudWatch Logs, SSM, DynamoDB and S3. Options: one NAT gateway
(hourly + per-GB, gives general internet egress) or interface endpoints (hourly per endpoint per AZ, no egress).

## Decision (proposed)
Default to endpoints with no internet egress: S3 and DynamoDB gateway endpoints (free, persistent stack), and
interface endpoints for `bedrock-runtime`, `bedrock-agent-runtime`, `ecr.api`, `ecr.dkr`, `logs`, `ssm`,
`xray` in one AZ, created only in the runtime stack. NAT stays as an option behind a variable.

## Consequences
- No path from the containers to the internet, which limits data exfiltration after a compromise.
- About 7 interface endpoints in one AZ bill by the hour while running. `docs/cost.md` will compare this with NAT.
