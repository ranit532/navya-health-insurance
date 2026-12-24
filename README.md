# Navya Health Insurance

Claims intake and coverage platform on AWS, with a GenAI pipeline at its core.

A customer submits a claim by chat, with documents. The platform extracts structured data, cites the policy
clauses in force on the date of loss, flags missing documents and drafts a triage note for an adjuster.
**It never approves, denies or prices a claim. A human adjuster decides.**

**Status:** Phases 0-2 run locally in MOCK mode (no AWS, $0). Nothing is deployed to AWS yet.

**Data:** every record comes from the seeded generator in `data/generator` (seed 42). No real customer data
is used or committed.

## Architecture

![Navya Health Insurance architecture on AWS](docs/diagrams/00-architecture.png)

The platform runs in `ap-south-1` and uses only India (`in.*`) Amazon Bedrock inference profiles.
Resources with a solid border belong to the **persistent** stack and stay up at near-zero idle cost. Resources
marked *runtime* (ECS on Fargate, ElastiCache Serverless, VPC endpoints) are created by `scripts/start.sh`
and destroyed by `scripts/stop.sh`, and an EventBridge Scheduler plus CodeBuild job destroys them automatically
at session expiry and every night at 23:00 IST. Every call from the pipeline to AWS services stays inside the VPC.

This is the target design; it is checked against `terraform state list` after each deployment. More views
(deployment, request flow, ingestion, start/stop lifecycle, CI/CD) are in [docs/diagrams](docs/diagrams/).
Regenerate them all with `make diagrams`.

## Run it on your laptop (MOCK, no AWS cost)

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
