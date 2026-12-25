# AWS Secrets Manager Module — ap-south-1

resource "aws_secretsmanager_secret" "database" {
  name                    = "fashx/${var.environment}/postgres/database-url"
  description             = "PostgreSQL database connection URL for ${var.environment}"
  recovery_window_in_days = var.environment == "prod" ? 30 : 0

  tags = {
    Environment = var.environment
  }
}

resource "aws_secretsmanager_secret_version" "database" {
  secret_id     = aws_secretsmanager_secret.database.id
  secret_string = var.database_url
}

resource "aws_secretsmanager_secret" "redis" {
  name                    = "fashx/${var.environment}/redis/url"
  description             = "Redis/Valkey broker connection URL for ${var.environment}"
  recovery_window_in_days = var.environment == "prod" ? 30 : 0

  tags = {
    Environment = var.environment
  }
}

resource "aws_secretsmanager_secret_version" "redis" {
  secret_id     = aws_secretsmanager_secret.redis.id
  secret_string = var.redis_url
}

resource "aws_secretsmanager_secret" "migration" {
  name                    = "fashx/${var.environment}/postgres/migration-url"
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "migration" {
  secret_id     = aws_secretsmanager_secret.migration.id
  secret_string = var.migration_url != "" ? var.migration_url : var.database_url
}

resource "aws_secretsmanager_secret" "auth_jwks" {
  name                    = "fashx/${var.environment}/auth/jwks-url"
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "auth_jwks" {
  count         = var.auth_jwks_url != "" ? 1 : 0
  secret_id     = aws_secretsmanager_secret.auth_jwks.id
  secret_string = var.auth_jwks_url
}

resource "aws_secretsmanager_secret" "auth_issuer" {
  name                    = "fashx/${var.environment}/auth/issuer"
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "auth_issuer" {
  count         = var.auth_issuer != "" ? 1 : 0
  secret_id     = aws_secretsmanager_secret.auth_issuer.id
  secret_string = var.auth_issuer
}

resource "aws_secretsmanager_secret" "fashn_api_key" {
  name                    = "fashx/${var.environment}/fashn/api-key"
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "fashn_api_key" {
  count         = var.fashn_api_key != "" ? 1 : 0
  secret_id     = aws_secretsmanager_secret.fashn_api_key.id
  secret_string = var.fashn_api_key
}
