from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable, Sequence

@dataclass(frozen=True)
class SortField:
    """
    One sort instruction, like "symbol" or "-symbol"
    """
    field: str
    descending: bool = False
    def __repr__(self) -> str:
        direction = "DESC" if self.descending else "ASC"
        return f"SortField(field={self.field!r}, {direction})"
    
@dataclass(frozen=True)
class SortSpec:
    """
    SortSpec parses strings like:
        "security_type,-symbol"

    into:
        [SortField("security_type", False), SortField("symbol", True)]
    """
    fields: tuple[SortField, ...]

    @staticmethod
    def parse(raw: str | None, *, allowed: Sequence[str]) -> "SortSpec":
        """
        Parse a query param into a SortSpec.

        raw: the "sort" query param (may be None)
        allowed: list of allowed sort fields to prevent sorting on arbitrary fields
        """
        if raw is None or raw.strip() == "":
            return SortSpec(fields=tuple())
        
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        out: list[SortField] =[]

        for part in parts:
            descending = part.startswith("-")
            name = part[1:] if descending else part

            if name not in allowed:
                raise ValueError(f"Invalid sort field: {name}. Allowed: {list(allowed)}")
            
            out.append(SortField(field=name, descending=descending))

        return SortSpec(fields=tuple(out))
    
    def __repr__(self) -> str:
        return f"SortSpec(fields={list(self.fields)!r})"
    