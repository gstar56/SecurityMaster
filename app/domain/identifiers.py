"""
Identifier domain primitives for SecurityMaster

This module provides:
- IdentifierType enum (CUSIP, ISIN, FIGI, TICKER, INTERNAL)
- Identifier Pydantic model with normalization and optional check digit validation
- Check digit algorithms (ISIN Luhn mod-10, CUSIP weighted modulus)

Normalization ensures consistent storage and lookup regardless of input format.
Check digit valudation catches data entry errors and malformed external IDs.
"""

from __future__ import annotations
from dataclasses import dataclass
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator

# ===========================
# ENUMS
# ===========================

class IdentifierType(StrEnum):
    """
    External identifier types supported by SecurityMaster.

    - CUSIP: 9-character North American security identifier
    - ISIN: 12-character international security identifier (includes CUSIP + country code)
    - FIGI: 12-character Bloomberg Global Identifier
    - TICKER: Exchange ticker symbol (1-10 characters)
    - INTERNAL: Proprietary/legacy identifiers (no validation)
    """

    CUSIP = "CUSIP"
    ISIN = "ISIN"
    FIGI = "FIGI"
    TICKER = "TICKER"
    INTERNAL = "INTERNAL"

# ============================================================================
# LEGACY DATACLASS (kept for backward compatibility)
# ============================================================================   

@dataclass(frozen=True, order=True)
class SecurityId:
    """
    SecurityId is a normalized identifier wrapper.

    DEPRECEATED: Use Identifier Pydantic model for new code.
    Kept for backward compatibility with existing sorting/comparison code.
    
    - frozen=True makes it immutable (safe to use as dict keys)
    - order=True generates ordering methods so it can be sorted.
    """

    value: str

    def __post_init__(self) -> None:
        """
        dataclasses call __post_init__ after __init__.

        Because frozen=True prevents normal assignment, we use object.__setattr__ to store the normalized value.
        """
        normalized = self._normalize(self.value)
        object.__setattr__(self, "value", normalized)

    @staticmethod
    def _normalize(raw: str) -> str:
        """
        Normalize identifier:
        - strip whitespace
        - uppercase
        """
        return raw.strip().upper()
    
    def __repr__(self) -> str:
        """
        Human-friendly debug representation.
        """
        return f"SecurityId({self.value!r})"
    
# ======================================
# CHCEK DIGIT ALGORITHMS
# ======================================

def _validate_isin_check_digit(isin: str) -> bool:
    """
    Validate ISIN check digit using Luhn mod-10 algorithm.

    ISIN format: CC NNNNNNNNN D
    - CC: 2-letter country code (e.g., US, GB, DE)
    - NNNNNNNNN: 9-characteer national security identifier (often a CUSIP)
    - D: single check digit
    
    Algorithm:
    1. Convert letter to numbers: A=10, B=11, ..., Z=35
    2. Take first 11 characters, double every second digit from right
    3. Sum all digits (if doubling produces 2 digits, sum them separately)
    4. Check digit = (10 - (sum % 10)) % 10

    Example: US0378331005 (Apple Inc.)
    - US037833100: convert to 3028003728333100
    - Apply Luhn: check digit = 5 ✓

    Args:
        isin: 12-character ISIN string (already uppercase)

    Returns:
        True if check digit is valid, False otherwise

    Reference:
        ISO 6166 standard
    """


    if len(isin) != 12:
        return False
    
    #Step 1: Convert letters to numbers

    digits_str = ""
    for char in isin[:11]: #First 11 chars (exclude check digit)
        if char.isdigit():
            digits_str += char
        elif char.isalpha():
            digits_str += str(ord(char) - ord("A") + 10)
        else:
            return False #invalid char
    
    #Step 2: Apply Luhn algorithm
    #double every secound digit from the right

    total = 0 
    for i, digit_char in enumerate(reversed(digits_str)):
        digit = int(digit_char)
        if i % 2 == 1: #every second digit (0-indexed from right)
            digit *= 2
            if digit > 9:
                #Sum the two digits (e.g. 12 => 1+2=3)
                digit = digit // 10 + digit % 10
        total += digit

    #Step 3: Calculate check digit 
    calculated_check = (10 - (total % 10)) % 10
    expected_check = int(isin[11])

    return calculated_check == expected_check

def _validate_cusip_digit(cusip: str) -> bool:
    """
    Validate CUSIP check digit using weighted modulus algorithm.

    CUSIP format: NNNNNNNN D
    - NNNNNNNN: 8-character identifier (alphanumeric)
    - D: single check digit

    Algorithm:
    1. Convert letters to numbers: A=10, B=11, ..., Z=35
    2. Multiply each digit by weight (1 or 2, alternating)
    3. If result > 9, sum the digits
    4. Check digit = (10 -(sum % 10)) % 10

    Example: 037833100 (Apple CUSIP)

    Args:
        cusip: 9-character CUSIP string (already uppercase)

    Returns:
        True if check digit is valid, False otherwise

    Reference:
        CUSIP Global Services specification
    """
    if len(cusip) != 9:
        return False
    
    total = 0
    for i, char in enumerate(cusip[:8]): #First 8 characters
        if char.isdigit():
            value = int(char)
        elif char.alpha():
            # A=10, B=11, ..., Z=35
            value = ord(char) - ord("A") + 10
        elif char == "*":
            value = 36
        elif char == "@":
            value = 37
        elif char == "#":
            value = 38
        else:
            return False #Invalid character
    
        # Weight: positions 0,2,4,6 get weight 1; positions 1,3,5,7 get weight 2
        if i % 2 == 1:
            value *= 2

        # If value > 9, sum the digits
        if value > 9:
            value = value // 10 + value % 10

        total += value

    # Calculate check digit
    calculated_check = (10 - (total % 10)) % 10
    expected_check = int(cusip[8])

    return calculated_check == expected_check

