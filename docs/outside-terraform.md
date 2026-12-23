# Actions allowed outside Terraform

Every AWS resource is created by Terraform. These are the only actions done another way. Each one either
moves data into resources Terraform already created, or is a one-time account request that has no Terraform
resource.

| Action | How | Script | Why it is not Terraform |
|---|---|---|---|
| Push the API container image to ECR | `docker push` | `scripts/deploy-app.sh` | Image content, not infrastructure |
| Publish the React build to the front-end bucket, invalidate CloudFront | `aws s3 sync`, `aws cloudfront create-invalidation` | `scripts/deploy-app.sh` | Files, not infrastructure. An invalidation is a request, not a resource |
| Upload synthetic data and policy wordings | `aws s3 cp` | `scripts/seed-data.sh` | Data |
| Start a Knowledge Base ingestion job | `aws bedrock-agent start-ingestion-job` | `scripts/seed-data.sh`, Step Functions | A job run, not a resource |
| Create Cognito demo users | `aws cognito-idp admin-create-user` (passwords typed by the owner, never stored) | `scripts/create-demo-users.sh` | Keeps passwords out of Terraform state |
| Upload the runtime Terraform bundle and variables for the auto-stop job | `aws s3 cp` | `scripts/start.sh` | Data the job reads |
| Change the auto-stop time | `aws scheduler update-schedule` on a Terraform-managed schedule (`ignore_changes` on the time) | `scripts/extend.sh` | Moves a time, creates nothing |
| Anthropic first-time-use form for Bedrock | Bedrock console, done by the owner | none | One-time account request |
| Service Quotas increase requests | Service Quotas console or `aws service-quotas request-service-quota-increase`, done by the owner | none | One-time account request |
| Turn on GitHub secret scanning, push protection and branch protection | GitHub settings or `gh api` | none | GitHub, not AWS |

Anything not on this list must be in Terraform. If a new exception is needed, add it here in the same pull request.
