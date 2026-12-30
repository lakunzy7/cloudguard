terraform {
  required_version = ">= 1.10.0"
  backend "s3" {
    key          = "project1/state/terraform.tfstate"
    region       = "us-east-1"
    use_lockfile = true
  }
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.100.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }
}

provider "aws" {
  region = "us-east-1"
}

data "aws_caller_identity" "current" {}

data "archive_file" "upload" {
  type        = "zip"
  source_file = "${path.module}/../lambda/process_upload/handler.py"
  output_path = "${path.module}/upload.zip"
}

# Publish a checksummed build without mutating the running function or its role.
resource "aws_s3_object" "release" {
  bucket      = "cloudguard-lambda-artifacts-${data.aws_caller_identity.current.account_id}"
  key         = "project1/releases/process-upload.zip"
  source      = data.archive_file.upload.output_path
  source_hash = data.archive_file.upload.output_base64sha256
  metadata = {
    sha256 = data.archive_file.upload.output_sha256
  }
}
