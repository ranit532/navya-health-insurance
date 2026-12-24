# How to build the NotebookLM series, and the ten video prompts

## 1. Create the notebook

Name ideas (pick one):
- **Navya Health Insurance: Inside the Claims AI Pipeline** (recommended)
- Navya Claims AI: From Chat to Adjuster in 11 Stages
- Navya Health Insurance Engineering Explained

## 2. Add the sources

Upload all 11 Markdown files from `docs/notebooklm/`:

| File | Used by |
|---|---|
| `00-series-overview.md` | Every video (shared background, stage table, glossary) |
| `01-big-picture.md` to `10-frontend-testlab-security-delivery.md` | One video each |

Optional extras that help: `README.md`, `docs/threat-model.md` and `docs/data-dictionary.md`. The
architecture diagram PNGs in `docs/diagrams/` are also useful if your NotebookLM version accepts image
sources. Do not upload this prompts file; it only gives instructions to you. If you already uploaded it,
remove it from the notebook (or keep it unticked) so the hosts never read these instructions as content.

NotebookLM does not "train" on these files. It reads the sources you select each time it generates
something. That is why selecting the right sources per video matters.

## 3. Generate each video

For each part:

1. In the **Sources** panel, tick only `00-series-overview.md` and that part's file. Untick everything else.
2. In the **Studio** panel, choose **Video Overview** and open its customise option.
3. Pick the **Explainer** format, and a visual style you like. Keep the same style for all ten so the
   series looks consistent.
4. Paste the part's prompt from section 4 below into the focus box, and generate.
5. Watch it once against the source file. If a fact is wrong or missing, regenerate with one extra
   sentence, for example: "Make sure to explain the half-open window `from <= date < to`."

Tip: generate an **Audio Overview** with the same prompt as well. It is a handy podcast version for
listening on the move.

## 4. The ten prompts

Each prompt uses the same frame, so the series feels like one course.

---

### Part 1: The big picture

**Tick these 2 sources, and nothing else:** `00-series-overview.md` + `01-big-picture.md`

**Paste this prompt:**

```
This is Part 1 of 10 in the series "Navya Health Insurance: Inside the Claims AI Pipeline". Audience:
engineers and technical product people who have never seen this codebase. Explain what the platform
does for a health insurance customer and adjuster, and why it is built as an 11-stage pipeline instead
of one big prompt. Make "the AI drafts, a human adjuster decides" the central message. Walk through the
example claim (admitted 13 May 2025) stage by stage at a high level. Introduce the three run modes:
MOCK, DRY_RUN and LIVE. End with a preview of the next nine parts. Use only the selected sources, use
the stage numbers exactly as written (0a, 0b, 1, 2, 3, 4, 5, 8, 7, 8b, 6), and do not invent features.
```

### Part 2: Cloud architecture and cost control

**Tick these 2 sources, and nothing else:** `00-series-overview.md` + `02-cloud-architecture.md`

**Paste this prompt:**

```
This is Part 2 of 10 in the series "Navya Health Insurance: Inside the Claims AI Pipeline". Explain the
target AWS architecture: which services handle the website, login, API, application, guardrails,
knowledge base, models, cache, data and observability, and why only three things face the internet.
Then explain the three Terraform stacks (bootstrap, persistent, runtime) and why splitting them makes
start and stop safe for the data. Explain start.sh, stop.sh, the auto-stop job and the budget alerts,
and why scaling to zero is not enough. Say clearly that this design is not deployed yet. Show the
blue (persistent) and orange (runtime) idea visually. Use only the selected sources.
```

### Part 3: The data

**Tick these 2 sources, and nothing else:** `00-series-overview.md` + `03-data.md`

**Paste this prompt:**

```
This is Part 3 of 10 in the series "Navya Health Insurance: Inside the Claims AI Pipeline". Explain the
seeded data generator: why the same seed must always give the same data, and what it produces
(customers, policies, claims, PDFs, golden questions, extraction cases, adversarial cases). Spend
time on the three products and their dated wording versions, using a timeline, and on the clause ID
format. Explain the claim flags as realistic edge cases. Explain the plain-language data ideas:
ingestion, chunking, embeddings, idempotency, versioning and reconciliation. Use only the selected sources.
```

### Part 4: Identity, access and the async API

**Tick these 2 sources, and nothing else:** `00-series-overview.md` + `04-identity-access-api.md`

**Paste this prompt:**

```
This is Part 4 of 10 in the series "Navya Health Insurance: Inside the Claims AI Pipeline". Explain
stage 0a (verifying the login token, Cognito in AWS, the dev login on a laptop, MFA for staff) and stage
0b (tenant, role and customer come from the token only, never the request body). Show the access rules
for claimant, adjuster and admin, and act out a claimant changing a claim ID in the URL and getting 404.
Explain the asynchronous run pattern: POST returns a run_id, stages write events, the UI polls. Mention
rate limits, input limits and upload checks briefly. Use only the selected sources.
```

### Part 5: Input guardrails and the privacy tokeniser

**Tick these 2 sources, and nothing else:** `00-series-overview.md` + `05-guardrails-tokeniser.md`

**Paste this prompt:**

