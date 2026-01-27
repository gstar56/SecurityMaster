from __future__ import annotations
from typing import Any
import pandas as pd
from pydantic import TypeAdapter, ValidationError

from app.schemas.api import SecurityResponse, SecurityCreate
from app.schemas.bulk import BulkSecurityCreateResponse, RejectedRow
from app.storage import create_security

#TypeAdapter is how Pydantic v2 validates "Annotated Union" types like SecurityCreate
SECURITY_CREATE_ADAPTER = TypeAdapter(SecurityCreate)

 #Allowed keys per type (prevents extra keys breaking validation, and keeps rows neat)
COMMON_KEYS = {"security_type", "symbol", "name", "currency"}
ALLOWED_KEYS_BY_TYPE: dict[str, set[str]] = {
    "equity": COMMON_KEYS | {"exchange"},
    "etf": COMMON_KEYS | {"exchange", "fund_family"},
    "crypto": COMMON_KEYS | {"quote_currency"},
    "bond": COMMON_KEYS | {"maturity_date", "coupon_rate", "issuer", "face_value"},
    "option": COMMON_KEYS | {"underlying_symbol", "expiration", "strike", "option_type"},
}

def _ensure_column(df: pd.DataFrame, column: str) -> None:
    """
    If a column doesn't exist, add it as all-missing.
    """
    if column not in df.columns:
        df[column] = pd.NA

def _clean_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Pandas cleaning patterns:
    - trim strings
    - uppercase symbols/currency-like fields
    - parse dates (maturity_date/expiration)
    - parse numbers (coupon_rate/face_value/strike)
    - fill common defaults where helpful
    """

    for col in [
        "security_type",
        "symbol",
        "name",
        "currency",
        "exchange",
        "fund_family",
        "quote_currency",
        "issuer",
        "coupon_rate",
        "maturity_date",
        "face_value",
        "underlying_symbol",
        "strike",
        "expiration",
        "option_type"
    ]:
        _ensure_column(df, col)

    # security_type: trim + lowercase so it matches your union discriminator values
    df["security_type"] = df["security_type"].astype("string").str.strip().str.lower()

    # symbol + underlying_symbol: trim + uppercase
    df["symbol"] = df["symbol"].astype("string").str.strip().str.upper()
    df["underlying_symbol"] = df["underlying_symbol"].astype("string").str.strip().str.upper()

    # currency fields: trim + uppercase
    df["currency"] = df["currency"].astype("string").str.strip().str.upper()
    df["quote_currency"] = df["quote_currency"].astype("string").str.strip().str.upper()

    # option_type: trim + uppercase (CALL/PUT)
    df["option_type"] = df["option_type"].astype("string").str.strip().str.upper()

    # name-like fields: trim only (no uppercase, names are human readable)
    df["name"] = df["name"].astype("string").str.strip()
    df["exchange"] = df["exchange"].astype("string").str.strip()
    df["fund_family"] = df["fund_family"].astype("string").str.strip()
    df["issuer"] = df["issuer"].astype("string").str.strip()

    # parse dates: invalid parsing becomes NaT -> later treated as missing/invalid
    df["maturity_date"] = pd.to_datetime(df["maturity_date"], errors="coerce").dt.date
    df["expiration"] = pd.to_datetime(df["expiration"], errors="coerce").dt.date

    # parse numerics: invalid parsing becomes NaN
    df["coupon_rate"] = pd.to_numeric(df["coupon_rate"], errors="coerce")
    df["face_value"] = pd.to_numeric(df["face_value"], errors="coerce")
    df["strike"] = pd.to_numeric(df["strike"], errors="coerce")

    # fill defaults: currency default USD
    df["currency"] = df["currency"].fillna("USD")

    # optional defaults that are safe to set early
    df["quote_currency"] = df["quote_currency"].fillna("USD")
    df["face_value"] = df["face_value"].fillna(1000.0)

    return df



def _series_to_clean_dict(row: pd.Series) -> dict[str, Any]:
    """
    Convert a pandas row to a normal Python dict:
    - drop missing values (NA/NaN)
    - drop empty strings
    """
    out: dict[str, Any] = {}
    for key, value in row.items():
        if pd.isna(value):
            continue
        if isinstance(value, str):
            v2 = value.strip()
            if v2 == "":
                continue
            out[key] = v2
        else:
            out[key] = value
    return out

def _filter_allowed_keys(clean_row: dict[str, Any]) -> dict[str, Any]:
    """
    Convert a Pandas Series (row) to a cleaned dict, removing any keys not allowed for this security_type.
    """
    sec_type = str(clean_row.get("security_type", "")).strip().lower()
    allowed = ALLOWED_KEYS_BY_TYPE.get(sec_type, COMMON_KEYS)
    return {k: v for k, v in clean_row.items() if k in allowed}

def bulk_create_securities(items: list[dict[str, Any]]) -> BulkSecurityCreateResponse:
    """
    Bulk create securities from raw dicts.
    Returns accepted securities and rejected rows with reasons.
    """
    df = pd.DataFrame(items)
    df = _clean_df(df)

    accepted: list[SecurityResponse] = []
    rejected: list[RejectedRow] = []

    for idx, (_, row) in enumerate(df.iterrows()):
        clean_dict = _series_to_clean_dict(row)
        filtered = _filter_allowed_keys(clean_dict)

        try:
            payload = SECURITY_CREATE_ADAPTER.validate_python(filtered)
            created = create_security(payload)
            accepted.append(created)
        except ValidationError as e:
            rejected.append(
                RejectedRow(
                    index=idx,
                    row=filtered,
                    errors=e.errors(),
                )
            )
        except Exception as e:
            rejected.append(
                RejectedRow(
                    index=idx,
                    row=filtered,
                    errors=[{"type": "internal_error", "msg": str(e)}],
                )
            )
    return BulkSecurityCreateResponse(
        accepted=accepted,
        rejected_with_reasons=rejected,
        accepted_count=len(accepted),
        rejected_count=len(rejected),
    )
