from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

class SecurityBase(BaseModel):
    """
    Base model for all supported security types.

    This is a "domain model": it represents the business idea of a security
    (stock, ETF, crypto) and enforces normalization + validation rules.

    Key Pydantic v2 features demonstrated:
    - Field constraints (min_length, max_length)
    - field_validator: validates/normalizes a single field
    - model_validator: validates multiple fields together
    - model_validate: validate dict -> model
    - model_dump: model -> dict
    """

    security_type: Literal["equity", "etf", "crypto"] = Field(
        ...,
        description= "Discriminator field that indentifies the security subtype.",
    )

    symbol: str = Field(
        ...,
        min_length=1,
        max_length=20,
        description="Identifier such as AAPL, SPY, BTC-USD"
    )

    name: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Human-friendly security name (optional)"
    )

    currency: str = Field(
        default="USD",
        min_length=3,
        max_length=3,
        description="3-letter currency code (default USD)"
    )
     
    is_active: bool = Field(
        default=True,
        description="Whether this security is active"
    )

    created_at_utc: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Creation timestamp (UTC)."
    )

    #Field level validators

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, sym: str) -> str:
        """
        Normalize user input for symbol:
        - trim spaces
        - uppercase
        - reject empty after trimming
        """

        sym2 = sym.strip().upper()
        if not sym2:
            raise ValueError("symbol cannot be empty after trimming")
        return sym2
    
    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, cur: str) -> str:
        """
        Normalize currency code:
        - trim spaces
        - uppercase
        - must be exactly 3 characters
        """
        cur2 = cur.strip().upper()
        if len(cur2) != 3:
            raise ValueError("currency must be a 3-letter code")
        return cur2
    
class EquitySecurity(SecurityBase):
    security_type: Literal["equity"] = "equity"

    exchange: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Exchange name/code. Optional for now."
    )

    @model_validator(mode="after")
    def equity_rules(self) -> "EquitySecurity":
        """
        Cross-field rules for equities (simple starter rule):
        - Equity symbols typically do NOT look like crypto pairs (BTC-USD).
        """
        if "-" in self.symbol:
            raise ValueError("equity symbol should not contain '-' (looks like a pair)")
        return self

class EtfSecurity(SecurityBase):
    security_type: Literal["etf"] = "etf"

    exchange: Optional[str] = Field(
        default=None,
        max_length=50,
        description="Exchange name/code. Optional for now."
    )

    fund_family: Optional[str] = Field(
        default=None,
        max_length=100,
        description="ETF Provider. Optional."
    )

    @model_validator(mode="after")
    def etf_rules(self) -> "EtfSecurity":
        """
        ETFs also generally do not look like crypto pairs
        """
        if "-" in self.symbol:
            raise ValueError("equity symbol should not contain '-' (looks like a pair)")
        return self

class CryptoSecurity(SecurityBase):
    security_type: Literal["crypto"] = "crypto"

    quote_currency: str = Field(
        default="USD",
        min_length=3,
        max_length=10,
        description="Quote currency for a crypto pair symbol (default USD)"
    )

    @field_validator("quote_currency")
    @classmethod
    def normalize_quote_currency(cls, cur: str) -> str:
        cur2 = cur.strip().upper()
        if len(cur2) < 3:
            raise ValueError("quote_currency must be at least 3 characters")
        return cur2
    
    @model_validator(mode="after")
    def crypto_rules(self) -> "CryptoSecurity":
        """
        Cross-field crypto rule:
        - If symbol is a pair like BTC-USD, the suffix must match quote_currency.
        """
        if "-" in self.symbol:
            base, quote = self.symbol.split("-", 1)
            if not base:
                raise ValueError("crypto symbol base cannot be empty")
            if quote != self.quote_currency:
                raise ValueError("crypto symbol quote must match quote_currency")
        return self
    