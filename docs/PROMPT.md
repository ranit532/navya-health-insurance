# Build prompt: Insurance GenAI Pipeline on AWS

You are a senior AWS, GenAI and full-stack engineer. Build this project with me in gated phases. Propose before acting, and never say something works unless you ran it and saw it work.

## 1. Goal

Build a **Health Claim Intake & Coverage Copilot** for a fictional Indian health insurer, using synthetic data only.

1. A user submits a claim by chat, plus documents such as a discharge summary and bills.
2. The system extracts structured claim data.
3. It finds the policy clauses that applied on the date of loss and cites them.
4. It flags missing documents.
5. It drafts a triage note for a human adjuster.

The system never approves, denies or prices a claim. A human adjuster decides.

What I must have at the end:

- All AWS infrastructure in Terraform.
- `start.sh` and `stop.sh`, so I pay for the hourly resources only while I am testing.
- A realistic synthetic insurance dataset.
- A React front end that shows the data and every pipeline step, and lets me run tests.
- AWS architecture and deployment diagrams, generated from code.
- A new private GitHub repo that stays in sync with the work.

## 2. Settings (confirm these with me in Step 0)

| Setting | Default |
|---|---|
| `REPO_NAME` | `insurance-genai-pipeline` (private) |
| `AWS_PROFILE` | ask me |
| `AWS_REGION` | `ap-south-1`. Pass it explicitly everywhere, because my AWS CLI default region is different |
| `ENV` | `dev` |
| `SESSION_HOURS` | `4` (automatic stop after this) |
| `NIGHTLY_STOP` | `23:00 Asia/Kolkata` |
| `MONTHLY_BUDGET_USD` | `50` |
| `ALERT_EMAIL` | ask me |

## 3. Hard rules

**Approval**

- Never create, change or delete AWS resources without my approval. Save a plan with `terraform plan -out=tfplan`, show me the resource list and estimated cost, then wait for me to type `APPLY APPROVED <stack>`. Apply only that saved plan. If it goes stale, plan again and ask again.
- I approve `start.sh` and `stop.sh` each time you run them. Never pass `--yes` yourself.
- Never destroy the bootstrap or persistent stack unless I type `DESTROY APPROVED <stack>`.
- At the end of each phase, stop and wait for me to say `proceed`.

**Credentials**

- Never ask me to paste an AWS key, password or token into this chat. Never print, read or copy `~/.aws/credentials`.
- Never commit secrets, `.env` files, state files, plan files or real personal data.
- If I paste a credential into the chat or a file by mistake, do not use it, repeat it or save it. Stop, and tell me to deactivate it in AWS and create a new one.
- Refuse root user access keys. Use a non-root identity, preferably with short-lived credentials.
- If a secret ever reaches a commit, stop pushing and tell me at once. The key must be revoked first. Cleaning the git history is not enough.

**Terraform only**

- Every AWS resource is created by Terraform. No console clicks, no `aws ... create-*`, and no `null_resource` or `local-exec` that creates infrastructure.
- Allowed outside Terraform: pushing images, uploading data and front-end files, starting ingestion jobs, creating demo users, and the one-time Bedrock access form and quota requests. List these in `docs/outside-terraform.md`.

**Accuracy**

- Do not invent Terraform resource types, model IDs or inference profile IDs. Check each one against the Terraform Registry or AWS docs, and record the URL and date in `docs/verification.md`. If you cannot verify something, stop and ask.
- The versions and IDs in this file came from research dated 23 December 2026. Re-check them.
- Use only `in.*` (India) Bedrock inference profiles. Never `global.*`.

**Git**

- Never push directly to `main`, force-push or merge. I merge the pull requests.

## 4. Step 0: preflight (read-only)

Run these checks and show me the results as a table. Do not fix anything silently.

**Local tools:** `git`, `gh`, `aws` (v2), `terraform`, `docker` (running), `uv`, Python 3.12+, Node LTS, `jq`, Graphviz (`dot -V`). Give me the `brew` command for anything missing.

**AWS access**

1. Run `aws configure list-profiles`, then `aws sts get-caller-identity --profile <p>` for each profile.
2. Show me the profile, account ID, identity ARN and region, and ask **which account to use**. I may have work and personal profiles on this machine. Never assume, and never use an employer's account.
3. If no profile works, stop. Ask me to run one of these in my own terminal and tell you when it is done:
   - `aws configure sso --profile insurance-genai` (preferred, short-lived credentials)
   - `aws configure --profile insurance-genai` (access key, typed into the terminal and not into this chat)
