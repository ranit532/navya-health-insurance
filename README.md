---
noteId: "42eab800ff6311f1b2aa3dd0c3c0a0cd"
tags: []

---

# Navya Health Insurance

Claims intake and coverage platform on AWS, with a GenAI pipeline at its core.

A customer submits a claim by chat, with documents. The platform extracts structured data, cites the policy
clauses in force on the date of loss, flags missing documents and drafts a triage note for an adjuster.
**It never approves, denies or prices a claim. A human adjuster decides.**

**Status:** Phases 0-2 are built and tested in MOCK mode. AWS deployment starts with Phase 3; nothing is
deployed yet.

**Data:** every record comes from the seeded generator in `data/generator` (seed 42). No real customer data
is used or committed.

## Architecture

![Navya Health Insurance architecture on AWS](docs/diagrams/00-architecture.png)

The platform runs in `ap-south-1` and uses only India (`in.*`) Amazon Bedrock inference profiles.
Resources with a solid border belong to the **persistent** stack and stay up at near-zero idle cost. Resources
marked *runtime* (ECS on Fargate, ElastiCache Serverless, VPC endpoints) are created by `scripts/start.sh`
and destroyed by `scripts/stop.sh`, and an EventBridge Scheduler plus CodeBuild job destroys them automatically
at session expiry and every night at 23:00 IST. Every call from the pipeline to AWS services stays inside the VPC.

This is the target design; it is checked against `terraform state list` after each deployment. All diagrams
are generated from code in [docs/diagrams](docs/diagrams/); regenerate them with `make diagrams`.

### How a request flows

A request starts a run and returns at once, because API Gateway HTTP APIs time out after 30 seconds:
`POST /runs` returns a `run_id`, every stage writes an event (status, duration, tokens, cost, masked input
and output) and the web app polls `GET /runs/{id}` to light up each stage on the Pipeline trace screen.

![Request flow, stages 0a to 8b](docs/diagrams/02-request-flow.png)

| Stage | What happens | Built with |
|---|---|---|
| 0a Edge and login | HTTPS, sign-in, JWT check, throttling | API Gateway HTTP API, Cognito (PKCE, MFA for staff) |
| 0b Session and access | Tenant, role and policy IDs come from the token, never the request body; every record is ownership-checked | FastAPI on ECS Fargate |
| 1 Input guardrails | Blocks prompt attacks; Aadhaar, PAN, policy numbers, phones and emails are replaced by tokens kept in a KMS-encrypted vault with TTL. Uploaded documents and retrieved text are screened too | Bedrock `ApplyGuardrail`, DynamoDB |
| 2 Semantic cache | General policy questions only, never claim-specific. Key `tenant\|role\|product\|wording_version\|prompt_version\|model_id`, similarity 0.95 | ElastiCache Serverless (Valkey) |
| 3 RAG | Retrieves clauses in force on the date of loss: `effective_from <= date_of_loss < effective_to` | Bedrock Knowledge Base on S3 Vectors, Titan Text Embeddings v2 |
| 4 Model gateway | Kill switch, tenant token budget, timeouts, retry with jitter, circuit breaker per model, fallback chain | In-house Python module |
| 5 LLM | Drafts the triage note or answer with a forced structured output | Claude Sonnet 5 (primary), Sonnet 5.6 (challenger, judge), Haiku 5.5 (extraction, repair); `in.*` profiles |
| 8 Output validation | Pydantic schema, citations must be retrieved and in force, no decision language, no raw identifiers, output guardrail; one repair, else a safe message and human review | Pydantic, Bedrock Guardrails |
| 7 Evaluation | Online scores on every answer (citation validity, groundedness, no decisions, no identifiers, missing documents); offline promptfoo and Ragas gates in CI | `evals/`, promptfoo, Ragas |
| 8b Human review | The adjuster accepts, corrects or returns the draft; every action goes to a hash-chained, append-only audit log | DynamoDB |
| 6 Observability | One span per stage, masked logs, metrics and alarms | OpenTelemetry, X-Ray, CloudWatch |

Run modes: **MOCK** (laptop, fake model, $0), **DRY_RUN** (deployed pipeline stops before the LLM and shows the
prompt, model, tokens and estimated cost) and **LIVE**. Every response and screen shows its mode.

### Deployment and stacks

![AWS deployment](docs/diagrams/01-aws-deployment.png)

| Stack | Lifetime | Contents |
|---|---|---|
| `infra/bootstrap` | Once | Terraform state bucket (versioned, KMS), GitHub OIDC provider and roles |
| `infra/persistent` | Always on, near-zero idle cost | S3, DynamoDB, Knowledge Base and S3 Vectors, guardrail, Cognito, HTTP API, CloudFront, ingestion (Lambda, Step Functions, EventBridge, SQS), VPC with gateway endpoints, ECR, KMS, budgets, auto-stop job |
| `infra/runtime` | Created by `start.sh`, destroyed by `stop.sh` | ECS service, ElastiCache Serverless, VPC link and routes, interface VPC endpoints |

### Document ingestion

Policy wordings are uploaded to S3; EventBridge starts a Step Functions workflow that validates the file,
scans it for personal data, registers the version, starts the Knowledge Base sync and clears affected cache
entries (only when the cache exists). Failures go to an SQS dead-letter queue, and a nightly job reconciles S3
against the document registry. Ingestion works while the runtime stack is stopped.

![Document ingestion](docs/diagrams/03-document-ingestion.png)

### Start, stop and auto-stop

