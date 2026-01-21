from __future__ import annotations

from fastapi import FastAPI, HTTPException
from datetime import datetime, timezone

from app.schemas.api import SecurityCreate, SecurityResponse, HealthResponse
from app.storage import create_security, get_security

app = FastAPI(title="SecurityMaster API", version="0.1.0")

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