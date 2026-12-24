# Part 4: Front door, identity and access (stages 0a and 0b) and the async API

## Stage 0a: who is calling?

Every API call except a bare health check (`GET /health`, which reveals nothing) must carry a signed
login token (a JWT) in the `Authorization: Bearer ...` header.

- **In AWS:** Amazon Cognito issues the token after a login that uses the authorization-code flow with
  PKCE. API Gateway's JWT authorizer rejects bad tokens at the edge. The app checks the signature again
  against Cognito's public keys (RS256), plus the issuer, audience, expiry, and that it is an ID token.
- **On the laptop (MOCK):** a dev login issues a local token signed with a random key created when the
  process starts (HS256). It is valid for 30 minutes, with issuer `urn:navya-health:mock-login` and
  audience `navya-health-api`. The dev login is refused outside MOCK and whenever `ENV=prod`.
- **MFA for staff:** adjuster and admin tokens must show that multi-factor authentication was used (`mfa`
  in the token's `amr` claim), or the call is rejected.

## Stage 0b: what may they see?

The server builds a "principal" from the token only: subject, role, tenant, customer ID, MFA flag.
**It never trusts a tenant, role or customer ID sent in the request body.** This stops a user from
claiming to be someone else by editing a request.

Access rules (`app/security/access.py`):

| Role | Can see |
|---|---|
| Claimant | Only their own customer record, policies, claims, documents and runs |
| Adjuster | Every record in their own tenant |
| Admin | Everything, across tenants |

Every single object read (customer, policy, claim, document, run, review item) goes through these checks.
If a claimant changes a claim ID in the URL to someone else's, the API answers **404 Not Found**, not 403,
so it does not even reveal that the record exists. Role-only routes (Test lab, adjuster queue, kill
switch, audit log) return 403 to the wrong role. Roles are enforced in the API, not just hidden in the UI.

Stage 0b also resolves the business context for the run: which policy, which product, the date of loss,
and therefore which wording version is in force. For example:
`FAM-v2, retrieval window 2024-10-01 <= 2025-05-13 < 9999-12-31`.

## Other front-door protections

- **Rate limits per user**, using a token bucket: runs per minute and uploads per hour.
- **Strict input schemas** with size limits: messages up to 4,000 characters; IDs must match exact
  patterns such as `CL\d{5}`.
- **Generic errors:** no stack traces or resource names in responses.
- **Security headers and a CORS allow-list:** never `*`.
- **Uploads:**
  - The server checks the real file type (magic bytes, not the file name) and scans for active content.
  - New files are held in a quarantine state until they are scanned.

## The asynchronous API

| Call | Purpose |
|---|---|
| `POST /api/runs` | Start a claim intake or a question; returns `run_id` with HTTP 202 |
| `GET /api/runs/{id}` | Events so far, result, totals (duration, tokens, cost), mode |
| `GET /api/runs` | Recent runs the caller may see |
| `POST /api/scenarios/{id}/run` | Run a Test lab scenario (staff only) |
| `GET /api/review/queue`, `POST /api/review/{id}/decision` | Adjuster queue |
| `GET /api/evals/latest` | Latest evaluation results compared with the previous run |
| Data routes | Customers, policies, claims, documents (PDF), products, clauses, wording versions |

The web app polls the run every 0.7 seconds until it reaches a final state: completed, blocked, failed, or
needs_human.

## How it is tested

Python tests cover:
- every route needing a token;
- forged and expired tokens being rejected;
- staff tokens without MFA being rejected;
- identity coming from the token and not the body;
- a claimant being unable to open another customer's records;
- adjusters being limited to their own tenant;
- masked identifiers in data views;
- the CORS allow-list, input size limits, rate limits, and upload type checks.

## Suggested visuals

- A security checkpoint: a token is scanned, and a badge shows role, tenant and customer.
- A claimant changing `CL00002` to `CL00999` in a URL and getting a blank "not found" page.
- A ticket counter giving out a `run_id`, with a progress board updating stage by stage.
