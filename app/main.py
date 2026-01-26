from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query
from datetime import datetime, timezone

from app.schemas.bulk import BulkSecurityCreateRequest, BulkSecurityCreateResponse
from app.services.bulk_ingest import bulk_create_securities
from app.schemas.api import SecurityCreate, SecurityResponse, HealthResponse
from app.storage import create_security, get_security
from app.repo.duckdb_repo import SearchFilters, search_securities
from domain.sorting import SortSpec
from app.services.search_sort import apply_sort


app = FastAPI(title="SecurityMaster API", version="0.1.0")

@app.get("/securities/search", response_model=list[SecurityResponse])
def securities_search(
    security_type: str | None = Query(None),
    symbol: str | None = Query(None),
    name_contains: str | None = Query(None),
    sort: str | None = Query(None, description="e.g. security_type,-symbol"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0_,)
) -> list[SecurityResponse]:
    allowed = ["security_type", "name", "currency", "symbol"]
    spec = SortSpec.parse(sort, allowed=allowed)

    filters = SearchFilters(
        security_type=security_type,
        symbol=symbol.strip().upper() if symbol else None,
        name_contains=name_contains,
        limit=limit,
        offset=offset,
    )

    results = search_securities(filters)
    return apply_sort(results, spec)

@app.get("/securities", response_model=list[SecurityResponse])
def search(
    security_type: str | None = Query(None),
    symbol: str | None = Query(None),
    name_contains: str | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> list[SecurityResponse]:
    """
    Search for securities with optional filters.
    """
    filters = SearchFilters(
        security_type=security_type,
        symbol=symbol,
        name_contains=name_contains,
        limit=limit,
        offset=offset
    )
    return search_securities(filters)  # type: ignore

@app.post("/securities/bulk", response_model=BulkSecurityCreateResponse)
def bulk_post_securities(req: BulkSecurityCreateRequest) -> BulkSecurityCreateResponse:
    return bulk_create_securities(req.items)

@app.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """
    Health check endpoint.
    """
    return HealthResponse(
        status="ok",
        timestamp_utc=datetime.now(timezone.utc)
    )

@app.post("/securities", response_model=SecurityResponse)
def create_security_endpoint(payload: SecurityCreate) -> SecurityResponse:
    """
    Create a new security.
    """
    return create_security(payload)
    
@app.get("/securities/{security_id}", response_model=SecurityResponse)
def get_security_endpoint(security_id: str) -> SecurityResponse:
    """
    Retrieve a security by its ID.
    """
    result = get_security(security_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Security not found")
    return result