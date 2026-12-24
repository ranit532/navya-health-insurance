# Part 2: The cloud architecture and how cost is controlled

## Target AWS design (designed, partly written, not yet deployed)

| Layer | AWS service | Why |
|---|---|---|
| Website | Amazon S3 + CloudFront | Static React app with security headers |
| Login | Amazon Cognito | Demo users only, no self sign-up, MFA for adjusters and admins |
| Front door | API Gateway HTTP API with a JWT authorizer | Rejects calls without a valid token before they reach the app; throttling |
| Application | ECS Fargate running the FastAPI container | No servers to manage; private subnets, no public IP |
| Guardrails | Amazon Bedrock Guardrails (`ApplyGuardrail`) | Prompt-attack and sensitive-data checks on input and output |
| Knowledge | Bedrock Knowledge Base on Amazon S3 Vectors, Titan Text Embeddings v2 | Searchable, dated policy wordings |
| Models | Bedrock Converse with India inference profiles: `in.anthropic.claude-sonnet-5` (primary), `in.anthropic.claude-sonnet-5-6` (challenger and judge), `in.anthropic.claude-haiku-5-5` (cheap tasks) | Data stays on India-region routing |
| Cache | ElastiCache Serverless for Valkey with vector search | Semantic cache |
| Data | DynamoDB (runs, events, token vault, review queue, audit log), S3 (documents) | Encrypted with KMS |
| Ingestion | S3 upload → EventBridge → Step Functions → Lambda | Validates, scans, versions and indexes new documents |
| Observability | OpenTelemetry → CloudWatch and X-Ray | Traces and metrics |

Only three things face the internet: CloudFront, the Cognito login, and the HTTP API. Everything else is
private and reached through VPC endpoints.

## Three Terraform stacks with separate state

All infrastructure is code (Terraform). Nothing is created by clicking in the console. The infrastructure
is split into three stacks, so stopping the system can never touch the data:

| Stack | Contents | Lifetime |
|---|---|---|
| `infra/bootstrap` | Terraform state bucket (versioned, KMS-encrypted, protected from deletion), GitHub OIDC roles | Created once |
| `infra/persistent` | Data stores, knowledge base, guardrail, Cognito, the HTTP API and its fixed URL, CloudFront, ingestion, budgets, auto-stop job | Always on, near-zero idle cost |
| `infra/runtime` | ECS service, ElastiCache, VPC endpoints or NAT, API routes and VPC link: anything billed by the hour | Exists only while testing |

## Start and stop scripts (planned)

- `scripts/start.sh --hours N`:
  1. Plans the runtime stack and shows the hourly cost.
  2. Asks for confirmation.
  3. Creates the auto-stop schedule **before** anything billable.
  4. Applies, waits until healthy, runs a smoke test.
  5. Prints the URL and the stop time.
- `scripts/stop.sh`: destroys only the runtime stack, then checks directly with AWS that no hourly
  resources are left: ECS tasks, the cache, VPC endpoints, NAT gateways, load balancers and Elastic IPs.
- **Auto-stop:** if someone forgets, an EventBridge Scheduler rule triggers a CodeBuild job that destroys
  the runtime stack at the session expiry time and every night at 23:00 India time. It emails the result.
- **Backups:** an AWS Budget alerts at 50%, 80% and 100% of 50 USD a month. A kill switch and a daily token
  limit in the gateway stop model spending.

Why not just scale to zero? Because VPC endpoints, NAT gateways, load balancers and caches still bill by
the hour. They must be destroyed, not paused.

## Safety rules for infrastructure changes

- No AWS change without a saved plan (`terraform plan -out=tfplan`), a cost estimate, and explicit
  approval. Apply only that saved plan.
- Every provider is locked to one AWS account ID; every script checks the account first.
- GitHub Actions uses short-lived OIDC credentials, never stored keys. CI never applies infrastructure.
- Checkov and Trivy scan the Terraform; a reviewer checks every change before approval.

## Suggested visuals

- An AWS diagram with persistent resources in blue and runtime resources in orange, dashed.
- A timeline: start.sh creates the orange boxes, stop.sh removes them, and the blue boxes stay.
- An alarm clock (auto-stop) next to the orange runtime box.
