terraform {
  required_version = "1.17.3"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }

  # Partial config: values come from the git-ignored backend.local.hcl
  # (see backend.local.hcl.example). For the very first apply, a git-ignored
  # backend_override.tf switches this to local state; see README.md here.
  backend "s3" {}
}
