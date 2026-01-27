from __future__ import annotations

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator
from datetime import date
from app.schemas.security import CryptoSecurity, EquitySecurity, EtfSecurity, OptionSecurity, BondSecurity
from app.schemas.security_types import OptionType



# -----------------------------
# Input models (what client sends)
# -----------------------------

class SecurityCreateBase(BaseModel):
    """
    Common input fields for creating a security.
    This is the "request contract" layer.
    """
    model_config = ConfigDict(extra="forbid")  # disallow unknown fields

    symbol: str = Field(..., min_length=1, max_length=20, description="e.g., AAPL, SPY, BTC-USD")
    name: Optional[str] = Field(None, max_length=200, description="Optional human-readable name")
    currency: str = Field("USD", min_length=3, max_length=3, description="3-letter currency code (default USD)")

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, v: str) -> str:
        v2 = v.strip().upper()
        if not v2:
            raise ValueError("symbol cannot be empty")
        return v2

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, v: str) -> str:
        v2 = v.strip().upper()
        if len(v2) != 3:
            raise ValueError("currency must be a 3-letter code (e.g., USD)")
        return v2


class EquityCreate(SecurityCreateBase):
    security_type: Literal["equity"] = Field("equity", description="Discriminator for equity payloads")
    exchange: Optional[str] = Field(None, max_length=50, description="Optional exchange (e.g., NASDAQ, NYSE)")


class EtfCreate(SecurityCreateBase):
    security_type: Literal["etf"] = Field("etf", description="Discriminator for ETF payloads")
    exchange: Optional[str] = Field(None, max_length=50, description="Optional exchange (e.g., NYSEARCA)")
    fund_family: Optional[str] = Field(None, max_length=100, description="Optional fund family (e.g., Vanguard)")


class CryptoCreate(SecurityCreateBase):
    security_type: Literal["crypto"] = Field("crypto", description="Discriminator for crypto payloads")
    quote_currency: str = Field("USD", min_length=3, max_length=10, description="Quote currency for pair symbols (default USD)")

    @field_validator("quote_currency")
    @classmethod
    def normalize_quote_currency(cls, v: str) -> str:
        v2 = v.strip().upper()
        if len(v2) < 3:
            raise ValueError("quote_currency must be at least 3 characters (e.g., USD)")
        return v2

class BondCreate(SecurityCreateBase):
    security_type: Literal["bond"] = Field("bond", description="Discriminator for bond payloads")
    issuer: str = Field(..., min_length=2, max_length=200)
    coupon_rate: float = Field(..., ge=0.0, le=100.0, description="Annual coupon rate as a percent")
    maturity_date: date = Field(..., description="Date the bond matures")
    face_value: float = Field(1000.0, gt=0.0, description="Face value of the bond")

class OptionCreate(SecurityCreateBase):
    security_type: Literal["option"] = Field("option", description="Discriminator for option payloads")
    underlying_symbol: str = Field(..., min_length=1, max_length=20)
    strike: float = Field(..., gt=0.0)
    expiration: date = Field(...)
    option_type: OptionType = Field(...)

    @field_validator("underlying_symbol")
    @classmethod
    def normalize_underlying_symbol(cls, v: str) -> str:
        v2 = v.strip().upper()
        if not v2:
            raise ValueError("underlying_symbol cannot be empty")
        return v2


# Discriminated union for clean /docs schemas.
SecurityCreate = Annotated[
    Union[EquityCreate, EtfCreate, CryptoCreate, BondCreate, OptionCreate],
    Field(discriminator="security_type"),
]


# -----------------------------
# Output models (what API returns)
# -----------------------------

# Also make the output security field a discriminated union, so /docs shows the correct subtype.
SecurityOut = Annotated[
    Union[EquitySecurity, EtfSecurity, CryptoSecurity, BondSecurity, OptionSecurity],
    Field(discriminator="security_type"),
]


class SecurityResponse(BaseModel):
    """
    What the API returns after create/get.
    This is the "response contract".
    """
    model_config = ConfigDict(extra="forbid")

    security_id: str = Field(..., description="Server-generated ID for this security")
    security: SecurityOut = Field(..., description="Validated security object")


class HealthResponse(BaseModel):
    status: str
