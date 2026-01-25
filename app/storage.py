from __future__ import annotations

from uuid import uuid4

from app.schemas.api import SecurityCreate, SecurityResponse
from app.repo.duckdb_repo import create_security as db_create_security
from app.repo.duckdb_repo import get_security as db_get_security

def create_security(payload: SecurityCreate) -> SecurityResponse:
    """
    Create a security record in the database.
    Generates a new security_id.
    """
    security_id = str(uuid4())
    return db_create_security(payload=payload, security_id=security_id)


def get_security(security_id: str) -> SecurityResponse | None:
    """
    Retrieve a security record by its ID.
    Returns None if not found.
    """
    return db_get_security(security_id)