# ========================
# Pydantic Model
# ========================

class Identifier(BaseModel):
    """
    Identifier represents an external security identifier with normalization and validation.

    Fields:
    - id_type: Type of identifier (CUSIP, ISIN, FIGI, TICKER, INTERNAL)
    - value: Raw user input (may contain spaces, lowercase, hyphens)
    - normalized_value: Cleaned value for storage/lookup (computed automatically)

    Normalization rules (applied automatically via field_validator):
    - CUSIP: uppercase, strip spaces/hyphens, must be 9 chars, alphanumeric
    - ISIN: uppercase, strip spaces/hyphens, must be 12 chars, validates check digit
    - FIGI: uppercase, strip spaces/hypens, must be 12 chars, starts with BBG
    - TICKER: uppercase, strip spaces, 1-10 chars
    - INTERNAL: uppercase, strip spaces (no other validation)
    """

    id_type: IdentifierType = Field(
        ...,
        description = "Type of identifier (CUSIP, ISIN, FIGI, TICKER, INTERNAL)"
    )
    
    value: str = Field(
         ..., 
         min_length=1,
         max_length=50,
         description = "Raw identifier value as provided by user (before normalization)",
    )
    
    normalized_value: str = Field(
        default = "",
        description = "Normalized identifier value (computed automatically, used for storage/lookup)",
    )

    @field_validator("value")
    @classmethod
    def trim_value(cls, v: str) -> str:
        """
        Trim whitespace from value before further processing.
        This runs BEFORE normalization to ensure consistent handling.
        """
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("iderntifier value cannot be empty or whitespace-only")
        return trimmed
    
    @model_validator(mode="after")
    def normalize_and_validate(self) -> Self:
        """
        Normalize value base on id_type and validate format/check digits.

        This runs AFTER all field validators, so we have access to both id_type and value.
        Sets normalized_value automatically.

        Raises:
            ValueError: If identifier fials format or check digit validation
        """
        id_type = self.id_type
        value = self.value.strip().upper() #Base normalization for all types

        if id_type == IdentifierType.CUSIP:
            # Remove spaces and hyphens
            normalized = value.replace(" ", "").replace("-", "")

            #Validate alphanumeric
            if len(normalized) != 9:
                raise ValueError(
                    f"CUSIP must be exactly 9 chatacter after normalization, got {len(normalized)}: {normalized}"
                )
            
            # Validate alphanumeric 
            if not normalized.isalnum():
                raise ValueError(
                    f"CUSPI must be alphanumeric, got: {normalized}"
                )

            #Validate check digit
            if not _validate_cusip_digit(normalized):
                raise ValueError(
                    f"CUSIP check digit validation failed for: {normalized}"
                )
            
            self.normalized_value = normalized
        
        elif id_type == IdentifierType.ISIN:
            # Remove spaces and hyphens
            normalized = value.replace(" ", "").replace("-", "")

            #Validate length
            if len(normalized) != 12:
                raise ValueError(
                    f"ISIN must be exactly 12 characters after normalization, got {len(normalized)}: {normalized}"
                )
            
            #Validate country code (first 2 chars must be letters)
            if not normalized[:2].isalpha():
                raise ValueError(
                    f"ISIN must start with 2-letter country code, got {normalized[:2]}"
                )
            
            # Validate check digit
            if not _validate_isin_check_digit(normalized):
                raise ValueError(
                    f"ISIN check digit validation failed for: {normalized}"
                )
            
            self.normalized_value = normalized

        elif id_type == IdentifierType.FIGI:
            # Remove spaces and hyphens
            normalized = value.replace(" ", "").replace("-", "")

            #Validate length
            if len(normalized) != 12:
                raise ValueError(
                    f"FIGI must be exactly 12 characters after normalization, got {len(normalized)}: {normalized}"
                )
            
            #Validate prefix (Blooberg FIGIs start with BBG)
            if not normalized.startswith("BBG"):
                raise ValueError(
                    f"FIGI must start with 'BBG', got: {normalized[:3]}"
                )
            
            # Validate alphanumeric
            if not normalized.isalnum():
                raise ValueError(
                    f"FIGI must be alphanumeric, got: {normalized}"
                )
            
            self.normalized_value = normalized

        elif id_type == IdentifierType.TICKER:
            #Remove spaces only
            normalized = value.replace(" ", "")

            #Validate length
            if not (1 <= len(normalized) <= 10):
                raise ValueError(
                    f"TICKER must be 1-10 characters, got {len(normalized)}: {normalized}"
                )
            
            #Validate alphanumeric + limited special chars (., -, ^)
            allowed_chars = set("ABCDEFGHIJKLMNOPQRSTUVWYXZ.-^")
            if not all(c in allowed_chars for c in normalized):
                raise ValueError(
                    f"TICKER contains invalid characters: {normalized}"
                )
            
            self.normalized_value = normalized

        elif id_type == IdentifierType.INTERNAL:
            # Minimal normlaization for internal IDs (preserve flexibility)
            normalized = value.replace(" ", "")

            if not normalized:
                raise ValueError("INTERNAL identifier cannot be empty after normalization")
            
            self.normalized_value = normalized

        else:
            raise ValueError(f"Unknown identifier typeL {id_type}")
        
        return self
    
    def __str__(self) -> str:
        """Human-readable string representation."""
        return f"{self.id_type}:{self.normalized_value}"
    
    def __repr__(self) -> str:
        """Debug representation."""
        return f"Identifier(id_type={self.id_type!r}, value={self.value!r}, normalized_value={self.normalized_value!r})"