```
This is Part 5 of 10 in the series "Navya Health Insurance: Inside the Claims AI Pipeline". Explain
stage 1. First the tokeniser: how Aadhaar, PAN and policy numbers are recognised and replaced with
tokens, where the real values go (a vault with expiry), and why this must happen before the cache,
retrieval, model and logs. Use the before-and-after example. Then the guardrail: the three kinds of
untrusted text (user message, documents, retrieved clauses), the BLOCK and FLAG findings, other
people's identifiers, and the PDF with hidden instructions that goes straight to a human. Finish with
how it is tested, and the honest limit of the rule-based laptop guardrail. Use only the selected sources.
```

### Part 6: Semantic cache and date-aware RAG

**Tick these 2 sources, and nothing else:** `00-series-overview.md` + `06-cache-and-rag.md`

**Paste this prompt:**

```
This is Part 6 of 10 in the series "Navya Health Insurance: Inside the Claims AI Pipeline". Explain
stage 2, the semantic cache: embeddings, the 0.95 similarity threshold, why the cache key has six parts
(tenant, role, product, wording version, prompt version, model), and what is never cached. Then explain
stage 3, retrieval-augmented generation: why the model must answer only from retrieved clauses, and the
date filter effective_from <= date_of_loss < effective_to, including what happens on the exact day a
wording changes. Explain the two retriever adapters (local hybrid search and the Bedrock Knowledge Base
on S3 Vectors). Walk through the room-rent worked example, including the second, cached request. Use
only the selected sources.
```

### Part 7: Model gateway, LLM and versioned prompts

**Tick these 2 sources, and nothing else:** `00-series-overview.md` + `07-gateway-llm-prompts.md`

**Paste this prompt:**

```
This is Part 7 of 10 in the series "Navya Health Insurance: Inside the Claims AI Pipeline". Explain the
in-house model gateway step by step: kill switch, tenant token budget, fallback chains per task,
circuit breaker per model (3 failures, 30-second cooldown, half-open), 25-second timeout, retry with
full jitter, fallback, and what happens when all models fail. Show the model-failure scenario as an
animation. Explain how Bedrock Converse is forced to return structured JSON, what the MOCK model does,
and what DRY_RUN shows. Finish with versioned prompts: the four prompt files, why changes need a new
version and must pass the evals, and how the tags separate untrusted text from instructions. Use only
the selected sources.
```

### Part 8: Output validation and human review

**Tick these 2 sources, and nothing else:** `00-series-overview.md` + `08-validation-and-human-review.md`

**Paste this prompt:**

```
This is Part 8 of 10 in the series "Navya Health Insurance: Inside the Claims AI Pipeline". Explain
stage 8: the five checks on every draft (strict schema with no decision field, citations retrieved and
from the right wording version, no decision language, no raw identifiers, output guardrail), and the
"one repair, then a human" rule. Use the invalid-output scenario as the example. Then explain stage 8b:
the adjuster queue, the accept, correct and return actions with a required note, and the hash-chained
audit log, showing how tampering with one entry breaks the chain. Stress that the adjuster, not the
AI, decides. Use only the selected sources.
```

### Part 9: Evaluation and observability

**Tick these 2 sources, and nothing else:** `00-series-overview.md` + `09-evaluation-and-observability.md`

**Paste this prompt:**

```
This is Part 9 of 10 in the series "Navya Health Insurance: Inside the Claims AI Pipeline". Explain the
difference between online evaluation (every answer scored at stage 7, with a warn status) and offline
evaluation (the eval harness replaying golden, extraction, red-team and triage sets against targets).
Present the five targets and the latest MOCK results, and be explicit that MOCK proves plumbing, not
model quality. Explain why every failed case is listed, why targets are never lowered quietly, and how
CI uses the eval gate. Mention promptfoo and Ragas. Then explain stage 6: one OpenTelemetry span per
stage, where traces go in AWS, and that traces hold only masked text. Use only the selected sources.
```

### Part 10: The web app, Test lab, security and delivery

**Tick these 2 sources, and nothing else:** `00-series-overview.md` + `10-frontend-testlab-security-delivery.md`

**Paste this prompt:**

```
This is Part 10 of 10 in the series "Navya Health Insurance: Inside the Claims AI Pipeline". Give a
guided tour of the web app screens, with the Pipeline trace as the highlight. Explain the ten Test lab
scenarios as proof that the pipeline behaves as designed, and that none is hard-coded to pass. Then
cover security in layers (browser headers and CSP, API, AI-specific rules, containers, threat model)
and the delivery path (git hooks, GitHub Actions jobs, protected main, secret scanning, the safety hook
for AI-assisted development). Close the series with a one-minute recap of all 11 stages and how to run
it yourself with make dev. Use only the selected sources.
```

---

## 5. Optional extras from the same notebook

- **Mind map:** generate one from all sources for a clickable map of stages and modules.
- **Study guide or FAQ:** ask "Create an FAQ a new engineer would ask in their first week on this codebase."
- **Quiz per part:** ask "Write 8 multiple-choice questions on Part 6 with answers and one-line explanations."
- **Briefing doc:** ask "Write a one-page briefing for a non-technical stakeholder on how Navya keeps a
  human in control of every claim."
