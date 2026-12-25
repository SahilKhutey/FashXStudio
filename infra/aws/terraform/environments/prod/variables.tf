variable "aws_region" {
  type        = string
  description = "AWS region for deployment"
  default     = "ap-south-1"
}

variable "environment" {
  type        = string
  description = "Deployment environment"
  default     = "prod"
}

variable "account_id" {
  type        = string
  description = "AWS Account ID"
  default     = "123456789012"
}

variable "certificate_arn" {
  type        = string
  description = "Optional ACM certificate ARN for HTTPS on the production ALB"
  default     = ""
}
