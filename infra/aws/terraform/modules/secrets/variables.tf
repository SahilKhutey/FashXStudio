variable "environment" {
  type        = string
  description = "Deployment environment name (dev, staging, prod)"
}

variable "database_url" {
  type        = string
  description = "PostgreSQL connection string"
  sensitive   = true
}

variable "redis_url" {
  type        = string
  description = "Redis/Valkey connection string"
  sensitive   = true
}

variable "migration_url" {
  type        = string
  description = "Optional privileged PostgreSQL URL for Alembic migrations (defaults to database_url)"
  default     = ""
  sensitive   = true
}

variable "auth_jwks_url" {
  type        = string
  description = "Supabase/OIDC JWKS URL for AUTH_MODE=jwks"
  default     = ""
}

variable "auth_issuer" {
  type        = string
  description = "Supabase/OIDC JWT issuer URL"
  default     = ""
}

variable "fashn_api_key" {
  type        = string
  description = "Optional FASHN API key for live virtual try-on"
  default     = ""
  sensitive   = true
}
