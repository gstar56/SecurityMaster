from __future__ import annotations
from typing import Any, Callable
from app.schemas.api import SecurityResponse
from app.domain.sorting import SortSpec

def _get_field_value(item: SecurityResponse, field: str) -> Any:
    """
    Extract a comparable value from a SecurityResponse for sorting.
    """
    sec = item.security
    
    if field == "security_type":
        return sec.security_type
    if field == "symbol":
        return sec.symbol
    if field == "name":
        return sec.name or ""
    if field == "currency":
        return sec.currency
    
    #If you allow a field but didn't map it, treat as empty string
    return ""

def apply_sort(items: list[SecurityResponse], spec: SortSpec) -> list[SecurityResponse]:
    """
    Apply multi-field sorting.

    Python sorting is stable (keeps order for equal keys),
    so we sort starting from the last field back to the first.
    """

    out = list(items)

    for sort_field in reversed(spec.fields):
        out.sort(
            key=lambda x, f=sort_field.field: _get_field_value(x, f),
            reverse=sort_field.descending,
        )
    
    return out