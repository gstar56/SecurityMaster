import pytest

from app.schemas.security import BondSecurity, OptionSecurity


def test_bond_valid_future_maturity():
    obj = BondSecurity(
        security_type="bond",
        symbol="UST10Y",
        issuer="US Treasury",
        coupon_rate=4.5,
        maturity_date="2035-01-01",
        face_value=1000,
    )
    assert obj.issuer == "US Treasury"


def test_bond_rejects_past_maturity():
    with pytest.raises(Exception):
        BondSecurity(
            security_type="bond",
            symbol="BAD",
            issuer="Issuer",
            coupon_rate=5.0,
            maturity_date="2020-01-01",
            face_value=1000,
        )


def test_option_valid_call():
    obj = OptionSecurity(
        security_type="option",
        symbol="AAPL_2030C150",
        underlying_symbol="aapl",
        strike=150,
        expiration="2030-01-01",
        option_type="CALL",
    )
    assert obj.underlying_symbol == "AAPL"


def test_option_rejects_past_expiration():
    with pytest.raises(Exception):
        OptionSecurity(
            security_type="option",
            symbol="AAPL_BAD",
            underlying_symbol="AAPL",
            strike=150,
            expiration="2020-01-01",
            option_type="PUT",
        )
