terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.100.0"
    }
  }
}

variable "account" {
  type = string
}
variable "subject_prefix" {
  type = string
  validation {
    condition     = can(regex("^repo:lakunzy7@[0-9]+/cloudguard@[0-9]+$", var.subject_prefix))
    error_message = "Use the immutable subject prefix from the repository OIDC API."
  }
}
provider "aws" {
  region              = "us-east-1"
  allowed_account_ids = [var.account]
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

locals {
  trail     = "arn:aws:s3:::cloudguard-cloudtrail-${var.account}"
  prefix    = "AWSLogs/${var.account}/CloudTrail/us-east-1/"
  artifacts = "arn:aws:s3:::cloudguard-lambda-artifacts-${var.account}"
  state     = "${local.artifacts}/project1/state/terraform.tfstate"
  release   = "${local.artifacts}/project1/releases/process-upload.zip"
  policies = {
    reader = jsonencode({
      Version = "2012-10-17"
      Statement = [
        { Effect = "Allow", Action = ["iam:GetPolicy", "iam:GetPolicyVersion"], Resource = "arn:aws:iam::${var.account}:policy/cloudguard-process-upload-s3-scoped" },
        { Effect = "Allow", Action = ["iam:ListAttachedRolePolicies", "iam:ListRolePolicies"], Resource = "arn:aws:iam::${var.account}:role/cloudguard-process-upload-role" },
        { Effect = "Allow", Action = "s3:ListBucket", Resource = local.trail, Condition = { StringLike = { "s3:prefix" = "${local.prefix}*" } } },
        { Effect = "Allow", Action = "s3:GetObject", Resource = "${local.trail}/${local.prefix}*" }
      ]
    })
    release = jsonencode({
      Version = "2012-10-17"
      Statement = [
        { Effect = "Allow", Action = "s3:ListBucket", Resource = local.artifacts },
        { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = [local.release, local.state, "${local.state}.tflock"] },
        { Effect = "Allow", Action = "s3:DeleteObject", Resource = "${local.state}.tflock" },
        { Effect = "Allow", Action = "s3:GetObjectTagging", Resource = local.release }
      ]
    })
  }
}
resource "aws_iam_role" "github" {
  for_each = local.policies
  name     = "cloudguard-project1-${each.key}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Condition = { StringEquals = {
        "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
        "token.actions.githubusercontent.com:sub" = "${var.subject_prefix}:ref:refs/heads/main"
      } }
    }]
  })
}
resource "aws_iam_role_policy" "permissions" {
  for_each = local.policies
  role     = aws_iam_role.github[each.key].id
  name     = "project1-${each.key}"
  policy   = each.value
}
output "roles" {
  value     = { for k, role in aws_iam_role.github : k => role.arn }
  sensitive = true
}
