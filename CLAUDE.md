# CLAUDE.md: Navya Health Insurance (repo `navya-health-insurance`)

## Purpose
A GenAI pipeline on AWS for a **fictional** Indian health insurer, with **synthetic data only**.
It takes a claim by chat with documents, extracts structured data, cites the policy clauses in force
on the date of loss, flags missing documents and drafts a triage note.
**It never approves, denies or prices a claim. A human adjuster decides.**
The full specification is in `docs/PROMPT.md`.

## Pipeline stages (use these numbers in code, traces, UI and diagrams)
| Stage | What |
|---|---|
| 0a | Edge and login: API Gateway HTTP API + JWT authorizer, Cognito |
| 0b | Session and access: tenant, role and policy IDs from the token, never the body |
| 1 | Input guardrails: Bedrock `ApplyGuardrail` + tokeniser (Aadhaar, PAN, policy no. into KMS-encrypted DynamoDB with TTL) |
| 2 | Semantic cache: ElastiCache Serverless (Valkey) vector search. Key `tenant\|role\|product\|wording_version\|prompt_version\|model_id`, 0.95 threshold, general questions only |
| 3 | RAG: Bedrock Knowledge Base on S3 Vectors, `amazon.titan-embed-text-v2:0`. Filter `effective_from <= date_of_loss < effective_to` |
| 4 | Model gateway: in-house Python (timeouts, retry with jitter, circuit breaker, fallback, tenant token budget, kill switch) |
| 5 | LLM: `in.anthropic.claude-sonnet-5` primary; `in.anthropic.claude-sonnet-5-6` challenger/judge; `in.anthropic.claude-haiku-5-5` cheap tasks |
| 6 | Observability: OpenTelemetry to CloudWatch + X-Ray; Langfuse only if `enable_langfuse` |
| 7 | Evaluation: promptfoo + Ragas |
| 8 | Output validation: structured outputs, Pydantic, one repair, citation check, output guardrail |
| 8b | Human review: adjuster queue + append-only audit log |

Requests are async: `POST /runs` returns `run_id`; each stage writes an event; UI polls `GET /runs/{id}`.

## Run modes
`MOCK` (laptop, fake model, $0), `DRY_RUN` (stops before the LLM), `LIVE`. Every response shows its mode.
Mock output must never look like a real result.

## Where things live
- `infra/bootstrap` state bucket, GitHub OIDC; `infra/persistent` always on; `infra/runtime` created by start.sh, destroyed by stop.sh; `infra/modules/*`
- `scripts/` start, stop, status, extend, deploy-app, seed-data, create-demo-users, teardown-all
- `data/generator/` seeded synthetic data; `prompts/<name>/vN.yaml` versioned prompts
- `app/` FastAPI + pipeline stages (ports/adapters: MOCK local, AWS Bedrock); `evals/` harness, promptfoo, Ragas
- `frontend/` React 19 + Vite + Tailwind 4; token in memory only; e2e in `frontend/e2e/` (page reload signs out)
- `docs/` threat model, ADRs (`docs/adr/`), verification log, cost, outside-terraform list, diagrams (`docs/diagrams/`)
- `.githooks/` pre-commit (gitleaks, terraform fmt, ruff), post-commit auto-push (never main), pre-push
- `.claude/hooks/guard.py` PreToolUse guard (tests in `.claude/hooks/tests/`)

## Commands
```bash
uv sync --all-groups                 # Python tooling (3.12)
uv run pytest -q                     # tests incl. guard hook
bash tests/repo/test_gitignore.sh    # proves secrets/state/plans are ignored
make lint                            # ruff, mypy, shellcheck, terraform fmt/validate, tflint, checkov, gitleaks
make diagrams                        # regenerate docs/diagrams/*.png|svg
make dev                             # MOCK API :8000 + React :5173 (no AWS); `make mock` = docker compose
make evals-smoke                     # eval gate against evals/targets.yaml
make web-test                        # frontend lint, typecheck, vitest, build, Playwright
git config core.hooksPath .githooks  # enable repo hooks (once per clone)
```
Terraform is 1.17.3 (`.terraform-version`). On this machine call `/opt/homebrew/bin/terraform` (tfenv);
an old 1.13 binary is earlier on PATH.

## Settings
`AWS_REGION=ap-south-1` always passed explicitly (CLI default region differs). `ENV=dev`,
`SESSION_HOURS=4`, `NIGHTLY_STOP=23:00 Asia/Kolkata`, `MONTHLY_BUDGET_USD=50`.
Account ID, profile and alert email live only in git-ignored `*.tfvars` / `backend.local.hcl`.

## Hard rules
**Approval**
- No AWS create/change/delete without approval: `terraform plan -out=tfplan`, show resources + cost,
  wait for `APPLY APPROVED <stack>`, apply only that plan. Stale plan means plan and ask again.
- The user approves each `start.sh` / `stop.sh` run. Never pass `--yes`.
- Never destroy bootstrap/persistent without `DESTROY APPROVED <stack>`.
- Stop at the end of each phase and wait for `proceed`.
- Before each APPLY request: Checkov, Trivy, reviewer subagent; show internet exposure, new IAM, open findings.

**Credentials**
- Never ask for, print, read or copy keys/passwords/tokens or `~/.aws/credentials`.
- If a credential is pasted, do not use or repeat it: tell the user to deactivate it and make a new one.
- No root keys. Every provider has `allowed_account_ids`; every script checks the account ID first.
- Never commit secrets, `.env`, state, plans, tfvars, real personal data, the account ID or the user's email.
- Secret in a commit: stop pushing, tell the user; revoke first (history cleaning is not enough).

**Terraform only**
- Every AWS resource is created by Terraform. No console, no `aws ... create-*`, no `local-exec` infra.
- Allowed outside Terraform is listed in `docs/outside-terraform.md`.
- Verify every resource type, model ID and profile ID; record URL + date in `docs/verification.md`.
- Only `in.*` Bedrock inference profiles. The guard hook blocks the cross-region global ones.

**Git**
- Never push to `main`, force-push or merge. Work on `feat/phase-N-<name>`; one PR per phase.
- Conventional Commits. No AI co-author trailers (the user is the sole contributor).

**Honesty**
- Never say something works unless it was run and seen working. List what was not tested.
- Never call the app "secure": say what was tested and what was not.
- Never lower an eval target quietly.

## Phase report format
What was built, commands run and results, what was NOT tested, current AWS cost state, risks,
what is needed from the user. After any phase that used AWS: run `status.sh`, offer `stop.sh`.
