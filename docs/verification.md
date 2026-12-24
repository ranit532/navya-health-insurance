# Verification log

Every Terraform resource type, model ID and inference profile ID used in this repo is checked here before use.
"Method" says how it was checked. A provider-schema check means the type exists in the exact pinned
provider binary (`hashicorp/aws` 6.75.0, lock file in `infra/bootstrap/.terraform.lock.hcl`), via
`terraform providers schema -json`. An AWS API check means a read-only call against the chosen account.

## Tooling versions

| Item | Value | Method | Date |
|---|---|---|---|
| Terraform | 1.17.3 | `terraform version` (tfenv binary `/opt/homebrew/bin/terraform`) | 2026-12-23 |
| `hashicorp/aws` provider | 6.75.0 | lock file + `terraform init` | 2026-12-23 |
| Provider docs | https://registry.terraform.io/providers/hashicorp/aws/6.75.0/docs | registry | 2026-12-23 |

## Bedrock model and inference profile IDs (region ap-south-1)

Checked with `aws bedrock list-inference-profiles --type-equals SYSTEM_DEFINED --region ap-south-1`
and `aws bedrock get-foundation-model`. Docs: https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-support.html

| ID | Role in this project | Status | Date |
|---|---|---|---|
| `in.anthropic.claude-sonnet-5` | Stage 5 primary | ACTIVE | 2026-12-23 |
| `in.anthropic.claude-sonnet-5-6` | Stage 5 challenger, Stage 7 judge | ACTIVE | 2026-12-23 |
| `in.anthropic.claude-haiku-5-5` | Stage 5 cheap tasks (classification, repair) | ACTIVE | 2026-12-23 |
| `amazon.titan-embed-text-v2:0` | Stage 3 embeddings | ACTIVE | 2026-12-23 |

**Not verified yet (blocked):** the Anthropic first-time-use form (`GetUseCaseForModelAccess`), the Service Quotas
for these models, and an actual test call. The first two calls returned `AccessDenied` from an AWS Organizations
service control policy; no test call was made (needs approval). See "Account blockers" below.

## Terraform resource types

Bootstrap stack (in use), all present in the 6.75.0 provider schema on 2026-12-23:
`aws_iam_openid_connect_provider`, `aws_iam_role`, `aws_iam_role_policy`, `aws_iam_role_policy_attachment`,
`aws_kms_key`, `aws_kms_alias`, `aws_s3_bucket`, `aws_s3_bucket_lifecycle_configuration`, `aws_s3_bucket_logging`,
`aws_s3_bucket_ownership_controls`, `aws_s3_bucket_policy`, `aws_s3_bucket_public_access_block`,
`aws_s3_bucket_server_side_encryption_configuration`, `aws_s3_bucket_versioning`;
data sources `aws_caller_identity`, `aws_iam_policy_document`, `aws_partition`.

Planned for later phases, also present in the 6.75.0 schema on 2026-12-23 (re-check when first used):

| Type | Stage / use |
|---|---|
| `aws_bedrock_guardrail`, `aws_bedrock_guardrail_version` | Stage 1 and 8. Has `content_policy_config.tier_config`, `topic_policy_config.tier_config` and a `cross_region_config` block (guardrail tier variable, ADR-0002) |
| `aws_bedrockagent_knowledge_base`, `aws_bedrockagent_data_source` | Stage 3 |
| `aws_s3vectors_vector_bucket`, `aws_s3vectors_index` | Stage 3 vector store |
| `aws_bedrockdataautomation_project` | Document parsing (so Textract fallback is not needed) |
| `aws_elasticache_serverless_cache` | Stage 2 |
| `aws_cognito_user_pool`, `aws_apigatewayv2_api`, `aws_apigatewayv2_authorizer` | Stage 0a |
| `aws_ecs_service`, `aws_vpc_endpoint` | Runtime stack |
| `aws_dynamodb_table`, `aws_ssm_parameter` | Runs, events, tokens, audit, settings |
| `aws_sfn_state_machine` | Ingestion |
| `aws_codebuild_project`, `aws_scheduler_schedule` | Auto-stop job |
| `aws_budgets_budget` | Budget alerts |
| `aws_cloudfront_origin_access_control`, `aws_cloudfront_response_headers_policy`, `aws_wafv2_web_acl` | Front end, prod WAF |

## Account blockers found on 2026-12-23 (read-only probes)

The chosen local profile (an IAM user, not root). The account belongs to an AWS Organization whose service
control policy denies most regional services outside **ap-southeast-2**:

| Service | ap-south-1 | us-east-1 | ap-southeast-2 |
|---|---|---|---|
| ECS, Cognito, API Gateway v2, DynamoDB, Lambda, CodeBuild, EventBridge Scheduler | denied | denied | allowed |
| Bedrock Knowledge Bases, Guardrails, Data Automation, S3 Vectors, ElastiCache | denied | denied | allowed |
| Bedrock `ListInferenceProfiles` | allowed | allowed | allowed |
| CloudFront, Budgets, IAM (global) | allowed | allowed | allowed |

Also: `iam get-account-summary` reported `AccountMFAEnabled = 0` (root MFA off) and `AccountAccessKeysPresent = 0`.

**Consequence:** nothing in the persistent or runtime stacks can be applied in ap-south-1 from this account.
This needs a decision from the owner before Phase 3 (see the Phase 2 report).
