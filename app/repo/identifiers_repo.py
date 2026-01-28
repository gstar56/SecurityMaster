"""
DuckDB repository for identifier resolution.

This module provides:
- Database initialization for identifier tables
- CRUD operations for identifier mappings
- temporal resolution function (as-of queries)
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

import duckdb

from app.domain.identifiers import Identifier, IdentifierType
from app.schemas.identifiers import IdentifierResponse

#Use same DB file as main repo
DB_PATH = Path("secmaster.duckdb")

def _get_conn() -> duckdb.DuckDBPyConnection:
    """
    Open a connection to the DuckDB file.
    DuckDB automatically creates the file if it doesn already exist.
    """
    return duckdb.connect(str(DB_PATH))

def init_identifiers_db() -> None:
    """
    Create identifier-related tables if they don't exist.

    Tables:
    - security_identifiers: Crosswalk table linking external IDs to securities
    - identifier_aliases: Optional table for alternate formats (future use)
    
    This function is idempodent (safe to call multiple times).
    """
    with _get_conn() as conn:
        # Create security_identifiers crosswalk table
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS security_identifiers (
                id BIGINT PRIMARY KEY DEFAULT nexval('identifier_seq'),
                security_id TEXT NOT NULL,
                id_type TEXT NOT NULL,
                id_value_normalized TEXT NOT NULL,
                source TEXT DEFAULT 'manual',
                valid_from DATE NOT NULL,
                UNIQUE(id_type, id_value_normalized, valid_from)
                );
            """
        )

        #Create sequence for auto-incrementing IDs
        conn.execute(
            """
            CREATE SEQUENCE IF NOT EXISTS identifier_seq START 1;
            """
        )

        #Create indexes for fast lookup
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS id_identifiers_lookup
            ON security_identifiers(security_id);
            """
        )

        #Create identifier_aliases table (for future use)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS identifier_aliases (
                id BIGINT PRIMARY KEY DEFAULT nextval('alias_seq'),
                id_type TEXT NOT NULL,
                alias_value TEXT NOT NULL,
                canonical_value TEXT NOT NULL,
                UNIQUE(id_type, alias_value)
            );
            """
        )

        conn.execute(
            """
            CREATE SEQUENCE IF NOT EXISTS alias_seq START 1;
            """
        )

def create_identifier_mapping(
        security_id: str,
        identifier: Identifier,
        source: str,
        valid_from: date,
        valid_to: Optional[date] = None,
) -> IdentifierResponse:
    """
    Create a new identifier mapping for a security.

    Args:
        security_id: Internal security ID
        identifier: Validated Identifier domain object (already normalized)
        source: Source of this mapping (e.g., 'manual', 'openfigi')
        valid_from: Date from which this mapping is valid (inclusive)
        valid_to: Date until which this mapping is valid (exclusive), None = indefinitely

    Returns:
        IdentifierResponse with the created mapping

    Raises:
        duckdb.ConstraintException: If duplicate mapping exists (same id_type + id_value + valid_from)
    """
    init_identifiers_db()

    created_at_utc = datetime.now(timezone.utc)
    with _get_conn() as conn:
        # Insert the mapping
        result = conn.execute(
            """
            INSERT INTO security_identifiers (
            security_id, id_type, id_value_normalized, source, valid_from, valid_to, created_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            RETURNING id;
            """,
            (
                security_id,
                identifier.id_type.value,
                identifier.normalized_value,
                source,
                valid_from,
                valid_to,
                created_at_utc,
            ),
        ).fetchone()

        if result is None:
            raise RuntimeError("Failed to insert identifier mapping (no ID returned)")
        
        mapping_id = result[0]

    return IdentifierResponse(
        id=mapping_id,
        security_id=security_id,
        id_type=identifier.id_type,
        id_value_normalized=identifier.normalized_value,
        source=source,
        valid_from=valid_from,
        valid_to=valid_to,
        created_at_utc=created_at_utc,
    )

def resolve_identifier(
        id_type: IdentifierType,
        id_value: str,
        as_of_date: date,
) -> Optional[str]:
    """
     Resolve an identifier to a security_id using temporal as-of logic.

    As-of semantics:
        WHERE valid_from <= as_of_date
        AND (valid_to IS NULL OR valid_to > as_of_date)

    This means:
    - Mapping becomes active on valid_from (inclusive)
    - Mapping becomes inactive on valid_to (exclusive)
    - NULL valid_to means active indefinitely

    Args:
        id_type: Type of identifier to resolve
        id_value: Raw identifier value (will be normalized before lookup)
        as_of_date: Resolve as of this date

    Returns:
        security_id if found, None otherwise
    """
    init_identifiers_db()

    #Normalize the input using domain logic
    try:
        identifier = Identifier(id_type=id_type, value=id_value)
        normalized = identifier.normalized_value
    except Exception:
        #If normalization falis, can't resolve
        return None
    
    with _get_conn() as conn:
        row = conn.execute(
            """
            SELECT security_id
            FROM security_identifiers
            WHERE id_type = ?
                AND id_value_normalized = ?
                AND valid_from <= ?
                AND (valid_to IS NULL OR valid_to > ?)
            LIMIT 1;
            """,
            (id_type.value, normalized, as_of_date, as_of_date),
        ).fetchone()

    if row is None:
        return None
    
    return row[0]

def get_identifiers_for_security(security_id: str) -> list[IdentifierResponse]:
    """
    Retrieve all identifier mappings for a given security.

    Args:
        security_id: Internal security ID

    Returns:
        List of IdentifierResponse objects (may be empty)
    """
    init_identifiers_db()

    with _get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                id,
                security_id,
                id_type,
                id_value_normalized,
                source,
                valid_from,
                valid_to,
                created_at_utc
            FROM security_identifiers
            WHERE security_id = ?
            ORDER BY created_at_utc DESC;
            """,
            (security_id,),
        ).fetchall()

    results: list[IdentifierResponse] = []
    for row in rows:
        results.append(
            IdentifierResponse(
                id=row[0],
                security_id=row[1],
                id_type=IdentifierType(row[2]),
                id_value_normalized=row[3],
                source=row[4],
                valid_from=row[5],
                valid_to=row[6],
                created_at_utc=row[7],
            )
        )
    return results
