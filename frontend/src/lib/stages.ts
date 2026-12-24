// Stage metadata. Numbers match CLAUDE.md, the API events and the diagrams.
export interface StageMeta {
  id: string
  name: string
  short: string
  aws: string
  local: string
  what: string
  lane: 'edge' | 'safety' | 'context' | 'model' | 'quality' | 'human' | 'ops'
}

export const STAGES: StageMeta[] = [
  { id: '0a', name: 'Edge and login', short: 'Login', aws: 'API Gateway JWT authorizer + Cognito', local: 'Local signed JWT (dev login)', what: 'Verifies the token: signature, issuer, audience, expiry, MFA for staff.', lane: 'edge' },
  { id: '0b', name: 'Session and access', short: 'Access', aws: 'FastAPI on ECS Fargate', local: 'FastAPI', what: 'Tenant, role and customer come from the token only. Resolves the policy, product, date of loss and the wording in force.', lane: 'edge' },
  { id: '1', name: 'Input guardrails', short: 'Guardrails', aws: 'Bedrock ApplyGuardrail + DynamoDB token vault (KMS, TTL)', local: 'Rule-based guardrail + in-memory vault', what: 'Tokenises Aadhaar, PAN and policy numbers. Checks the message, every document and refuses other people\'s data.', lane: 'safety' },
  { id: '2', name: 'Semantic cache', short: 'Cache', aws: 'ElastiCache Serverless (Valkey) vector search', local: 'In-memory vectors', what: 'General questions only. Key: tenant|role|product|wording|prompt|model. Threshold 0.95.', lane: 'context' },
  { id: '3', name: 'Retrieval (RAG)', short: 'RAG', aws: 'Bedrock Knowledge Base on S3 Vectors, Titan embeddings v2', local: 'Local hybrid index', what: 'Finds clauses with effective_from ≤ date of loss < effective_to. Retrieved text is guarded too.', lane: 'context' },
  { id: '4', name: 'Model gateway', short: 'Gateway', aws: 'In-house Python module', local: 'Same module', what: 'Kill switch and token budget first. Timeouts, jittered retry, breaker per model, fallback chain.', lane: 'model' },
  { id: '5', name: 'LLM', short: 'LLM', aws: 'Bedrock Converse: in.anthropic.claude-sonnet-5 / -5-6 / haiku-5-5', local: 'Fake model ([MOCK] output)', what: 'Drafts a triage note or an answer as structured JSON. Never decides a claim.', lane: 'model' },
  { id: '8', name: 'Output validation', short: 'Validate', aws: 'Pydantic + output guardrail', local: 'Same', what: 'Schema, citations retrieved and in force, no decision language, no raw identifiers. One repair, then a human.', lane: 'quality' },
  { id: '7', name: 'Evaluation', short: 'Evaluate', aws: 'Online checks + promptfoo/Ragas offline', local: 'Online checks', what: 'Scores every answer: citation validity, groundedness, no decision, no identifiers.', lane: 'quality' },
  { id: '8b', name: 'Human review', short: 'Adjuster', aws: 'DynamoDB queue + append-only audit log', local: 'In-memory queue + hash-chained log', what: 'Claims go to an adjuster who accepts, corrects or returns the draft.', lane: 'human' },
  { id: '6', name: 'Observability', short: 'Trace', aws: 'OpenTelemetry → ADOT → X-Ray and CloudWatch', local: 'OpenTelemetry in memory', what: 'One span per stage with duration, tokens and cost. Masked text only.', lane: 'ops' },
]

export const STAGE_BY_ID: Record<string, StageMeta> = Object.fromEntries(STAGES.map((s) => [s.id, s]))
export const FLOW_ORDER = ['0a', '0b', '1', '2', '3', '4', '5', '8', '7', '8b']