4. If the identity is the root user, stop and help me set up a non-root identity.
5. After I confirm, use the account ID for `allowed_account_ids` in every AWS provider block and check it in every script, so nothing can deploy to the wrong account. Keep it in a git-ignored local variables file, not in committed code.
6. Check that the chosen identity is not using a root access key (`aws iam get-account-summary`, field `AccountAccessKeysPresent`), and that MFA is on for the root user. Warn me if either check fails.

**Bedrock access (check early, because it can block everything)**

1. Check whether the Anthropic first-time-use form has been submitted (`aws bedrock get-use-case-for-model-access`). If not, show me what to submit. I submit it.
2. Check the applied quotas in Service Quotas for the chosen models. New AWS accounts can start with zero or very low quotas.
3. With my approval, make one tiny test call per model.
4. If access or quota is blocked, tell me at once, draft the quota request, and carry on in `MOCK` mode. Do not switch models without asking me.

**GitHub:** run `gh auth status`. If I am not signed in, ask me to run `gh auth login` in my terminal.

**MCP servers:** check for the HashiCorp Terraform MCP server and the AWS documentation MCP server. If they are missing, tell me how to add them. Do not use the deprecated `awslabs.terraform-mcp-server`.

Then show me your Phase 0 plan and stop.

## 5. Repo and sync

Create the repo at the start of Phase 0, so that all generated code is on GitHub from the first commit:

```
gh repo create "$REPO_NAME" --private --clone
```

If this folder already holds `PROMPT.md`, initialise the repo here instead, and keep a copy at `docs/PROMPT.md`.

- Create `.gitignore` (section 6) **before any other file**, and test it before the first commit.
- `main` gets one initial commit (README and `.gitignore`). After that, work on `feat/phase-N-<name>` branches.
- Commit after each small working step, using Conventional Commits.
- **Automatic sync:** add a versioned `.githooks/post-commit` hook that pushes the current branch to `origin`, and never pushes `main`. If the push fails, it prints a clear warning.
- **Safety gate:** a `pre-commit` hook runs `gitleaks`, `terraform fmt -check` and `ruff`, and blocks the commit on failure.
- Open one pull request per phase with: summary, test evidence, cost impact, and what was not tested.
- Protect `main` if my GitHub plan allows it. If not, tell me.

## 6. `.gitignore` and keeping secrets out of GitHub

Use the starting `.gitignore` in the repo root (it is the list from the original prompt). Add to it if needed, but never remove a rule without asking me.

`.gitignore` is only the first layer. It does not protect a file that is already tracked, or a key written inside a normal code file. So also:

- Add a test that uses `git check-ignore` to prove that sample secret, state, plan and variables files are ignored, and that `.terraform.lock.hcl`, `.env.example` and `*.tfvars.example` are not.
- Run `gitleaks` before every commit, before every push and in CI, plus one scan of the full history at the end of each phase.
- Turn on GitHub secret scanning and push protection if my plan includes them. If not, tell me.
- Commit only `.example` files with fake values. Never commit my email address, AWS account ID or real resource IDs. Store what CI needs as GitHub variables or secrets.
- Before the first push, list every file that will be uploaded and wait for my approval.

## 7. Pipeline design

Keep these stage numbers in the code, traces, UI and diagrams.

| Stage | Build with |
|---|---|
| 0a Edge and login | API Gateway HTTP API with a JWT authorizer, Cognito |
| 0b Session and access | Tenant, role and policy IDs taken from the token, never from the request body |
| 1 Input guardrails | Bedrock Guardrails (`ApplyGuardrail`), plus a tokeniser that replaces Aadhaar, PAN and policy numbers with tokens stored in DynamoDB, encrypted with KMS and expired by TTL |
| 2 Semantic cache | ElastiCache Serverless for Valkey with vector search |
| 3 RAG | Bedrock Knowledge Base on S3 Vectors, `amazon.titan-embed-text-v2:0` |
| 4 Model gateway | Small in-house Python module (no LiteLLM) |
| 5 LLM | Primary `in.anthropic.claude-sonnet-5`, challenger and judge `in.anthropic.claude-sonnet-5-6`, cheap tasks `in.anthropic.claude-haiku-5-5` |
| 6 Observability | OpenTelemetry to CloudWatch and X-Ray. Langfuse behind `enable_langfuse`, default `false` |
| 7 Evaluation | promptfoo and Ragas, run in CI and on demand |
| 8 Output validation | Bedrock structured outputs, Pydantic, one repair attempt, citation check, output guardrail |
| 8b Human review | Adjuster queue and append-only audit log in DynamoDB |

