-- ============================================================================
-- Identifier Resolution Schema
-- ============================================================================
--
-- This file documents the schema for external identifier resolution.
-- While DuckDB auto-creates tables via init_identifiers_db(), this SQL
-- serves as:
-- 1. Schema documentation
-- 2. Reference for migration to PostgreSQL/SQLAlchemy
-- 3. Manual table creation if needed
--
-- Created: 2025-01-26
-- ============================================================================

-- ============================================================================
-- SEQUENCES
-- ============================================================================

CREATE SEQUENCE IF NOT EXISTS identifier_seq START 1;
CREATE SEQUENCE IF NOT EXISTS alias_seq START 1;

-- ============================================================================
-- TABLE: security_identifiers
-- ============================================================================
--
-- Purpose: Crosswalk table mapping external identifiers to internal security_id
--
-- Key Design Decisions:
-- 1. Temporal versioning: valid_from/valid_to support identifier changes over time
--    Example: Ticker changes from "FB" to "META" on 2022-06-09
-- 2. Normalized storage: id_value_normalized is canonical form (uppercase, no spaces)
-- 3. Source tracking: Records where identifier came from (manual, API, vendor)
-- 4. UNIQUE constraint: Prevents duplicate mappings for same (id_type, id_value, valid_from)
--

CREATE TABLE IF NOT EXISTS security_identifiers (
    id BIGINT PRIMARY KEY DEFAULT nextval('identifier_seq'),    --Primary key
    security_id TEXT NOT NULL,                                  --Foreign key to securities table
    id_type TEXT NOT NULL,                                      --ID Classification and value; CUSIP, ISIN, FIGI, TICKER, INTERNAL
    id_value_normalized TEXT NOT NULL,                          --Canonical form (uppercase, trimmed)
    source TEXT DEFAULT 'manual',                               --Metadata, source of this mapping
    valid_from DATE NOT NULL,                                   --Inclusive start date
    valid_to DATE,                                              --Exclusive end date (NULL = active indefinitely)
    created_at_utc TIMESTAMP NOT NULL,                          --Audit trail
    UNIQUE(id_type, id_value_normalized, valid_from)            --Constraints
);

COMMENT ON TABLE security_identifiers IS 'Crosswalk table mapping external identifiers to securities with temporal versioning';
COMMENT ON COLUMN security_identifiers.security_id IS 'Internal UUID for the security';
COMMENT ON COLUMN security_identifiers.id_type IS 'Type: CUSIP, ISIN, FIGI, TICKER, INTERNAL';
COMMENT ON COLUMN security_identifiers.id_value_normalized IS 'Normalized identifier value (uppercase, no spaces/hyphens)';
COMMENT ON COLUMN security_identifiers.source IS 'Source of this mapping (manual, openfigi, bloomberg, etc.)';
COMMENT ON COLUMN security_identifiers.valid_from IS 'Date this mapping became active (inclusive)';
COMMENT ON COLUMN security_identifiers.valid_to IS 'Date this mapping became inactive (exclusive), NULL = still active';
COMMENT ON COLUMN security_identifiers.created_at_utc IS 'When this mapping was created in our system';

-- ============================================================================
-- INDEXES: security_identifiers
-- ============================================================================

--Index for fast indentifier resolution (as-of queries)
CREATE INDEX IF NOT EXISTS idx_identifiers_lookup
ON security_identifiers(id_type, id_value_normalized, valid_from, valid_to);

--Index for reverse lookup (find all identifiers for a security)
CREATE INDEX IF NOT EXISTS idx_identifiers_security
ON security_identifiers(security_id);

-- ============================================================================
-- TABLE: identifier_aliases
-- ============================================================================
--
-- Purpose: Store alternate formats of identifiers that map to the same canonical value
--
-- Use cases:
-- 1. CUSIP with/without hyphens: "037833100" ↔ "037-833-100"
-- 2. ISIN with/without spaces: "US0378331005" ↔ "US 0378331005"
-- 3. Ticker variants: "BRK.A" ↔ "BRK-A"

CREATE TABLE IF NOT EXISTS identifier_aliases (
    id BIGINT PRIMARY KEY DEFAULT nextval('alias_seq'),     --Primary key
    id_type TEXT NOT NULL,                                  --Identifier type
    alias_value TEXT NOT NULL,                              --Alternate format (as per user typed it)
    canonical_value TEXT NOT NULL,                          --Canonical format (matches id_value_normalized in security_identifiers)
    UNIQUE(id_type, alias_value)                            --Constraints  
);

COMMENT ON TABLE identifier_aliases IS 'Maps alternate identifier formats to canonical normalized values';
COMMENT ON COLUMN identifier_aliases.alias_value IS 'User-provided format (e.g., "037-833-100")';
COMMENT ON COLUMN identifier_aliases.canonical_value IS 'Canonical format (e.g., "037833100")';


-- ============================================================================
-- EXAMPLE QUERIES
-- ============================================================================

-- Example 1: Resolve ISIN to security_id as of 2025-01-15
--
-- SELECT security_id
-- FROM security_identifiers
-- WHERE id_type = 'ISIN'
--   AND id_value_normalized = 'US0378331005'
--   AND valid_from <= '2025-01-15'
--   AND (valid_to IS NULL OR valid_to > '2025-01-15')
-- LIMIT 1;


-- Example 2: Find all identifiers for a security
--
-- SELECT id_type, id_value_normalized, valid_from, valid_to, source
-- FROM security_identifiers
-- WHERE security_id = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890'
-- ORDER BY created_at_utc DESC;


-- Example 3: Find ticker changes for a security
--
-- SELECT id_value_normalized AS ticker, valid_from, valid_to
-- FROM security_identifiers
-- WHERE security_id = 'abc123'
--   AND id_type = 'TICKER'
-- ORDER BY valid_from DESC;


-- ============================================================================
-- MIGRATION NOTES (for future PostgreSQL/SQLAlchemy migration)
-- ============================================================================
--
-- 1. Change BIGINT to SERIAL or use PostgreSQL sequences
-- 2. Add explicit FOREIGN KEY constraints to securities table
-- 3. Consider adding CHECK constraints:
--    - CHECK (valid_to IS NULL OR valid_to > valid_from)
--    - CHECK (id_type IN ('CUSIP', 'ISIN', 'FIGI', 'TICKER', 'INTERNAL'))
-- 4. Add GIN index on id_value_normalized for fuzzy search (PostgreSQL only)
-- 5. Consider partitioning by id_type if table grows >10M rows
--
-- ============================================================================