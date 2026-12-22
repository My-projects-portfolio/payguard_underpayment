"""Shared value types. Decimal, never float, for anything financial."""

from decimal import Decimal
from typing import Annotated

from pydantic import Field

Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]
HourlyRate = Annotated[Decimal, Field(gt=0, max_digits=8, decimal_places=4)]
Hours = Annotated[Decimal, Field(ge=0, max_digits=6, decimal_places=2)]
Confidence = Annotated[float, Field(ge=0.0, le=1.0)]
AwardCode = Annotated[str, Field(pattern=r"^MA\d{6}$")]  # e.g. MA000004