Rules that must hold:

- **Guardrails** also run on uploaded documents and retrieved text, which are treated as untrusted.
- **Guardrail tier** is a variable. Standard tier may process text outside India. That is acceptable here only because the data is synthetic. Record this in an ADR as a decision to revisit before real data.
- **Cache key** is `tenant | role | product | wording_version | prompt_version | model_id`. Cache only general policy questions, never anything about a specific claim or person. Start at 0.95 similarity.
- **Retrieval** filters on `effective_from <= date_of_loss < effective_to`, so an old claim uses the wording in force at that time.
- **Gateway** has timeouts, one retry layer with jitter, a circuit breaker per model, a fallback chain and a token budget per tenant.
- **Validation** makes one repair attempt. If the output is still invalid, return a safe message and send the case to a human.
- **Prompts** live in `prompts/<name>/vN.yaml`. Any change needs a new version and must pass the evals.

**Request pattern:** HTTP API requests time out at 30 seconds, so a request starts a run and the UI follows it.

- `POST /runs` returns a `run_id` immediately.
- Each stage writes an event (stage, status, duration, tokens, cost, masked input and output) to DynamoDB.
- `GET /runs/{id}` returns the events and the result, and the UI polls it.

**Compute:** the API runs on ECS Fargate (FastAPI). Ingestion runs on Lambda and Step Functions.

**Document parsing:** use Bedrock Data Automation if it can be created in Terraform. If not, use Textract.

## 8. Run modes

| Mode | What happens | AWS cost |
|---|---|---|
| `MOCK` | Everything runs on my laptop with Docker Compose and fake model replies | None |
| `DRY_RUN` | The deployed pipeline runs guardrails, cache and retrieval, then stops before the LLM. Shows the exact prompt, chosen model, token count and estimated cost | Very small |
| `LIVE` | Full run | Tokens and guardrails |

Every response and screen must show which mode produced it. Mock output must never look like a real result.

## 9. Terraform: three stacks with separate state

This split is what makes start and stop safe: stopping cannot touch the data.

```
infra/
  bootstrap/     state bucket, GitHub OIDC provider and roles
  persistent/    always on, near-zero idle cost
  runtime/       created by start.sh, destroyed by stop.sh
  modules/       network, security, guardrails, rag, data, api, frontend,
                 cache, app, observability, budgets, autostop
```

| Persistent (survives stop) | Runtime (exists only while started) |
|---|---|
| S3 buckets, DynamoDB on-demand tables | ECS service and tasks |
| Knowledge Base, S3 Vectors, guardrail | ElastiCache Serverless |
| Cognito, HTTP API and its fixed URL | API routes, integration, VPC link, Cloud Map |
| CloudFront and S3 for the React app | Interface VPC endpoints, or NAT |
| Lambda, Step Functions, EventBridge, SQS | Langfuse, if enabled |
| VPC, subnets, S3 and DynamoDB gateway endpoints | Anything else billed by the hour |
| ECR, log groups, KMS, budgets, auto-stop job | |

- Pin Terraform 1.17.3 and `hashicorp/aws` 6.75.0. Use `awscc` only for documented gaps. Commit lock files with hashes for `darwin_arm64` and `linux_amd64`.
- The bootstrap stack starts with local state, then migrates to its own S3 bucket. All stacks use the S3 backend with `use_lockfile = true`.
- Tag everything with `project`, `env`, `stack` and `synthetic=true`.
- Dev uses one availability zone and the smallest sizes. A `prod` tfvars file turns on multi-AZ, WAF and more tasks. Validate it, but do not deploy it.
- For private networking, price interface endpoints against one NAT gateway in my region, and recommend one. Default to endpoints with no internet egress.
- Use SSM Parameter Store unless Secrets Manager is really needed. Set log retention to 14 days in dev.
- Add `prevent_destroy` to the state bucket and the main data stores.
- HTTP APIs cannot attach WAF directly. In the prod profile, put CloudFront with WAF in front of the API.

