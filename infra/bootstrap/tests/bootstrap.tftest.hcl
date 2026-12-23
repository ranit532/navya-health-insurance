# Plan-only tests with a mocked AWS provider: no credentials, no AWS calls.
mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
  mock_data "aws_partition" {
    defaults = { partition = "aws" }
  }
  mock_data "aws_iam_policy_document" {
    defaults = { json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}" }
  }
  mock_resource "aws_kms_key" {
    defaults = { arn = "arn:aws:kms:ap-south-1:123456789012:key/00000000-0000-0000-0000-000000000000" }
  }
  mock_resource "aws_iam_openid_connect_provider" {
    defaults = { arn = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com" }
  }
}

variables {
  aws_account_id = "123456789012"
  github_owner   = "example-owner"
}

run "state_bucket_is_hardened" {
  command = plan

  assert {
    condition     = aws_s3_bucket.state.bucket == "insurance-genai-tfstate-123456789012-ap-south-1"
    error_message = "state bucket name is wrong"
  }
  assert {
    condition     = aws_s3_bucket_versioning.state.versioning_configuration[0].status == "Enabled"
    error_message = "state bucket must be versioned"
  }
  assert {
    condition = alltrue([
      aws_s3_bucket_public_access_block.state.block_public_acls,
      aws_s3_bucket_public_access_block.state.block_public_policy,
      aws_s3_bucket_public_access_block.state.ignore_public_acls,
      aws_s3_bucket_public_access_block.state.restrict_public_buckets,
    ])
    error_message = "state bucket must block all public access"
  }
  assert {
    condition     = one(aws_s3_bucket_server_side_encryption_configuration.state.rule).apply_server_side_encryption_by_default[0].sse_algorithm == "aws:kms"
    error_message = "state must be encrypted with KMS"
  }
  assert {
    condition     = aws_kms_key.state.enable_key_rotation
    error_message = "KMS rotation must be on"
  }
}

run "default_region_and_tags" {
  command = plan

  assert {
    condition     = var.region == "ap-south-1"
    error_message = "default region must be ap-south-1"
  }
  assert {
    condition     = local.tags.synthetic == "true" && local.tags.stack == "bootstrap"
    error_message = "required tags missing"
  }
}

run "roles_are_scoped" {
  command = plan

  assert {
    condition     = aws_iam_role.gha_plan.name == "insurance-genai-dev-gha-plan"
    error_message = "plan role name"
  }
  assert {
    condition     = aws_iam_role.gha_deploy.max_session_duration == 3600
    error_message = "deploy role session must be 1 hour"
  }
}

run "rejects_bad_account_id" {
  command = plan
  variables {
    aws_account_id = "12345"
  }
  expect_failures = [var.aws_account_id]
}
