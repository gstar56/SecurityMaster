"""
Tests for identifier normalization and resolution.

Test Coverage:
1. Unit Tests: Identifier normalization and validation (no database)
2. Integration tests: Resolver function with DuckDB (requires database)
"""
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.domain.identifiers import Identifier, IdentifierType
from app.repo.identifiers_repo import (
    create_identifier_mapping,
    resolve_identifier,
    get_identifiers_for_security,
    init_identifiers_db,
)

# ============================================================================
# UNIT TESTS: Normalization (no database required)
# ============================================================================

class TestIdentifierNormalization:
    """Test identifier normalization rules for each type."""

    def test_cusip_normalization_uppercase(self):
        """CUSIP should be normalized to uppercase."""
        # CUSIP can contain letters in positions 1-8
        identifier = Identifier(id_type=IdentifierType.CUSIP, value="g0129k104")  # lowercase letters
        assert identifier.normalized_value == "G0129K104"
        
        identifier2 = Identifier(id_type=IdentifierType.CUSIP, value="38259P508")  # mixed case
        assert identifier2.normalized_value == "38259P508"

    def test_cusip_removes_spaces_and_hyphens(self):
        """CUSIP should remove spaces and hyphens"""
        identifier = Identifier(id_type=IdentifierType.CUSIP, value="037-833-100")
        assert identifier.normalized_value == "037833100"

        identifier2 = Identifier(id_type=IdentifierType.CUSIP, value="037 833 100")
        assert identifier2.normalized_value == "037833100"

    def test_cusip_check_digit_validation_valid(self):
        """Valid CUSIP check digit should pass."""
        # Apple CUSIP: 037833100 (last digit '0' is the check digit)
        identifier = Identifier(id_type=IdentifierType.CUSIP, value="037833100")
        assert identifier.normalized_value == "037833100"
        # No exception should be raised

    def test_cusip_check_digit_validation_invalid(self):
        """Invalid CUSIP check digit should fail."""
        with pytest.raises(ValidationError, match="check digit validation failed"):
            Identifier(id_type=IdentifierType.CUSIP, value="037833109")  # Wrong check digit

    def test_cusip_length_validation(self):
        """CUSIP must be exactly 9 characters."""
        with pytest.raises(ValidationError, match="must be exactly 9 characters"):
            Identifier(id_type=IdentifierType.CUSIP, value="12345")  # Too short
        
        with pytest.raises(ValidationError, match="must be exactly 9 characters"):
            Identifier(id_type=IdentifierType.CUSIP, value="1234567890")  # Too long

    def test_isin_normalization_uppercase(self):
        """ISIN should be normalized to uppercase."""
        identifier = Identifier(id_type=IdentifierType.ISIN, value="us0378331005")
        assert identifier.normalized_value == "US0378331005"
        
        identifier2 = Identifier(id_type=IdentifierType.ISIN, value="gb0002374006")  # lowercase
        assert identifier2.normalized_value == "GB0002374006"

    def test_isin_removes_spaces_and_hyphens(self):
        """ISIN should remove spaces and hyphens."""
        identifier = Identifier(id_type=IdentifierType.ISIN, value="US 0378331005")
        assert identifier.normalized_value == "US0378331005"
        
        identifier2 = Identifier(id_type=IdentifierType.ISIN, value="US-0378331005")
        assert identifier2.normalized_value == "US0378331005"

    def test_isin_check_digit_validation_valid(self):
        """Valid ISIN check digit should pass."""
        # Apple ISIN: US0378331005 (last digit '5' is the check digit)
        identifier = Identifier(id_type=IdentifierType.ISIN, value="US0378331005")
        assert identifier.normalized_value == "US0378331005"
        # No exception should be raised

    def test_isin_check_digit_validation_invalid(self):
        """Invalid ISIN check digit should fail."""
        with pytest.raises(ValidationError, match="ISIN check digit validation failed"):
            Identifier(id_type=IdentifierType.ISIN, value="US0378331009")  # Wrong check digit (should be 5, not 9)

    def test_isin_country_code_validation(self):
        """ISIN must start with 2-letter country code."""
        with pytest.raises(ValidationError, match="must start with 2-letter country code"):
            Identifier(id_type=IdentifierType.ISIN, value="990378331005")  # Numbers instead of letters

    def test_isin_length_validation(self):
        """ISIN must be exactly 12 characters."""
        with pytest.raises(ValidationError, match="must be exactly 12 characters"):
            Identifier(id_type=IdentifierType.ISIN, value="US037833100")  # Too short (11 chars)
        
        with pytest.raises(ValidationError, match="must be exactly 12 characters"):
            Identifier(id_type=IdentifierType.ISIN, value="US03783310056")  # Too long (13 chars)

    def test_figi_normalization(self):
        """FIGI should be normalized to uppercase and validate prefix."""
        identifier = Identifier(id_type=IdentifierType.FIGI, value="bbg000b9xry4")
        assert identifier.normalized_value == "BBG000B9XRY4"
        
        identifier2 = Identifier(id_type=IdentifierType.FIGI, value="BbG000B9xRy4")  # mixed case
        assert identifier2.normalized_value == "BBG000B9XRY4"

    def test_figi_prefix_validation(self):
        """FIGI must start with 'BBG'."""
        with pytest.raises(ValidationError, match="must start with 'BBG'"):
            Identifier(id_type=IdentifierType.FIGI, value="XYZ000B9XRY4")

    def test_figi_length_validation(self):
        """FIGI must be exactly 12 characters."""
        with pytest.raises(ValidationError, match="must be exactly 12 characters"):
            Identifier(id_type=IdentifierType.FIGI, value="BBG000B9X")  # Too short

    def test_ticker_normalization(self):
        """TICKER should be normalized to uppercase."""
        identifier = Identifier(id_type=IdentifierType.TICKER, value="aapl")
        assert identifier.normalized_value == "AAPL"
        
        identifier2 = Identifier(id_type=IdentifierType.TICKER, value=" aapl ")
        assert identifier2.normalized_value == "AAPL"  # Also strips whitespace

    def test_ticker_with_special_chars(self):
        """TICKER can contain dots, hyphens, carets."""
        identifier = Identifier(id_type=IdentifierType.TICKER, value="BRK.A")
        assert identifier.normalized_value == "BRK.A"
        
        identifier2 = Identifier(id_type=IdentifierType.TICKER, value="BRK-A")
        assert identifier2.normalized_value == "BRK-A"
        
        identifier3 = Identifier(id_type=IdentifierType.TICKER, value="VIX^")
        assert identifier3.normalized_value == "VIX^"

    def test_ticker_length_validation(self):
        """TICKER must be 1-10 characters."""
        with pytest.raises(ValidationError, match="must be 1-10 characters"):
            Identifier(id_type=IdentifierType.TICKER, value="VERYLONGTICKER123")  # 17 chars
        
        with pytest.raises(ValidationError, match="must be 1-10 characters"):
            Identifier(id_type=IdentifierType.TICKER, value="")  # 0 chars

    def test_internal_minimal_normalization(self):
        """INTERNAL identifiers have minimal validation."""
        identifier = Identifier(id_type=IdentifierType.INTERNAL, value="custom-id-12345")
        assert identifier.normalized_value == "CUSTOM-ID-12345"
        
        # Should allow wider variety of formats
        identifier2 = Identifier(id_type=IdentifierType.INTERNAL, value="abc_def_123")
        assert identifier2.normalized_value == "ABC_DEF_123"

    def test_empty_value_rejected(self):
        """Empty identifier value should be rejected."""
        with pytest.raises(ValidationError, match="cannot be empty"):
            Identifier(id_type=IdentifierType.TICKER, value="   ")  # Only whitespace
        
        with pytest.raises(ValidationError, match="cannot be empty"):
            Identifier(id_type=IdentifierType.CUSIP, value="")  # Completely empty


