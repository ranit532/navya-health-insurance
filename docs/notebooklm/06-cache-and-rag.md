# Part 6: Stages 2 and 3, the semantic cache and date-aware retrieval (RAG)

## Stage 2: semantic cache

**The idea:** many customers ask the same general question in different words: "What's the room rent
cap?" and "What is the room rent limit?". If an identical-meaning question was answered recently for the
same context, return that answer instantly, with no model call and no cost.

**How it works:**
1. The question (already tokenised by stage 1) is turned into a vector (an embedding).
2. The cache looks only inside one partition, whose key is
   `tenant | role | product | wording_version | prompt_version | model_id`.
   For example: `t-retail|claimant|ARO|ARO-v3|coverage_qa/v1|in.anthropic.claude-sonnet-5`.
3. If the closest stored question has cosine similarity of at least **0.95**, it is a hit. Stages 3 to 5
   are skipped and the stored answer is returned, marked "served from the semantic cache".
4. On a miss, the pipeline continues, and a valid answer is stored afterwards (entries expire after 24 hours).

**Why such a detailed key?** Each part prevents a wrong reuse:
- tenant: no cross-tenant leaks;
- role: a staff answer never reaches a customer;
- product and wording version: an answer about v2 wording is never served for a v3 date;
- prompt version and model: a prompt change or model swap starts fresh.

**What is never cached:** anything about a specific claim, anything containing an identifier, any request
with a guardrail flag, and any run with test switches. Only general policy questions qualify. When the
cache is skipped, the trace says why.

- **Laptop:** in-memory vectors.
- **AWS:** ElastiCache Serverless for Valkey with vector search. It lives in the runtime stack, so the
  ingestion pipeline clears affected entries only when the cache exists.

## Stage 3: retrieval-augmented generation (RAG)

**The idea:** a language model should not answer insurance questions from memory. It should answer only
from the actual policy clauses, and cite them. RAG means "retrieve the relevant text first, then let the
model write using only that text".

**The date problem:** policy wordings change. A claim from 2022 must be judged by the wording in force in
2022, not today's. So every search is filtered by product and date:

`product_code == ARO  AND  effective_from <= date_of_loss  AND  effective_to > date_of_loss`

In the Bedrock Knowledge Base the filter is written like this, with dates stored as yyyymmdd integers:

```json
{"andAll": [
  {"equals": {"key": "product_code", "value": "ARO"}},
  {"lessThanOrEquals": {"key": "effective_from", "value": 20250513}},
  {"greaterThan": {"key": "effective_to", "value": 20250513}}
]}
```

The window is half-open: `from <= date < to`. So on the exact day a wording changes, the new wording
applies, and there is never a day with two wordings or none. 56 of the golden questions sit exactly on
those boundary days to prove it.

**Two retriever adapters:**
- **Laptop:** `LocalRetriever`, a hybrid search. The score is 0.45 × vector cosine similarity plus
  0.55 × keyword match weighted by rarity (IDF). It returns the top 5 clauses.
- **AWS:** `BedrockKbRetriever` calls the Knowledge Base `Retrieve` API. The knowledge base runs on
  Amazon S3 Vectors with `amazon.titan-embed-text-v2:0` embeddings and the same metadata filter.

**Retrieved text is untrusted too:** each retrieved chunk passes through the guardrail before it goes into
a prompt.

**What the trace shows:** the exact filter, each chunk's clause ID, title, text and score.

**Measured (laptop):**
- the right clause is in the top 5 for 100% of the 300 golden questions (recall@5 = 1.0);
- it is the top 1 for 86%;
- the right wording version was chosen 100% of the time.

## Worked example

Question: "What is the room rent limit?" for Arogya Shield with no date, so today applies and v3 is in force.
1. Cache partition `...|ARO|ARO-v3|coverage_qa/v1|...` has no entry, so it misses (score 0.0).
2. The retriever returns `ARO-v3-4.1 Room rent and ICU limit` (score 0.90) and four lower-scoring clauses.
3. The model answers: "up to 2% of the Sum Insured per day, ICU up to 4%", citing `ARO-v3-4.1`.
4. The answer is stored. Asking the same question again gives a hit with score 1.0, and the trace shows
   stages 3 to 5 skipped.

## Suggested visuals

- A library with shelves labelled by year, and a librarian pulling books only from the shelf for the
  date of loss.
- A similarity dial pointing at 0.95, with "hit" in green above the line.
- The cache key drawn as six stacked labels on a drawer.
