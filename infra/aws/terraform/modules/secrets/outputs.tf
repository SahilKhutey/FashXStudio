output "database_secret_arn" {
  value       = aws_secretsmanager_secret.database.arn
  description = "ARN of the database connection URL secret"
}

output "redis_secret_arn" {
  value       = aws_secretsmanager_secret.redis.arn
  description = "ARN of the Redis connection URL secret"
}

output "migration_secret_arn" {
  value       = aws_secretsmanager_secret.migration.arn
  description = "ARN of the PostgreSQL migration connection URL secret"
}

output "auth_jwks_secret_arn" {
  value       = aws_secretsmanager_secret.auth_jwks.arn
  description = "ARN of the AUTH_JWKS_URL secret"
}

output "auth_issuer_secret_arn" {
  value       = aws_secretsmanager_secret.auth_issuer.arn
  description = "ARN of the AUTH_ISSUER secret"
}

output "fashn_api_key_secret_arn" {
  value       = aws_secretsmanager_secret.fashn_api_key.arn
  description = "ARN of the FASHN_API_KEY secret"
}