# ============================================================================
# INTEGRATION TESTS: Resolver (requires database)
# ============================================================================

@pytest.fixture
def test_db(tmp_path: Path):
    """
    Create a temporary test database.
    This fixture ensures tests are isolated and don't affect production data.
    """
    #Use a temp db file
    import app.repo.identifiers_repo as repo_module
    original_db = repo_module.DB_PATH
    test_db_path = tmp_path / "test_identifiers.duckdb"
    repo_module.DB_PATH = test_db_path

    #Initializes the db
    init_identifiers_db()

    yield test_db_path

    #Restore original db path
    repo_module.DB_PATH = original_db

class TestIdentifierResolver:
    """Test identifier resolution with temporal as-of logic."""

    def test_resolve_valid_identifier(self, test_db):
        """Resolver should find a valid identifier."""
        #Setup: Create a security identifier mapping
        security_id = "test-security-123"
        identifier = Identifier(id_type=IdentifierType.ISIN, value="US0378331005")

        create_identifier_mapping(
            security_id=security_id,
            identifier=identifier,
            source='manual',
            valid_from=date(2024, 1, 1),
            valid_to=None, #Active indefinitely
        )

        #Test: Resolve the identifer
        result = resolve_identifier(
            id_type=IdentifierType.ISIN,
            id_value="US0378331005",
            as_of_date=date(2025, 1, 15),
        )

        assert result == security_id

    def test_resolve_identifier_with_different_format(self, test_db):
        """Resolver should normalize input before lookup."""
        security_id = "test-security-456"
        identifier = Identifier(id_type=IdentifierType.ISIN, value="US0378331005")

        create_identifier_mapping(
            security_id=security_id,
            identifier=identifier,
            source="manual",
            valid_from=date(2024, 1, 1),
            valid_to=None,
        )

        # Test: Resolve with spaces and lowercase (should normalize to US0378331005)
        result = resolve_identifier(
            id_type=IdentifierType.ISIN,
            id_value="us 0378331005",  # Lowercase with space
            as_of_date=date(2025, 1, 15),
        )

        assert result == security_id
        
        # Test: Resolve with hyphens
        result2 = resolve_identifier(
            id_type=IdentifierType.ISIN,
            id_value="US-0378331005",  # With hyphen
            as_of_date=date(2025, 1, 15),
        )
        
        assert result2 == security_id

    def test_resolve_expired_identifier(self, test_db):
        """Resolver should return None for expired identifiers."""
        security_id = "test-security-789"
        identifier = Identifier(id_type=IdentifierType.TICKER, value="FB")

        # Meta changed ticker from FB to META on 2022-06-09
        create_identifier_mapping(
            security_id=security_id,
            identifier=identifier,
            source="manual",
            valid_from=date(2012, 5, 18),
            valid_to=date(2022, 6, 9),  # Expired (exclusive end date)
        )

        # Test: Try to resolve after expiration
        result = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value="FB",
            as_of_date=date(2023, 1, 1),  # Well after valid_to
        )

        assert result is None
        
        # Test: Resolve on the exact expiration date (should also be None if valid_to is exclusive)
        result_exact = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value="FB",
            as_of_date=date(2022, 6, 9),  # Exact expiration date
        )
        
        assert result_exact is None

    def test_resolve_future_identifier(self, test_db):
        """Resolver should return None for identifiers not yet valid."""
        security_id = "test-security-future"
        identifier = Identifier(id_type=IdentifierType.TICKER, value="FUTURE")

        create_identifier_mapping(
            security_id=security_id,
            identifier=identifier,
            source="manual",
            valid_from=date(2026, 1, 1),  # Future start date
            valid_to=None,
        )

        # Test: Try to resolve before valid_from
        result = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value="FUTURE",
            as_of_date=date(2025, 12, 31),  # One day before valid_from
        )

        assert result is None
        
        # Test: Resolve on the exact start date (should succeed if valid_from is inclusive)
        result_exact = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value="FUTURE",
            as_of_date=date(2026, 1, 1),  # Exact start date
        )
        
        assert result_exact == security_id

    def test_resolve_unknown_identifier(self, test_db):
        """Resolver should return None for unknown identifiers."""
        result = resolve_identifier(
            id_type=IdentifierType.ISIN,
            id_value="UNKNOWN999999",  # Not a valid ISIN format, but should handle gracefully
            as_of_date=date(2025, 1, 15),
        )

        assert result is None
        
        # Test: Valid format but not in database
        result2 = resolve_identifier(
            id_type=IdentifierType.ISIN,
            id_value="GB0002374006",  # Valid ISIN format but not in DB
            as_of_date=date(2025, 1, 15),
        )
        
        assert result2 is None

    def test_get_all_identifiers_for_security(self, test_db):
        """Should retrieve all identifiers for a security."""
        security_id = "test-security-multi"

        # Create multiple identifiers for the same security
        isin = Identifier(id_type=IdentifierType.ISIN, value="US0378331005")
        cusip = Identifier(id_type=IdentifierType.CUSIP, value="037833100")
        ticker = Identifier(id_type=IdentifierType.TICKER, value="AAPL")

        create_identifier_mapping(
            security_id=security_id,
            identifier=isin,
            source="manual",
            valid_from=date(2024, 1, 1),
            valid_to=None,
        )

        create_identifier_mapping(
            security_id=security_id,
            identifier=cusip,
            source="manual",
            valid_from=date(2024, 1, 1),
            valid_to=None,
        )

        create_identifier_mapping(
            security_id=security_id,
            identifier=ticker,
            source="manual",
            valid_from=date(2024, 1, 1),
            valid_to=None,
        )

        # Test: Retrieve all identifiers
        results = get_identifiers_for_security(security_id, as_of_date=date(2025, 1, 15))

        assert len(results) == 3
        id_types = {r.id_type for r in results}
        assert id_types == {IdentifierType.ISIN, IdentifierType.CUSIP, IdentifierType.TICKER}
        
        # Verify actual values
        id_values = {(r.id_type, r.normalized_value) for r in results}
        assert id_values == {
            (IdentifierType.ISIN, "US0378331005"),
            (IdentifierType.CUSIP, "037833100"),
            (IdentifierType.TICKER, "AAPL"),
        }

    def test_get_identifiers_respects_temporal_validity(self, test_db):
        """get_identifiers_for_security should only return identifiers valid on as_of_date."""
        security_id = "test-security-temporal"

        # Old ticker (expired)
        old_ticker = Identifier(id_type=IdentifierType.TICKER, value="OLD")
        create_identifier_mapping(
            security_id=security_id,
            identifier=old_ticker,
            source="manual",
            valid_from=date(2020, 1, 1),
            valid_to=date(2023, 1, 1),
        )

        # Current ticker
        new_ticker = Identifier(id_type=IdentifierType.TICKER, value="NEW")
        create_identifier_mapping(
            security_id=security_id,
            identifier=new_ticker,
            source="manual",
            valid_from=date(2023, 1, 1),
            valid_to=None,
        )

        # ISIN (always valid)
        isin = Identifier(id_type=IdentifierType.ISIN, value="US0378331005")
        create_identifier_mapping(
            security_id=security_id,
            identifier=isin,
            source="manual",
            valid_from=date(2020, 1, 1),
            valid_to=None,
        )

        # Test: Query as of 2025 should only return NEW ticker and ISIN
        results = get_identifiers_for_security(security_id, as_of_date=date(2025, 1, 1))
        
        assert len(results) == 2
        id_values = {r.normalized_value for r in results}
        assert id_values == {"NEW", "US0378331005"}

    def test_temporal_ticker_change(self, test_db):
        """Test temporal resolution for ticker changes."""
        security_id = "meta-security"

        # Facebook → Meta ticker change on 2022-06-09
        fb_ticker = Identifier(id_type=IdentifierType.TICKER, value="FB")
        meta_ticker = Identifier(id_type=IdentifierType.TICKER, value="META")

        create_identifier_mapping(
            security_id=security_id,
            identifier=fb_ticker,
            source="manual",
            valid_from=date(2012, 5, 18),
            valid_to=date(2022, 6, 9),  # Exclusive end
        )

        create_identifier_mapping(
            security_id=security_id,
            identifier=meta_ticker,
            source="manual",
            valid_from=date(2022, 6, 9),  # Inclusive start
            valid_to=None,
        )

        # Test: Resolve before change (last day FB was valid)
        result_before = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value="FB",
            as_of_date=date(2022, 6, 8),
        )
        assert result_before == security_id

        # Test: Resolve on transition date (FB should be expired, META should be valid)
        result_transition_fb = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value="FB",
            as_of_date=date(2022, 6, 9),
        )
        assert result_transition_fb is None  # FB expired
        
        result_transition_meta = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value="META",
            as_of_date=date(2022, 6, 9),
        )
        assert result_transition_meta == security_id  # META now valid

        # Test: Resolve after change (FB is no longer valid)
        result_after = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value="FB",
            as_of_date=date(2022, 6, 10),
        )
        assert result_after is None

        # Test: New ticker is valid after change
        result_meta = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value="META",
            as_of_date=date(2022, 6, 10),
        )
        assert result_meta == security_id

    def test_same_identifier_different_securities_different_periods(self, test_db):
        """Test that same identifier can map to different securities in non-overlapping periods."""
        # Ticker "X" was Twitter, then became X (same company but could model as different)
        # Or ticker reuse scenario: Company A delists, years later Company B uses same ticker
        
        ticker = "REUSED"
        old_security_id = "old-company"
        new_security_id = "new-company"
        
        old_ticker = Identifier(id_type=IdentifierType.TICKER, value=ticker)
        create_identifier_mapping(
            security_id=old_security_id,
            identifier=old_ticker,
            source="manual",
            valid_from=date(2010, 1, 1),
            valid_to=date(2020, 12, 31),
        )
        
        new_ticker = Identifier(id_type=IdentifierType.TICKER, value=ticker)
        create_identifier_mapping(
            security_id=new_security_id,
            identifier=new_ticker,
            source="manual",
            valid_from=date(2023, 1, 1),
            valid_to=None,
        )
        
        # Test: Same ticker resolves to different securities based on date
        result_old = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value=ticker,
            as_of_date=date(2015, 6, 1),
        )
        assert result_old == old_security_id
        
        result_new = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value=ticker,
            as_of_date=date(2024, 1, 1),
        )
        assert result_new == new_security_id
        
        # Test: Gap period returns None
        result_gap = resolve_identifier(
            id_type=IdentifierType.TICKER,
            id_value=ticker,
            as_of_date=date(2021, 6, 1),
        )
        assert result_gap is None