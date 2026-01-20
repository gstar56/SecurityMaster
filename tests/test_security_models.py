import pytest

from app.schemas.security import CryptoSecurity, EquitySecurity, EtfSecurity


def test_equity_symbol_is_normalized_to_uppercase():
    obj = EquitySecurity(security_type="equity", symbol=" aapl ")
    assert obj.symbol == "AAPL"


def test_currency_must_be_three_letters():
    with pytest.raises(Exception):
        EquitySecurity(security_type="equity", symbol="AAPL", currency="US")


def test_etf_rejects_pair_like_symbols():
    with pytest.raises(Exception):
        EtfSecurity(security_type="etf", symbol="BTC-USD")


def test_crypto_pair_quote_must_match_quote_currency():
    with pytest.raises(Exception):
        CryptoSecurity(security_type="crypto", symbol="ETH-USD", quote_currency="EUR")


def test_crypto_pair_accepts_matching_quote_currency():
    obj = CryptoSecurity(security_type="crypto", symbol="BTC-USD", quote_currency="USD")
    assert obj.symbol == "BTC-USD"
    assert obj.quote_currency == "USD"