`scripts/start.sh` confirms the expiry schedule exists before creating anything billable. `scripts/stop.sh`
destroys only the runtime stack, then checks ECS, ElastiCache, VPC endpoints, NAT, load balancers and Elastic
IPs directly. If you forget, EventBridge Scheduler runs a CodeBuild job that destroys the runtime stack at
session expiry (4 hours by default) and every night at 23:00 IST. AWS Budgets alert at 50, 80 and 100% of
50 USD a month as a backup.

![Start and stop lifecycle](docs/diagrams/04-start-stop-lifecycle.png)

### CI/CD

GitHub Actions authenticates to AWS with OIDC (no stored keys) and every action is pinned by commit SHA. Each
pull request runs ruff, mypy, pytest, frontend lint, tests, build and Playwright, Terraform fmt, validate,
test, tflint, Checkov, Trivy, gitleaks and shellcheck; changes to prompts, RAG, models or schemas also run
the eval gate. CI never applies infrastructure.

![CI/CD](docs/diagrams/05-cicd.png)

## Project status

| Phase | Scope | State |
|---|---|---|
| 0 Foundations | Repo, hooks, guard, CI, bootstrap Terraform, threat model, ADRs, diagrams | Done (bootstrap not yet applied) |
| 1 Data | Seeded generator: 500 customers, 800 policies, 1,200 claims, 202 PDFs, 300 golden questions, 100 extraction and 100 adversarial cases | Done |
| 2 Application | Pipeline stages, FastAPI, evals, React app, Test lab | Done (MOCK; AWS adapters written, not yet called) |
| 3 Persistent AWS | Persistent stack, ingestion, Knowledge Base, hosting, budget, auto-stop | Next |
| 4 Runtime and scripts | Runtime stack, start/stop scripts, DRY_RUN then LIVE | Planned |
| 5 Cache, telemetry, evals | Semantic cache, dashboards, alarms, eval gates | Planned |
| 6 Hardening | Fault and load tests, security review, runbooks, production plan | Planned |

Offline evals in MOCK meet all five targets (faithfulness, context recall, citation validity, extraction F1,
critical red-team). They prove the plumbing, not model quality; that needs LIVE runs.

## Repository layout

```
app/            FastAPI API and pipeline stages (MOCK and AWS adapters)
data/generator/ seeded dataset generator (customers, policies, wordings, claims, PDFs, eval sets)
evals/          eval harness, targets, promptfoo and Ragas configs
prompts/        versioned prompts (prompts/<name>/vN.yaml)
frontend/       React 19 + Vite + Tailwind web app, Playwright e2e tests
infra/          Terraform: bootstrap (written); persistent, runtime, modules (Phases 3-4)
scripts/        (Phase 4) start, stop, status, extend, deploy-app, seed-data, create-demo-users
docs/           specification, threat model, ADRs, diagrams, data dictionary, NotebookLM series
```

## Run it locally (MOCK, no AWS cost)

Optional: useful for a quick look without AWS.

Needs Python 3.12 with `uv`, Node 26, and optionally Docker.

```bash
uv sync --all-groups
make data                          # generated dataset (seed 42) into data/output
cd frontend && npm ci && cd ..
make dev                           # API on :8000 + React app on http://localhost:5173
```

Or with Docker Compose (needs the compose plugin: `brew install docker-compose`):

```bash
make mock                          # React app on http://localhost:8080, API on :8000
```

Sign in with one of the demo users (claimant, adjuster, admin). The dev login exists only in MOCK and is
refused when `ENV=prod`. In AWS the app will use Cognito.

| Screen | What it shows |
|---|---|
| Overview | Mode, runs, tokens, estimated cost, tenant token budget, kill switch, models, cache |
| Claims assistant | Ask a coverage question or submit a claim, DRY_RUN or LIVE; answers link to the cited clause |
| Pipeline trace | Stages 0a-8b light up; click a stage for masked input/output, chunks, cache score, guardrail, retries, validation, online eval scores |
| Data explorer | Customers, policies, claims, documents (PDF viewer), dated wordings |
| Test lab | 10 one-click scenarios with expected against actual |
| Adjuster queue | Accept, correct or return drafts; hash-chained audit log |
| Evaluations | Offline eval results against targets, latest against previous |
| Architecture | The generated diagrams |

If the API is not reachable, the site shows "System is stopped, run scripts/start.sh" with the diagrams,
a recorded trace and a bundled masked data sample.

## Tests and checks

```bash
uv run pytest -q                   # guard hook, data generator, pipeline, API security, scenarios
make evals-smoke                   # eval smoke set with the target gate
make evals                         # full eval set
make web-test                      # frontend lint, typecheck, unit, build, Playwright e2e
make lint                          # ruff, mypy, shellcheck, terraform, tflint, checkov, trivy, gitleaks
```

MOCK evals prove retrieval, citations, guardrails, validation and access control. They do not measure model
quality: that needs LIVE runs.

## Docs

- [Specification](docs/PROMPT.md)
- [Threat model](docs/threat-model.md)
- [Architecture decisions](docs/adr/README.md)
- [Verification log](docs/verification.md) (resource types, model IDs, account blockers)
- [Actions outside Terraform](docs/outside-terraform.md)
- [Data dictionary](docs/data-dictionary.md) (dataset, ingestion ideas in plain language)
- [Prompts](prompts/README.md)
- [NotebookLM explainer series](docs/notebooklm/PROMPTS-and-how-to.md)
