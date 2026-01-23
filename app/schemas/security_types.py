from enum import StrEnum
from typing import Literal, TypeAlias

SecurityType: TypeAlias = Literal["equity", "etf", "cypto", "bond", "option"]

class OptionType(StrEnum):
    CALL = "CALL"
    PUT = "PUT"