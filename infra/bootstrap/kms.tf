# Customer-managed key for Terraform state (about USD 1/month).
resource "aws_kms_key" "state" {
  description             = "${local.name} Terraform state encryption"
  enable_key_rotation     = true
  deletion_window_in_days = 30
  policy                  = data.aws_iam_policy_document.state_key.json
}

resource "aws_kms_alias" "state" {
  name          = "alias/${local.name}-tfstate"
  target_key_id = aws_kms_key.state.key_id
}

data "aws_iam_policy_document" "state_key" {
  # Key policies must name the account root so IAM policies can grant use of the key.
  # "*" as resource inside a key policy means "this key" (AWS requirement), not all resources.
  #checkov:skip=CKV_AWS_111:Key policy; "*" resource means this key only. Default AWS key policy.
  #checkov:skip=CKV_AWS_356:Key policy; "*" resource means this key only. Default AWS key policy.
  #checkov:skip=CKV_AWS_109:Key policy; account root must administer the key or it becomes unmanageable.
  statement {
    sid       = "AccountAdmin"
    actions   = ["kms:*"]
    resources = ["*"]
    principals {
      type        = "AWS"
      identifiers = ["arn:${local.partition}:iam::${local.account_id}:root"]
    }
  }
}
