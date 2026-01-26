from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True, order=True)
class SecurityId:
    """
    SecurityId is a normalized identifier wrapper.
    
    - frozen=True makes it immutable (safe to use as dict keys)
    - order=True generates ordering methods so it can be sorted.
    """

    value: str

    def __post_init__(self) -> None:
        """
        dataclasses call __post_init__ after __init__.

        Because frozen=True prevents normal assignment, we use object.__setattr__ to store the normalized value.
        """
        normalized = self._normalize(self.value)
        object.__setattr__(self, "value", normalized)

    @staticmethod
    def _normalize(raw: str) -> str:
        """
        Normalize identifier:
        - strip whitespace
        - uppercase
        """
        return raw.strip().upper()
    
    def __repr__(self) -> str:
        """
        Human-friendly debug representation.
        """
        return f"SecurityId({self.value!r})"
    
    