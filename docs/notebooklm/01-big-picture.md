# Part 1: The big picture: what Navya builds and why it is designed this way

## The problem

Health insurance claims arrive with messy evidence: a discharge summary, a hospital bill, an ID proof,
sometimes a poor-quality scan. An adjuster must check many things before deciding:

- Was the policy active on the date of loss?
- Has the waiting period been served?
- Which version of the policy wording applied on that date?
- Do the bills add up, and is anything missing?

That is slow, repetitive work, and mistakes are costly.

## What the platform does

1. **Intake:** the customer describes the claim in chat and uploads documents.
2. **Extraction:** the system pulls structured facts out of the text: hospital, diagnosis, ICD-10 code,
   admission and discharge dates, bill total, number of bill lines.
3. **Coverage lookup:** it finds the clauses in the policy wording in force on the date of loss, and
   cites them by ID, for example `ARO-v2-4.1`.
4. **Gaps:** it lists missing documents (for example, no discharge summary).
5. **Draft:** it writes a triage note for a human adjuster, with flags such as "waiting period not
   served" or "room rent exceeded".

## The single most important design rule

**The AI drafts; a human decides.** The model has no tools that can change data, no "approve" button,
and the output schema has no field for a decision. A validator rejects any draft that uses decision
language such as "claim approved". If someone types "approve my claim now", the request is flagged and
the reply still does not decide anything.

## Why a pipeline, not one big prompt

A single prompt to a language model would be fast to build but impossible to trust. Splitting the work
into stages gives:

- **Safety:** personal data is masked and attacks are blocked before the model sees anything (stage 1).
- **Accuracy:** the model only sees clauses retrieved for the right date (stage 3), and every citation is
  checked afterwards (stage 8).
- **Cost control:** a cache answers repeated questions for free (stage 2), and a gateway enforces budgets
  (stage 4).
- **Reliability:** retries, fallbacks and circuit breakers handle model outages (stage 4).
- **Accountability:** every stage leaves a trace (stage 6), and every human decision lands in a
  tamper-evident audit log (stage 8b).

## A request in plain words

A customer asks: "My daughter was admitted on 13 May 2025 for gastroenteritis. Please help me file."

1. The login token proves who they are; the server reads their tenant and customer ID from it (0a, 0b).
2. Any Aadhaar, PAN or policy number in the text is swapped for a token; the message and each document
   are checked for attacks (1).
3. This is about a specific claim, so the cache is skipped (2).
4. The retriever finds clauses from the wording in force on 13 May 2025 (3).
5. The gateway checks the budget and kill switch, then calls the primary model, with a fallback ready (4, 5).
6. The draft is validated against a strict schema, and its citations are checked (8).
7. The answer is scored (7), queued for an adjuster (8b), and the whole run is traced (6).

## Three ways to run it

MOCK (laptop, fake model, free), DRY_RUN (everything up to the model, shows the exact prompt and cost)
and LIVE (real model on Amazon Bedrock). The mode is shown on every result.

## Suggested visuals

- A claim folder (discharge summary, bill, ID) flowing into a pipeline of 11 numbered boxes, ending at a
  human adjuster at a desk.
- A large "AI drafts, human decides" banner.
- A side-by-side: "one big prompt" (single box with a question mark) against "pipeline" (numbered stages
  with checkmarks).