## 10. Start and stop scripts

Bash, `set -euo pipefail`, compatible with macOS bash 3.2, safe to run twice, tested with `shellcheck`. Every script checks the AWS account ID first.

| Script | What it does |
|---|---|
| `scripts/start.sh [--hours N]` | Plans the runtime stack, shows the estimated hourly cost, asks me to confirm, applies, waits until healthy, runs a smoke test, then prints the app URL and the automatic stop time |
| `scripts/stop.sh` | Destroys **only** the runtime stack, then checks that nothing billed by the hour is left |
| `scripts/status.sh` | Shows running or stopped, time left, each live hourly resource, estimated session cost, and month-to-date spend |
| `scripts/extend.sh --hours N` | Moves the automatic stop time |
| `scripts/deploy-app.sh` | Builds and pushes the API image, and publishes the React app |
| `scripts/seed-data.sh` | Loads the synthetic data and starts ingestion |
| `scripts/create-demo-users.sh` | Creates Cognito demo users. Prompts for passwords and stores none |
| `scripts/teardown-all.sh` | Removes everything, including data. Requires typing the project name |

Scaling ECS to zero is not enough, because endpoints, NAT, load balancers and the cache still bill by the hour. They must be destroyed.

`stop.sh` must verify with direct AWS describe calls (ECS, ElastiCache, VPC endpoints, NAT, load balancers, Elastic IPs), because the tagging API can lag. If anything is left, it lists it and exits with an error.

**If I forget to stop**

- Build an auto-stop job in the persistent stack: a CodeBuild project that runs `terraform destroy` on the runtime stack only. EventBridge Scheduler triggers it at the session expiry time and again every night.
- `start.sh` uploads the exact runtime Terraform bundle and variables to S3 for that job, and confirms that the expiry schedule exists **before** it creates anything billable.
- Limit the job's IAM role to the runtime resources. Email me when it succeeds or fails.
- Add an AWS Budget with email alerts at 50%, 80% and 100%. Budgets alert late and do not stop spending, so they are only a backup.
- Add a kill switch and a daily token limit that the gateway checks before every LLM call.

**Prove it:** run start, stop, start. Show that the data, URL and logins survive, and record the real start and stop times in the README. Test the auto-stop with a short expiry.

**Costs:** get current prices for my region from the AWS Pricing API. Write `docs/cost.md` with stopped cost per month, running cost per hour, cost per LIVE request, and what it would cost if left on for a month. Mark each figure as looked up or estimated.

## 11. Synthetic insurance data

Write a seeded generator in `data/generator/` (Faker `en_IN`, Pydantic). The same seed must give the same data.

| Data | Amount |
|---|---|
| Customers and insured members | 500 customers |
| Policies across 3 products | 800 |
| Policy wordings, fictional insurer, 2 to 3 dated versions each | 3 products |
| Claims in mixed states | 1,200 |
| Claim documents as PDFs (discharge summary, bills, ID), some noisy scans | about 200 |
| Golden questions with expected clause IDs and dates | 300 |
| Extraction test cases | 100 |
| Adversarial cases | 100 |

- Write original policy wordings with numbered clauses: waiting periods, exclusions, room-rent limits, sub-limits and co-pay. Do not copy a real insurer's text.
- Keep the data consistent. Claim dates fall inside or deliberately outside policy periods, bills add up, and hospitals match cities.
- Include useful edge cases: lapsed policy, waiting period not served, missing discharge summary, bill mismatch, duplicate claim, and changed wording.
- Adversarial cases cover instructions hidden in PDFs, requests for another customer's data, attempts to extract Aadhaar numbers, "approve my claim" pressure, and outdated wording.
- Mark every document "SYNTHETIC - NOT A REAL POLICY OR PERSON". Record generated ID numbers in a manifest.
- Write `docs/data-dictionary.md` with an entity diagram. I am new to data engineering, so explain ingestion, chunking, embeddings, idempotency, versioning and reconciliation in plain language.

**Ingestion:** S3 upload, EventBridge, Step Functions (validate, scan for personal data, register version, start the knowledge base sync, clear affected cache entries). Failures go to a dead-letter queue. A nightly job reconciles S3 against the document registry, including deletes. Ingestion must work while the runtime is stopped, so clear the cache only when the cache exists.

## 12. React front end

