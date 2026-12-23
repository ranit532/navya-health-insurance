# Health Claim Intake & Coverage Copilot

A GenAI pipeline on AWS for a **fictional** Indian health insurer, built with synthetic data only.

> SYNTHETIC - NOT A REAL POLICY OR PERSON. Nothing in this repo is real customer data.

The copilot takes a claim by chat, with documents. It extracts structured data, cites the policy clauses
in force on the date of loss, flags missing documents and drafts a triage note for a human adjuster.
**It never approves, denies or prices a claim. A human adjuster decides.**

Status: Phase 0 (foundations) in progress. More setup and run instructions will follow as each phase lands.

## Docs

- [Specification](docs/PROMPT.md)
- [Threat model](docs/threat-model.md)
- [Architecture decisions](docs/adr/README.md)
- [Verification log](docs/verification.md) (resource types, model IDs, account blockers)
- [Actions outside Terraform](docs/outside-terraform.md)
- [Data dictionary](docs/data-dictionary.md) (synthetic dataset, ingestion ideas in plain language)
