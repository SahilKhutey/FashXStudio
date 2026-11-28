# Phase 10.1 Test Plan

1. **Unit Tests (`UNIT_TESTED` locally)**:
   - `tests/unit/b2b/test_permissions.py`
   - `tests/unit/b2b/test_tenant_config.py`
   - `tests/unit/b2b/test_tenant_lifecycle.py`
   - `tests/unit/b2b/test_membership_and_invitations.py`
2. **Security Tests (`UNIT_TESTED` locally)**:
   - `tests/security/test_tenant_isolation.py`
   - `tests/security/test_b2b_flag.py`
3. **PostgreSQL Integration & RLS Tests (`PENDING` Docker/Postgres)**:
   - Run `alembic upgrade head; downgrade -1; upgrade head; alembic check` against PostgreSQL
   - Verify RLS with missing `app.current_tenant_id`, cross-tenant queries, and pooled connection reuse
   - Run `scripts/ci/local_gate.sh` and GitHub Actions `integration` / `backend` / `security` jobs
