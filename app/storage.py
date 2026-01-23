from __future__ import annotations

from uuid import uuid4

from app.schemas.api import SecurityCreate, SecurityResponse
from app.schemas.security import CryptoSecurity, EquitySecurity, EtfSecurity, BondSecurity, OptionSecurity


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
    elif payload.security_type == "bond":
        security = BondSecurity(
            security_type="bond",
            symbol=payload.symbol,
            name=payload.name,
            currency=payload.currency,
            issuer=payload.issuer,
            coupon_rate=payload.coupon_rate,
            maturity_date=payload.maturity_date,
            face_value=payload.face_value,
        )
    elif payload.security_type == "option":
        domain_obj = OptionSecurity(
            security_type="option",
            symbol=payload.symbol,
            name=payload.name,
            currency=payload.currency,
            underlying_symbol=payload.underlying_symbol,
            strike=payload.strike,
            expiration=payload.expiration,
            option_type=payload.option_type,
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
