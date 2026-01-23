import json
from pathlib import Path
from typing import Any

from app.schemas.security import CryptoSecurity, EquitySecurity, EtfSecurity, BondSecurity, OptionSecurity

MODEL_BY_TYPE = {
    "equity": EquitySecurity,
    "etf": EtfSecurity,
    "crypto": CryptoSecurity,
    "bond": BondSecurity,
    "option": OptionSecurity,
}

def main() -> None:
    path = Path("examples/security_payloads.json")
    items: list[dict[str, Any]] = json.loads(path.read_text(encoding='utf-8'))

    accepted = 0
    rejected = 0
    
    for idx, raw in enumerate(items, start=1):
        sec_type = raw.get("security_type")
        model_cls = MODEL_BY_TYPE.get(sec_type)

        print(f"\n#{idx} security_type={sec_type}")
        print(f"raw={raw}")

        if model_cls is None:
            rejected += 1
            print("rejected: unknown security_type")
            continue

        try:
            obj = model_cls.model_validate(raw)
            dumped = obj.model_dump()
            accepted +=1
            print("accepted:")
            print(dumped)
        except Exception as e:
            rejected += 1
            print("rejected:")
            print(str(e))
    
    print("\n--- summary ---")
    print(f"Accepted: {accepted}")
    print(f"Rejected: {rejected}")

if __name__ == "__main__":
    main()
    