"""
API schemas for identifier resolution endpoints.

This module defines the request/response contracts for:
- Creating/linking indentifiers to securities
- Resolving identifiers to security_id (as-of queries)
- Retrieving all identifiers for a security
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field
from app.domain.identifiers import IdentifierType

# =====================================
# REQUEST MODELS (what client sends)
# =====================================

class IdentifierCreate(BaseModel):
    """
    Request to link an identifier to a security.

    Usage:
        POST /securities/{security_id}/identifiers
        {
            "id_type": "ISIN",
            "id_value": "US0378331005",
            "source": "manual",
            "valid_from": "2024-01-01"
        }
    """

    model_config = ConfigDict(extra="forbid")

    id_type: IdentifierType = Field(
        ...,
        description="Type of identifier (CUSIP, ISIN, FIGI, TICKER, INTERNAL)"
    )

    id_value: str = Field(
        default = "manual",
        max_length=100,
        description="Source of this identifier mapping"
    )

    source: str = Field(
        default="manual",
        max_length=100,
        description="Source of this identifier value (will be normalized automatiacally)",
    )

    valid_from: date = Field(
        ...,
        description="Date from which this identifier is valid (inclusive).",
    )

    valid_to: Optional[date] = Field(
        ...,
        description="Date until which this identifier is valid (exclusive). NULL = active indefinitely"
    )

class ResolverRequest(BaseModel):
    """
    Request to resolve an indentifier to a security_id.

    Usage:
        POST /identifiers/resolve
        {
            "id_type": "ISIN",
            "id_value": "US0378331005",
            "as_of_date": "2025-01-15"
        }   
    """
    model_config = ConfigDict(extra="forbid")

    id_type: IdentifierType = Field(
        ...,
        description="Type of identifier to resolve"
    )

    id_value: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Resolve the identifier as of this date (for temportal lookups)",
    )

# =============================
# RESPONSE MODELS
# =============================

class IdentifierResponse(BaseModel):
    """
    Response model for a single identifier mapping.

    Returned when creating/retrieving identifiers.
    """

    model_config = ConfigDict(extra="forbid")

    id: int = Field(
        ...,
        description="Internal database ID for this identifier mapping",
    )

    security_id: str = Field(
        ...,
        description="Security this identifier maps to"
    )

    id_type: IdentifierType = Field(
        ...,
        description="Type of identifier"
    )

    id_value_normalized: str = Field(
        ...,
        description="Normalized identifier value (canonical form)",
    )

    source: str = Field(
        ...,
        description="Valid from date (inclusive)"
    )

    valid_from: date = Field(
        ...,
        description="Valid from date (inclusive)"
    )

    valid_to: Optional[date] = Field(
        ...,
        description="Valid to date (exclusive), NULL = active indefinitely"
    )

    created_at_utc: datetime = Field(
        ...,
        description="When this mapping was created",
    )

class ResolverResponse(BaseModel):
    """
    Response model for identifier resolution.

    Returns security_id if found, else null.
    """

    model_config = ConfigDict(extra="forbid")

    security_id: Optional[str] = Field(
        ...,
        description="Security ID if identifier was found, null otherwise",
    )

    id_type: IdentifierType = Field(
        ...,
        description="Type of identifier that was queried"
    )

    id_value_normalized: str = Field(
        ...,
        description="Normalized identifier value that was queried",
    )

    as_of_date: date = Field(
        ...,
        description="Date used for temporal lookup"
    )

    found: bool = Field(
        ...,
        description="True if identifier was found, False otherwise"
    )

class SecurityIdentifyResponse(BaseModel):
    """
    Response model for retriving all identifiers for a security.

    Usage:
        GET /securities/{security_id}/identifiers
    """

    model_config = ConfigDict(extra="forbid")

    security_id: str = Field(
        ...,
        description = "Security these identifiers belong to"
    )

    identifiers: list[IdentifierResponse] = Field(
        default_factory=list,
        description="List of all identifier mappings for this security"
    )

    total_count: int = Field(
        ...,
        description="Total number of identifiers for this security"
    )

