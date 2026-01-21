from __future__ import annotations

from uuid import uuid4

from app.schemas.api import SecurityCreate, SecurityResponse
from app.schemas.security import CryptoSecurity, EquitySecurity, EtfSecurity


# In-memory store (stand-in for a database)
_STORE: dict[str, SecurityResponse] = {}


def create_security(payload: SecurityCreate) -> SecurityResponse:
    """
    Create a security and store it in memory.

    Input:  SecurityCreate (request contract)
    Output: SecurityResponse (response contract)

    This function is intentionally small so you can swap storage later.
    """
    security_id = str(uuid4())

    # Convert request model -> domain model
    if payload.security_type == "equity":
        domain_obj = EquitySecurity(
            security_type="equity",
            symbol=payload.symbol,
            name=payload.name,
            currency=payload.currency,
            exchange=payload.exchange,
        )
    elif payload.security_type == "etf":
        domain_obj = EtfSecurity(
            security_type="etf",
            symbol=payload.symbol,
            name=payload.name,
            currency=payload.currency,
            exchange=payload.exchange,
            fund_family=payload.fund_family,
        )
    else:
        # crypto
        domain_obj = CryptoSecurity(
            security_type="crypto",
            symbol=payload.symbol,
            name=payload.name,
            currency=payload.currency,
            quote_currency=payload.quote_currency,
        )

    result = SecurityResponse(security_id=security_id, security=domain_obj)
    _STORE[security_id] = result
    return result


def get_security(security_id: str) -> SecurityResponse | None:
    """
    Fetch a security by its ID.
    Returns None if not found.
    """
    return _STORE.get(security_id)


def clear_store() -> None:
    """
    Useful during development/testing.
    """
    _STORE.clear()
