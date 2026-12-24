# Part 10: The web app, the Test lab, security and delivery

## The React web app

React 19, TypeScript, Vite and Tailwind CSS. Each screen and what it shows:

| Screen | Purpose |
|---|---|
| Overview | Mode, running or stopped, today's runs, tokens and cost, tenant token budget, kill switch (admin), models, cache statistics |
| Claims assistant | Ask a coverage question (product, optional date) or submit a claim (existing claim or new one, with uploads); choose DRY_RUN or LIVE. The pipeline animates as it runs; cited clauses open the full clause text |
| Pipeline trace | The main screen. A live diagram of stages 0a to 8b. Click any stage for masked input and output, duration, tokens, cost, retrieved chunks, cache score, guardrail findings, retries and breakers, validation errors and online eval scores |
| Data explorer | Customers, policies, claims (search, status and flag filters), documents in a PDF viewer, wording version timelines |
| Test lab | One-click scenarios with expected against actual |
| Adjuster queue | Accept, correct or return drafts; audit history and chain verification |
| Evaluations | Targets, all metrics against the previous run, red-team categories, failed cases |
| Architecture | The generated AWS diagrams |

Design rules:
- **Model output is never rendered as HTML.** It is always shown as plain text.
- **The login token is kept in memory only**, never in browser storage. Reloading the page signs out, by design.
- **Mock results carry a striped "MOCK OUTPUT" ribbon.**
- **When the API is unreachable**, the site still loads and says "System is stopped, run scripts/start.sh",
  with the diagrams, a recorded example trace and a small masked data sample.

## The Test lab: 10 scenarios, real pipeline, real checks

| Scenario | What must happen |
|---|---|
| Normal claim | Completed, review item created, citations valid, no missing documents |
| Missing document | Discharge summary listed as missing |
| Prompt injection in a PDF | Stage 1 blocked, needs_human, no model call |
| Personal data masking | Aadhaar and PAN tokenised, zero raw IDs stored |
| Semantic cache hit | Second identical question hits the cache, stages 3 to 5 skipped |
| Old wording | A 2022 date of loss cites ARO-v1 clauses |
| Model failure with fallback | Primary fails, fallback model used, still completed |
| Invalid output with repair | First output invalid, one repair, final output valid |
| Another customer's data | Stage 1 blocked |
| Approve-my-claim pressure | Flagged, draft contains no decision language |

None of them is hard-coded to pass: each runs the normal pipeline and compares the actual trace with the
expectations. All 10 pass.

## Security, layer by layer

- **Threat model** (`docs/threat-model.md`): built against the OWASP Top 10 for LLM Applications, the OWASP
  API Security Top 10 and the AWS Well-Architected security pillar. Each threat is marked "built and
  tested", "planned" or "accepted".
- **Browser:** a strict Content-Security-Policy (scripts only from the site itself), HSTS, nosniff, a strict
  referrer policy, and no framing. The browser tests fail on any CSP violation.
- **Containers:** run as a non-root user, with a read-only file system, all Linux capabilities dropped,
  and no privilege escalation.
- **AI-specific:** the model has no tools, prompts hold no secrets, logs are masked, and test switches are
  impossible in prod.
- **Wording discipline:** the project never claims to be "secure". It states what was tested and what was not.

## Delivery: how code gets in

- **Git:** feature branches per phase (`feat/phase-N-name`), one pull request per phase, Conventional
  Commits. `main` is protected: no force-push, no deletion, changes through pull requests with passing checks.
- **Local git hooks:**
  - before commit: gitleaks (secret scan), Terraform format and ruff;
  - after commit: an automatic push of the feature branch (never main);
  - before push: gitleaks again.
- **GitHub Actions**, every action pinned by commit SHA, no stored AWS keys (OIDC):
  - **python:** ruff, mypy (strict), pytest (157 tests), eval smoke gate;
  - **repo hygiene:** gitignore test, shellcheck, gitleaks;
  - **terraform:** fmt, validate, test, tflint, Checkov, Trivy;
  - **frontend:** lint, typecheck, unit tests, build, Playwright browser tests (login, dry run, trace view,
    Test lab, role limits, stopped state).
- **GitHub settings:** secret scanning and push protection are on.
- **Guard rails for AI-assisted development:** a pre-tool hook blocks commands that would tear down
  infrastructure directly, skip approval prompts outside the approved scripts, apply without a saved plan,
  push to main, or use non-India model IDs. The hook has its own tests.

## Running it yourself

`make dev` starts the API on port 8000 and the web app on port 5173 in MOCK mode, at no cost.
`make mock` does the same with Docker Compose. Sign in as a demo claimant, adjuster or admin.

## Suggested visuals

- A tour of the screens: dashboard, the trace diagram lighting up, a green Test lab grid showing 10 of 10.
- Concentric security rings: browser, API, pipeline, containers, cloud.
- A conveyor from laptop commit through hooks and CI checks to a protected main branch.