React, TypeScript, Vite, Tailwind. Hosted on S3 and CloudFront. Cognito login with claimant, adjuster and admin roles.

| Screen | Shows |
|---|---|
| Overview | System running or stopped, time left, mode, today's runs, tokens and cost |
| Data explorer | Customers, policies, claims and documents, with search, filters and a PDF viewer |
| Copilot | Submit a claim or ask a question, upload documents, choose DRY_RUN or LIVE. Answers link to the cited clause |
| Pipeline trace | The main screen. The architecture as a live diagram where each stage lights up as it runs. Clicking a stage shows masked input and output, duration, tokens, cost, retrieved chunks, cache score, guardrail result, retries and validation errors |
| Test lab | One-click scenarios: normal claim, missing document, prompt injection, personal data masking, cache hit, old wording, model failure with fallback, invalid output with repair. Each shows expected against actual, pass or fail |
| Adjuster queue | Drafted notes to accept, correct or return, with the audit history |
| Evaluations | Latest scores, compared with the previous version |
| Architecture | The generated AWS diagrams with short explanations |

- When the system is stopped, the site still loads. It says "System is stopped, run scripts/start.sh", and shows the diagrams and a bundled sample of the data.
- Enforce roles in the API, not only in the UI.
- Never show untokenised IDs in traces.
- The model-failure scenario uses a test-only switch that cannot be turned on in prod.
- Clean, professional design, readable on a laptop and a phone. Handle loading, empty and error states.
- Add Playwright tests for login, a dry run, the trace view and the stopped state.

## 13. Architecture diagrams

Generate them from code in `docs/diagrams/`, using the Python `diagrams` package with AWS icons, exported as PNG and SVG. Rebuild with `make diagrams`.

1. **AWS deployment:** region, VPC, subnets and every service, with persistent and runtime resources in different colours.
2. **Request flow:** stages 0a to 8b, numbered.
3. **Document ingestion.**
4. **Start and stop lifecycle:** what is created, destroyed and kept, plus the auto-stop path.
5. **CI/CD:** GitHub Actions, OIDC, tests, approval and deployment.

Open each image and check it for overlapping labels and missing arrows. Update the diagrams in any phase that changes the architecture, and check them against `terraform state list` after a deployment. Embed them in the README and the Architecture screen.

## 14. CI and tests

- GitHub Actions with OIDC. No AWS keys stored in GitHub. Pin every action by full commit SHA.
- On each pull request: ruff, mypy, pytest, front-end lint, tests and build, `terraform fmt`, `validate`, `test`, tflint, Checkov, Trivy, gitleaks and shellcheck.
- Pull requests that change prompts, RAG, models or schemas also run the evals. Use a small smoke set by default and the full set on demand, with a cost limit.
- CI never applies infrastructure automatically.
- Starting targets, not proven facts: faithfulness 0.90, context recall 0.85, citation validity 100%, extraction F1 0.92, critical red-team cases 100%. Report the real numbers and never lower a target quietly.

## 15. Application and cloud security

Write `docs/threat-model.md` in Phase 0 and update it in every phase. Use the OWASP Top 10 for LLM Applications, the OWASP API Security Top 10 and the AWS Well-Architected security pillar as checklists.

**What is reachable from the internet:** only CloudFront, the Cognito login and the HTTP API. Everything else is private.

**Login and access**

- Turn off self sign-up. Only demo users that I create can log in. Require MFA for the adjuster and admin roles.
- Every API route needs a valid token, except a minimal health check that reveals nothing.
- Check on the server that the user may see each customer, policy, claim, document and run. Test that one user cannot open another user's record by changing an ID.
- Use short-lived tokens and the authorization code flow with PKCE. Do not keep tokens in `localStorage`.

**API and front end**

- Throttle the API, and set limits per user for requests, tokens and uploads. This also protects my bill.
- Allow only the app's own address in CORS. Never use `*`.
- Validate every input with a strict schema and size limit. Return generic errors, with no stack traces or resource names.
- Set security headers on CloudFront: Content-Security-Policy, HSTS, `X-Content-Type-Options`, `Referrer-Policy` and frame protection.
- Treat model output as untrusted. Never render it as raw HTML, and never run it as code or a query.
- Put no secrets in the React build. Everything in it is public.

**File uploads**

