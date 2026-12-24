# Navya Health Insurance: Inside the Claims AI Pipeline (series overview)

This is the shared background for a 10-part explainer series about the Navya Health Insurance codebase.
Every video should use this file plus the one file for its own part.

## What the product does, in one paragraph

A customer of Navya Health Insurance submits a health insurance claim by chat and uploads documents such as
a hospital discharge summary and bills. The platform reads them, extracts the important facts, finds the
exact policy clauses that applied on the date the customer was admitted to hospital (the "date of loss"),
lists any missing documents, and drafts a triage note. The draft goes to a human claims adjuster.
**The system never approves, rejects or prices a claim. A human adjuster always decides.**
Customers can also ask general questions such as "What is the room rent limit?" and get an answer that
quotes and cites the policy clause.

## The pipeline: 11 numbered stages

Every request passes through numbered stages. The same numbers appear in the code, the traces, the
web app and the architecture diagrams.

| Stage | Name | One-line job |
|---|---|---|
| 0a | Edge and login | Check who is calling (a signed login token) |
| 0b | Session and access | Work out the tenant, role and customer from the token, never from the request body |
| 1 | Input guardrails | Hide personal ID numbers behind tokens and block attacks such as prompt injection |
| 2 | Semantic cache | Reuse an earlier answer to the same general question |
| 3 | Retrieval (RAG) | Find the policy clauses in force on the date of loss |
| 4 | Model gateway | Budget, kill switch, timeouts, retries, circuit breakers, fallback models |
| 5 | LLM | The language model drafts a structured answer or triage note |
| 8 | Output validation | Check the draft against a strict schema, its citations and safety rules; repair once |
| 7 | Evaluation | Score every answer (citations valid, grounded, no decision language, no raw IDs) |
| 8b | Human review | Put the draft in the adjuster queue; record every action in a tamper-evident log |
| 6 | Observability | Record one trace span per stage with time, tokens and cost |

Run order: 0a, 0b, 1, 2, 3, 4, 5, 8, 7, 8b, 6. Stage 8 (validation) runs before stage 7 (evaluation),
because only a valid draft is worth scoring.

## Three run modes

| Mode | What happens | Cost |
|---|---|---|
| MOCK | Everything runs on a laptop with a fake model. Every fake answer starts with "[MOCK]" | Zero |
| DRY_RUN | Runs guardrails, cache and retrieval, then stops before the model and shows the exact prompt, chosen model, token count and estimated cost | Very small |
| LIVE | The full pipeline with a real model on Amazon Bedrock | Tokens and guardrail calls |

Every screen and every response shows which mode produced it, so a test result can never be mistaken
for a real one.

## How a request flows (asynchronous runs)

Cloud API gateways stop waiting after about 30 seconds, and a full pipeline run can take longer.
So a request does not wait for the answer:

1. The app sends `POST /api/runs`. The server immediately returns a `run_id` (HTTP 202 Accepted).
2. The pipeline runs in the background. Each stage writes an event: stage, status, duration, tokens,
   cost, and the masked input and output.
3. The web app asks `GET /api/runs/{run_id}` about every 0.7 seconds and lights up each stage on a live
   diagram as its event arrives.

## How the code is organised

| Folder | What lives there |
|---|---|
| `app/` | The FastAPI web API and the pipeline stages |
| `app/pipeline/` | One module per concern: tokenizer, guardrails, cache, retriever, gateway, models, validation, evaluators, orchestrator |
| `app/security/` | Login tokens, access rules, rate limits |
| `app/review/` | Adjuster queue and audit log |
| `prompts/` | Versioned prompts, for example `prompts/triage_note/v1.yaml` |
| `evals/` | Offline evaluation harness, targets, promptfoo and Ragas |
| `data/generator/` | Seeded generator for customers, policies, claims, documents and policy wordings |
| `frontend/` | React web app |
| `infra/` | Terraform for AWS: bootstrap, persistent and runtime stacks |
| `docs/` | Threat model, architecture decisions (ADRs), diagrams, verification log |

**Ports and adapters.** Every external service sits behind a small interface (a "port") with two
implementations (adapters): a local one for MOCK and an AWS one for LIVE. For example the guardrail port
has `LocalGuardrail` (rules) and `BedrockGuardrail` (Amazon Bedrock ApplyGuardrail). The pipeline code
does not change between laptop and cloud; only the adapter does.

## Technology at a glance

Python 3.12, FastAPI, Pydantic, OpenTelemetry, boto3 · React 19, TypeScript, Vite, Tailwind CSS ·
Amazon Bedrock (Claude models through India inference profiles `in.anthropic.*`, Guardrails, Knowledge
Bases on S3 Vectors with Titan Text Embeddings v2), ElastiCache for Valkey, DynamoDB, ECS Fargate,
API Gateway, Cognito, CloudFront · Terraform · GitHub Actions · promptfoo and Ragas.

## Where the project is today

The whole pipeline, the API, the evaluations and the web app run on a laptop in MOCK mode, and are tested
(157 Python tests, browser tests, 10 one-click test scenarios that all pass). The AWS adapters are written
but not yet called, and the AWS infrastructure is designed and partly written in Terraform but not yet
deployed. MOCK results prove the plumbing (retrieval, citations, guardrails, validation, access control),
not the quality of a real model's answers.

## Key terms

- **Date of loss:** the day the medical event happened (here, the admission date). It decides which policy
  wording applies.
- **Policy wording:** the legal text of the insurance product, split into numbered clauses. Wordings change
  over time, so each has dated versions.
- **Tenant:** a business channel with its own customers and adjusters (here, retail and a partner bank).
- **Token (identity):** a signed login credential. **Token (privacy):** a placeholder such as
  `[PAN:tk_3f9a1c22b0]` that replaces a real ID number. **Token (model):** a unit of text the model reads or writes.
- **Hallucination:** a model stating something not supported by its sources. Citations and validation
  exist to catch it.
