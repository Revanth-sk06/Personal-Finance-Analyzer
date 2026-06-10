-- ─────────────────────────────────────────────────────────────────────────────
-- docker/postgres/init.sql
-- Runs once on first container start (before Alembic migrations)
-- Enables required PostgreSQL extensions
-- ─────────────────────────────────────────────────────────────────────────────

-- Enable pgvector for transaction embedding similarity search
CREATE EXTENSION IF NOT EXISTS vector;

-- Enable uuid-ossp for uuid_generate_v4() (backup to gen_random_uuid())
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enable pg_trgm for fuzzy merchant name matching
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Enable btree_gin for composite indexes on JSONB + standard columns
CREATE EXTENSION IF NOT EXISTS btree_gin;

-- Confirm extensions loaded
SELECT extname, extversion FROM pg_extension
WHERE extname IN ('vector', 'uuid-ossp', 'pg_trgm', 'btree_gin');
