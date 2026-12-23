variable "project" {
  description = "Project name, used as a prefix for every resource."
  type        = string
  default     = "insurance-genai"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,24}$", var.project))
    error_message = "project must be 3-25 lowercase letters, digits or hyphens."
  }
}

variable "env" {
  description = "Environment name."
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "prod"], var.env)
    error_message = "env must be dev or prod."
  }
}

variable "region" {
  description = "AWS region. Always passed explicitly because the CLI default region differs."
  type        = string
  default     = "ap-south-1"
}

variable "aws_account_id" {
  description = "The only AWS account this stack may touch. Set in the git-ignored local.tfvars."
  type        = string

  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "aws_account_id must be 12 digits."
  }
}

variable "github_owner" {
  description = "GitHub user or organisation that owns the repo."
  type        = string
}

variable "github_repo" {
  description = "GitHub repository name."
  type        = string
  default     = "insurance-genai-pipeline"
}

variable "deploy_environment" {
  description = "GitHub Actions environment allowed to assume the deploy role."
  type        = string
  default     = "dev"
}

variable "state_noncurrent_days" {
  description = "Days to keep old versions of state files."
  type        = number
  default     = 90
}
