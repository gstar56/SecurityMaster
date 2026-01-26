from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
import duckdb

from app.schemas.api import SecurityCreate, SecurityResponse
from app.schemas.security import (
    BondSecurity, 
    CryptoSecurity,
    EquitySecurity,
    EtfSecurity,
    OptionSecurity
)

DB_PATH = Path("secmaster.duckdb")

@dataclass(frozen=True)
class SearchFilters:
    """
    Filters for searching securities.
    Using a dataclass keeps this simple and typed.
    """

    security_type: Optional[str] = None
    symbol: Optional[str] = None
    name_contains: Optional[str] = None
    issuer_contains: Optional[str] = None
    underlying_symbol: Optional[str] = None
    limit: int = 50
    offset: int = 0

def _get_conn() -> duckdb.DuckDBPyConnection:
    """
    Open a connection to the DuckDB file.
    DuckDB creates the file automatically if it doesnt exist.
    """
    return duckdb.connect(str(DB_PATH))

def init_db() -> None:
    """
    Create tables if they don't exist.
    We keep one table to store a normalized "base" record plus a JSON blob for type-specific fields.
    """
    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS securities (
            security_id TEXT PRIMARY KEY,
            security_type TEXT NOT NULL,
            symbol TEXT NOT NULL,
            name TEXT,
            currency TEXT NOT NULL,
            created_at_utc TIMESTAMP NOT NULL,
            payload_json TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS idx_securities_type ON securities(security_type);"""
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS idx_securities_symbol ON securities(symbol);"""
        )

def _create_domain_from_create_payload(payload: SecurityCreate):
    """
    Convert a SecurityCreate (input contract) into a validated domain model.
    (EquitySecurity, BondSecurity, etc)
    """
    if payload.security_type == "equity":
        return EquitySecurity(
            security_type="equity",
            symbol=payload.symbol,
            name=payload.name,
            currency=payload.currency,
            exchange=getattr(payload, "exchange", None),
        )
    if payload.security_type == "etf":
        return EtfSecurity(
            security_type="etf",
            symbol=payload.symbol,
            name=payload.name,
            currency=payload.currency,
            exchange=getattr(payload, "exchange", None),
            fund_family=getattr(payload, "fund_family", None),
        )
    if payload.security_type == "crypto":
        return CryptoSecurity(
            security_type="crypto",
            symbol=payload.symbol,
            name=payload.name,
            currency=payload.currency,
            quote_currency=getattr(payload, "quote_currency", None),
        )
    if payload.security_type == "bond":
        return BondSecurity(
            security_type="bond",
            symbol=payload.symbol,
            name=payload.name,
            currency=payload.currency,
            issuer=getattr(payload, "issuer"),
            coupon_rate=getattr(payload, "coupon_rate"),
            maturity_date=getattr(payload, "maturity_date"),
            face_value=getattr(payload, "face_value"),
        )
    
    #option
    return OptionSecurity(
        security_type="option",
        symbol=payload.symbol,
        name=payload.name,
        currency=payload.currency,
        underlying_symbol=getattr(payload, "underlying_symbol"),
        strike=getattr(payload, "strike"),
        expiration_date=getattr(payload, "expiration"),
        option_type=getattr(payload, "option_type"),
    )


def create_security(payload:SecurityCreate, security_id: str) -> SecurityResponse:
    """
    Persist one security to DuckDB.
    We accept security_id from the caller so the API can be consistent across repo types.
    """
    init_db()
    domain_obj = _create_domain_from_create_payload(payload)

    #model_dump() turns a Pydantic model into a plain dict
    payload_dict = domain_obj.model_dump()

    #We store the entire domain object as JSON string for flexibility.
    #DuckDB can also query JSON later if needed.
    import json
    payload_json = json.dumps(payload_dict)

    with _get_conn() as conn:
        conn.execute(
            """
            INSERT INTO securities (
                security_id, security_type, symbol, name, currecy, created_at_utc, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                security_id,
                domain_obj.security_type,
                domain_obj.symbol,
                domain_obj.name,
                domain_obj.currency,
                domain_obj.created_at_utc,
                payload_json,
            ),
        )
    return SecurityResponse(security_id=security_id, security=domain_obj)

def get_security(security_id: str) -> Optional[SecurityResponse]:
    """
    Fetch a security by id and return it as a SecurityResponse (Pydantic output model).
    """
    init_db()

    with _get_conn() as conn:
        row = conn.execute(
            """
            SELECT payload_json
            FROM securities
            WHERE security_id = ?
            """,
            (security_id,),
        ).fetchone()

    if row is None:
        return None
    
    import json
    payload_dict: dict[str, Any] = json.loads(row[0])

    # Re-validate loaded dict into the correct domain type
    # by checking security_type inside the dict
    sec_type = payload_dict.get("security_type")
    if sec_type == "equity":
        domain = EquitySecurity.model_validate(payload_dict)
    elif sec_type == "etf":
        domain = EtfSecurity.model_validate(payload_dict)
    elif sec_type == "crypto":
        domain = CryptoSecurity.model_validate(payload_dict)
    elif sec_type == "bond":
        domain = BondSecurity.model_validate(payload_dict)
    else:
        domain = OptionSecurity.model_validate(payload_dict)
    
    return SecurityResponse(security_id=security_id, security=domain)

def search_securities(filters: SearchFilters) -> list[SecurityResponse]:
    """
    Search securities using simple filters.
    Returns a list of SecurityResponse objects.

    We build a parameterized query to avoid SQL injection.
    """
    init_db()

    where_clauses: list[str] = []
    params: list[Any] = []

    if filters.security_type:
        where_clauses.append("security_type = ?")
        params.append(filters.security_type)
    
    if filters.symbol:
        where_clauses.append("symbol = ?")
        params.append(filters.symbol)

    if filters.name_contains:
        where_clauses.append("name LIKE ?")
        params.append(f"%{filters.name_contains}%")

    sql = """
    SELECT security_id, payload_json
    FROM securities
    """

    if where_clauses:
        sql += " WHERE " + " AND ".join(where_clauses) # Combine clauses with AND

    sql += " ORDER BY symbol ASC LIMIT ? OFFSET ?"
    params.extend([filters.limit, filters.offset])

    import json
    results: list[SecurityResponse] = []

    with _get_conn() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    for security_id, payload_json in rows:
        payload_dict: dict[str, Any] = json.loads(payload_json)

        sec_type = payload_dict.get("security_type")
        if sec_type == "equity":
            domain = EquitySecurity.model_validate(payload_dict)
        elif sec_type == "etf":
            domain = EtfSecurity.model_validate(payload_dict)            
        elif sec_type == "crypto":
            domain = CryptoSecurity.model_validate(payload_dict)
        elif sec_type == "bond":
            domain = BondSecurity.model_validate(payload_dict)
        else:
            domain = OptionSecurity.model_validate(payload_dict)

        results.append(SecurityResponse(security_id=security_id, security=domain))
    
    return results

