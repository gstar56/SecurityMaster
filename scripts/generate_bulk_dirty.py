import json
import random
from pathlib import Path

SEC_TYPES = ["equity", "etf", "crypto", "bond", "option"]

def main() -> None:
    rows = []

    for i in range(50):
        t = random.choice(SEC_TYPES)

        # Intentionally dirty: casing + whitespace + missing fields
        base = {
            "security_type": f"  {t.upper() if i % 3 == 0 else t}  ",
            "symbol": f"  {'aapl' if i % 5 == 0 else 'SPY'}  " if t in ["equity", "etf"] else "  btc-usd  ",
            "currency": " usd " if i % 4 == 0 else None,
            "name": "  Example Name  " if i % 7 == 0 else None,
        }

        if t == "crypto":
            base["quote_currency"] = " usd " if i % 2 == 0 else "eur"  # some will mismatch BTC-USD
        elif t == "bond":
            base["issuer"] = "  US Treasury " if i % 2 == 0 else ""
            base["coupon_rate"] = 4.5 if i % 3 else -1  # some invalid
            base["maturity_date"] = "2035-01-01" if i % 4 else "2020-01-01"  # some past
            base["face_value"] = "1000" if i % 2 else None
        elif t == "option":
            base["underlying_symbol"] = " aapl " if i % 2 == 0 else ""
            base["strike"] = 150 if i % 3 else -10
            base["expiration"] = "2030-01-01" if i % 4 else "2020-01-01"
            base["option_type"] = " call " if i % 2 == 0 else "PUT"
        elif t in ["equity", "etf"]:
            base["exchange"] = " nasdaq " if i % 2 == 0 else None
            if t == "etf":
                base["fund_family"] = " vanguard " if i % 3 == 0 else None

        rows.append(base)

    out = {"items": rows}
    Path("examples").mkdir(exist_ok=True)
    Path("examples/bulk_dirty.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Wrote examples/bulk_dirty.json with 50 dirty rows.")

if __name__ == "__main__":
    main()
