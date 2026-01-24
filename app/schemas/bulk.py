from __future__ import annotations
from typing import Any
from pydantic import BaseModel, Field, ConfigDict
from app.schemas.api import SecurityResponse

class BulkSecurityCreateRequest(BaseModel):
    """
    Request contract for bulk create.
    """
    model_config = ConfigDict(extra="forbid") #rejects unknown top-level fields (prevents typos like itemz)
    items: list[dict[str, Any]] = Field(
        ...,
        description="List of raw security objects.",
        min_length=1,
    )

class RejectedRow(BaseModel):
    """
    A single rejected row plus why it was rejected.
    """
    index: int = Field(..., description="0-based index of the item in the request list.")
    row: dict[str, Any] = Field(..., description="The raw security object that we attempted to validate.")
    errors: list[dict[str, Any]] = Field(
        ...,
        description="List of validation errors for this row.",
        min_length=1,
    )


class BulkSecurityCreateResponse(BaseModel):
    """
    Response contract for bulk create. 
    """
    model_config = ConfigDict(extra="forbid") 
    accepted: list[SecurityResponse] = Field(default_factory=list) 
    rejected_with_reasons: list[RejectedRow] = Field(default_factory=list)

    accepted_count: int = 0
    rejected_count: int = 0
