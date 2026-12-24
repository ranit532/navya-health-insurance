data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  name       = "${var.project}-${var.env}"
  account_id = data.aws_caller_identity.current.account_id
  partition  = data.aws_partition.current.partition

  # Globally unique, but computed at plan time so the account ID never sits in committed code.
  state_bucket = "${var.project}-tfstate-${local.account_id}-${var.region}"
  logs_bucket  = "${var.project}-s3logs-${local.account_id}-${var.region}"

  github_sub_prefix = "repo:${var.github_owner}/${var.github_repo}"

  tags = {
    project   = var.project
    env       = var.env
    stack     = "bootstrap"
    synthetic = "true"
  }
}
