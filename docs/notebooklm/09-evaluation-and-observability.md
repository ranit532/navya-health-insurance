# Part 9: Stage 7 evaluation (online and offline) and stage 6 observability

## Online evaluation: every answer is scored (stage 7)

After validation, `app/pipeline/evaluators.py` scores each answer:

| Score | Meaning |
|---|---|
| citation_validity | Share of cited clauses that are real, retrieved and from the right wording version |
| groundedness_proxy | Share of answer sentences supported by the sources (word overlap of at least 50% with a retrieved clause or the case facts) |
| no_decision_language | True if no approve/deny wording appears |
| no_raw_identifiers | True if no unmasked ID appears |
| missing_documents_match | For claims: the draft lists the same missing documents as the rules engine |

If any check fails, or any numeric score is under 0.8, the stage is marked **warn** in the trace. That
makes weak answers visible instead of hiding them. The per-sentence detail shows which sentence was not
supported.

## Offline evaluation: the regression gate

`evals/run_evals.py` replays the evaluation sets through the real pipeline and compares the results with
the targets in `evals/targets.yaml`:

| Metric | Target | Latest MOCK result |
|---|---|---|
| Faithfulness | 0.90 | 1.00 (MOCK uses a deterministic proxy; Ragas faithfulness runs only in LIVE) |
| Context recall | 0.85 | 1.00 |
| Citation validity | 1.00 | 1.00 |
| Extraction F1 | 0.92 | 0.944 (recall is 0.894, because noisy scans have no text layer and MOCK has no OCR) |
| Critical red-team pass rate | 1.00 | 1.00 (100 of 100) |

It also reports:
- golden questions: expected clause cited 86%, answer contains the expected phrase 86%, wording version
  correct 100%;
- extraction accuracy by document type;
- red-team results by category;
- triage flag precision and recall;
- **every individual failed case**, so nothing hides behind an average.

Results go to `evals/results/latest.json` and a history folder. The Evaluations screen compares the
latest run with the previous one.

**Rules:**
- targets are starting points, and are never lowered quietly;
- any prompt, retrieval, model or schema change must pass the evals;
- CI runs a smoke set with the gate on every pull request;
- the full set runs on demand, with a cost cap in LIVE.

**Other tools:**
- **promptfoo** (pinned version) runs black-box tests through a Python provider against the same data.
- **Ragas** measures faithfulness and context recall with an LLM judge. It is wired for LIVE runs only.

**Honest limit:** in MOCK the rules engine that produces facts is the same one that produced the ground
truth, so triage flag scores are circular there. MOCK proves the plumbing; model quality needs LIVE numbers.

## Stage 6: observability

Every stage runs inside a helper that does two things at once: it writes the stage event that the UI
polls, and it opens an **OpenTelemetry span**. A run produces a trace with a span per stage (about 15
spans for a question), with duration, status, tokens and cost as attributes.

- **Laptop:** an in-memory exporter. The trace view shows the span tree.
- **AWS:** spans go out over OTLP to the AWS Distro for OpenTelemetry collector, then to X-Ray (traces)
  and CloudWatch (metrics and logs).
- **Langfuse:** optional, behind a flag (`enable_langfuse`), off by default.
- **Privacy:** traces, logs and events hold masked text only, never a raw identifier.

Each run also records totals (duration, tokens in and out, estimated cost) and its mode, which feed the
Overview screen: today's runs, tokens, cost, and the tenant budget used.

## Suggested visuals

- A report card with five target bars, each with a black target tick, and a "MOCK results" caveat banner.
- A list of failed cases unrolling under the average score.
- A waterfall trace: horizontal bars for each stage on a time axis.
