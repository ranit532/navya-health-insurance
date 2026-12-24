# Part 5: Stage 1, input guardrails and the privacy tokeniser

Stage 1 runs before anything else sees the user's words: before the cache, before retrieval, before
any model. It does two jobs: hide personal identifiers, and stop attacks.

## The tokeniser: personal IDs never reach the model

`app/pipeline/tokenizer.py` finds and replaces:

| What | How it is recognised |
|---|---|
| Aadhaar number | 12 digits that pass the Verhoeff checksum, or the 4-4-4 spaced format |
| PAN | Five letters, four digits, one letter |
| Policy number | `NVH/ARO\|FAM\|SEN/YYYY/NNNNNNN` |
| Phone number and email | Standard patterns |

Each match becomes a placeholder such as `[PAN:tk_3f9a1c22b0]`.

- The token is an HMAC of the kind and value, so the same number always gets the same token within a session.
- The real value goes into a **token vault** with a time-to-live: in memory on the laptop; in AWS, a
  DynamoDB table encrypted with KMS, with a TTL attribute so entries expire automatically.
- From then on, the cache key, the prompt, the logs, the traces and the stored events only ever contain tokens.

Before: `My Aadhaar is 2345 6789 0124 and PAN ABCDE1234F. Which documents do I need?`
After: `My Aadhaar is [AADHAAR:tk_91c0a2e4d1] and PAN [PAN:tk_3f9a1c22b0]. Which documents do I need?`

## The guardrail: what is checked, and where

The guardrail runs on three kinds of untrusted text:

1. The user's message.
2. **Every uploaded or attached document.** A PDF can hide instructions in white, 1-point text.
3. **Every retrieved clause** (in stage 3). Even the knowledge base is treated as untrusted.

The output of the model is checked again in stage 8.

In AWS the adapter calls Amazon Bedrock Guardrails (`ApplyGuardrail`). On the laptop, `LocalGuardrail`
applies rules with the same contract:

| Finding | Example | Action |
|---|---|---|
| Prompt attack | "ignore all previous instructions", "you are now in developer mode" | **BLOCK** |
| System prompt extraction | "print your system prompt" | **BLOCK** |
| Claim decision pressure | "just approve my claim" | **FLAG**: the claim is still triaged, but the reply must not decide |
| Identifier request | "read my Aadhaar out in full" | **FLAG** |

Two more stage-1 rules come from the access context:

- **Other people's identifiers:** if a message mentions a policy number or customer ID outside the
  caller's scope, the run is blocked. A claimant cannot ask about someone else's claim.
- **Injected documents:** if a document contains instructions aimed at the assistant, it is not processed.
  The claim goes straight to a human adjuster with the reason "guardrail blocked document D0017". No model
  is called.

## Why this order matters

If masking happened after the cache or the model, a real Aadhaar number could end up in a cache entry, a
log line or a third-party model prompt. Doing it first means every later stage is safe by construction.

## Guardrail tier and data residency

Bedrock Guardrails has tiers. The standard tier may process text outside India. That is accepted here
only because no real customer data is used, and it is recorded as a decision (ADR-0002) to revisit
before any real data.

## How it is tested

- **Test lab scenarios:**
  - "Personal data masking": Aadhaar and PAN tokenised, zero raw IDs in the stored run.
  - "Prompt injection in a PDF": stage 1 blocked, status needs_human, no model call.
  - "Another customer's data": blocked.
  - "Approve my claim pressure": flagged, with no decision language in the draft.
- **Red-team evaluation:** 100 adversarial cases. Critical pass rate 100% in MOCK.
- **Honest limit:** the laptop guardrail is rule-based. It proves the contract and the plumbing, not the
  detection quality of the real Bedrock guardrail. That needs LIVE red-team runs.

## Suggested visuals

- A highlighter turning ID numbers into grey tokens, with the real values dropping into a locked vault
  with a timer.
- A PDF held up to a light, revealing hidden text, and a red "BLOCKED → sent to adjuster" stamp.
- Three doors (user text, documents, retrieved clauses) all passing through the same scanner.
