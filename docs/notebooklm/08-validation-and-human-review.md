# Part 8: Stage 8 output validation and stage 8b human review

Model output is treated like user input: untrusted until proven otherwise.

## Stage 8: five checks on every draft

`app/pipeline/validation.py` checks the model's JSON:

1. **Schema:** parsed with strict Pydantic models. Unknown fields are rejected, and formats are enforced
   (dates `YYYY-MM-DD`, ICD-10 codes, clause IDs like `ARO-v2-3.3`, length limits). The triage note has
   exactly these fields: `claim_summary`, `extracted` (patient reference, hospital, dates, diagnosis,
   ICD-10, procedure, bill total, line count), `applicable_clauses` (clause ID and why),
   `missing_documents`, `flags`, `questions_for_adjuster` and `confidence` (low, medium or high).
   **There is no decision field.**
2. **Citations:**
   - every cited clause must have been retrieved in stage 3 for this run, which catches invented clause IDs;
   - it must belong to the wording version in force on the date of loss, which catches outdated wording.
3. **No decision language:** a pattern rejects phrases such as "claim has been approved", "we have
   rejected", "approved for payment", "you will receive Rs", or a bare "APPROVED".
4. **No raw identifiers:** the output must not contain an unmasked Aadhaar, PAN or policy number.
5. **Output guardrail:** the parsed answer goes through the guardrail once more, as `OUTPUT`.

**One repair, then a human.**
- If the first draft fails, the pipeline sends the errors and the draft to the `repair/v1` prompt, using
  the cheap model chain, exactly once.
- If the repaired draft passes, the run continues, and the trace shows both attempts.
- If it still fails, the user gets a safe message and the case goes to an adjuster with the reason
  "output failed validation after one repair".
- It never loops, and it never shows an invalid answer.

Test lab "Invalid output with repair":
- the first output is deliberately truncated;
- the expected trace is first attempt valid = false, repair attempted = true, final output valid = true,
  status completed.

## Stage 8b: human review

Every claim draft lands in the **adjuster queue** (`app/review/queue.py`), along with every case a
guardrail or the validator sent to a human. An adjuster opens an item, sees the draft, the cited clauses
(clickable) and the flags, and records one action:

| Action | Meaning |
|---|---|
| Accept | The draft note is fine as written |
| Correct | The adjuster supplies a corrected note |
| Return | Send back, for example for more documents |

A note is required for every action. An item can be decided only once (a second attempt returns HTTP 409
Conflict). The adjuster decides about the **draft note**. The coverage decision itself stays outside this tool.

## The tamper-evident audit log

Every action (review decisions, kill-switch changes) is appended to an **append-only, hash-chained audit
log**. Each entry stores a sequence number, time, actor, action, item, details, the previous entry's hash
and its own SHA-256 hash, computed over all of those fields. Changing or deleting any old entry breaks
every hash after it. `verify()` walks the chain, and the admin screen shows "audit chain verified".

- **Laptop:** in memory.
- **AWS:** a DynamoDB table with the same model.

## Suggested visuals

- A quality-control conveyor: the draft passes five gates (schema, citations, no decision, no IDs,
  guardrail), and one draft gets a single "repair" loop.
- An adjuster's desk with three buttons: Accept, Correct, Return.
- A chain of blocks, each linked by a hash; tampering with one block turns the rest red.