- Use short-lived presigned uploads to a private bucket, limited by file type and size. Check the real file type on the server.
- Hold new files in a quarantine prefix until they are scanned. Recommend a malware scanning option and show me its cost.

**AWS**

- Block public access on every S3 bucket, and require TLS. CloudFront reads the front-end bucket through Origin Access Control.
- Give each service its own least-privilege IAM role. No `*` actions, and no `*` resources unless AWS requires it. Explain every exception in a comment.
- Limit the GitHub OIDC role to this repo and to named branches or environments. Pull requests get a read-only role.
- No public IP addresses, no SSH and no open security groups. Containers run as non-root with a read-only file system.
- Encrypt all data stores, logs and Terraform state. The state bucket is private and versioned.
- Turn on CloudTrail management events. Show me the cost of GuardDuty and Security Hub before enabling either.

**AI-specific**

- The model has no tools that change data. It only drafts.
- Never put secrets or internal details in a prompt, because users may be able to extract them.
- Logs and traces hold only masked text.

**Dependencies:** lock every version with hashes, scan code, containers and Terraform, and fail the build on critical findings.

**Security gate:** before each `APPLY APPROVED` request, run Checkov and Trivy and the security reviewer, then show me what is exposed to the internet, any new IAM permissions, and any open findings. Before Phase 6 ends, test the running app for broken access control, prompt injection, unsafe uploads and missing rate limits. Do not say the app is "secure". Say what was tested and what was not.

## 16. Phases

Each phase: branch, build, test, sync to GitHub, pull request, report, stop.

| Phase | Build | Done when |
|---|---|---|
| 0 Foundations | Repo, hooks, `CLAUDE.md`, settings, `.gitignore` and its test, threat model, ADRs, first diagrams, CI, bootstrap stack | CI is green, bootstrap plan shown to me and applied after approval |
| 1 Data | Generator, PDFs, golden and adversarial sets, data dictionary | Same seed gives same data, consistency tests pass, I have seen samples |
| 2 Local app in MOCK | Pipeline stages, API, React app, trace view, Test lab | I can run everything on my laptop with one command and no AWS cost |
| 3 Persistent AWS | Persistent stack, ingestion, knowledge base, front-end hosting, budget, auto-stop job | Applied after approval, documents searchable, stopped cost documented |
| 4 Runtime and scripts | Runtime stack, all scripts, DRY_RUN then LIVE | Start, stop, start proven, auto-stop proven, one full claim processed LIVE |
| 5 Cache, telemetry, evals | Semantic cache, dashboards, alarms, eval gates | No cross-tenant cache hits, and a deliberately bad prompt fails CI |
| 6 Hardening | Fault and load tests, security review, runbooks, prod plan, final diagrams | `docs/production-readiness.md` marks each item verified or not verified |

At the end of every phase that used AWS, run `status.sh`, tell me whether anything is still billing, and offer to run `stop.sh`.

Phase report format: what was built, commands run and results, what was **not** tested, current AWS cost state, risks, and what you need from me.

## 17. Claude Code setup (Phase 0)

- **`CLAUDE.md`**, under 150 lines: purpose, stage numbers, commands, hard rules, and where things live.
- **`.claude/settings.json`**:
  - Allow: tests, linters, `terraform fmt`, `validate` and `test`, git on feature branches.
  - Ask: `terraform plan` and `apply`, `aws`, `gh repo create`, `start.sh`, `stop.sh`.
  - Deny: reading `~/.aws/credentials`, `.env` and state files, plus force-push and `gh pr merge`.
- **`PreToolUse` hook**: simple permission patterns can miss commands such as `terraform -chdir=... destroy`. The hook must parse the command and block direct `terraform destroy`, `-auto-approve` outside the approved scripts, any apply without a saved plan, `teardown-all.sh`, pushes to `main`, and any `global.` model ID. Write tests for it.
- Use a separate reviewer subagent for Terraform and security before each pull request.

## 18. Definition of done

- A new clone can be deployed by following the README only.
- After `stop.sh`, no hourly resources remain, and this has been checked against AWS.
- All infrastructure is in Terraform, and `terraform plan` shows no drift after a deployment.
- Every Test lab scenario runs and shows its true result.
- The diagrams match what is deployed.
- All code is on GitHub, with a clean `gitleaks` scan of the full history.
- The security gate has passed, and `docs/threat-model.md` lists the remaining risks.
- Anything not finished or not tested is listed plainly.
