from __future__ import annotations

from datetime import datetime, timezone, date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.security_types import SecurityType, OptionType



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
    

class BondSecurity(SecurityBase):
    security_type: Literal["bond"] = "bond"

    issuer: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Bond issuer"
    )

    coupon_rate: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Annual coupon rate as a percent (0 to 100)"
    )

    maturity_date: date = Field(
        ...,
        description="Date the bond matures (YYYY-MM-DD)"
    )

    face_value: float = Field(
        default=1000.0,
        gt=0.0,
        description="Face value of the bond (default 1000.0)"
    )

    @model_validator(mode="after")
    def bond_rules(self) -> "BondSecurity":
        """
        Cross-field bond rules:
        - Maturity date must be in the future.
        """
        if self.maturity_date <= date.today():
            raise ValueError("maturity_date must be in the future")
        return self
    

class OptionSecurity(SecurityBase):
    security_type: Literal["option"] = "option"

    underlying_symbol: str = Field(
        ...,
        min_length=1,
        max_length=20,
        description="Underlying Symbol"
    )

    strike: float = Field(
        ...,
        gt=0.0,
        description="Strike price"
    )

    expiration: date = Field(
        ...,
        description="Expiration date (YYYY-MM-DD)"
    )

    option_type: OptionType = Field(
        ...,
        description="Option type: CALL or PUT"
    )   

    @field_validator("underlying_symbol")
    @classmethod
    def normalize_underlying_symbol(cls, sym: str) -> str:
        sym2 = sym.strip().upper()
        if not sym2:
            raise ValueError("underlying_symbol cannot be empty after trimming")
        return sym2
    
    @model_validator(mode="after")
    def option_rules(self) -> "OptionSecurity":
        """
        Cross-field option rules:
        - Expiration date must be in the future.
        """
        if self.expiration <= date.today():
            raise ValueError("expiration date must be in the future")
        if "-" in self.underlying_symbol:
            raise ValueError("underlying_symbol should not contain '-'")
        return self

