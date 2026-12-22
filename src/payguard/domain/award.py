"""Award pay rates, as published by the Fair Work Commission."""

from datetime import date

from pydantic import Field

from payguard.domain.base import DomainModel
from payguard.domain.enums import EmploymentType
from payguard.domain.types import AwardCode, HourlyRate


class AwardRate(DomainModel):
    award_code: AwardCode
    classification_level: int = Field(ge=1, le=8)
    employment_type: EmploymentType
    effective_from: date
    hourly_rate: HourlyRate
    source: str = Field(min_length=1, description="Where the rate came from, e.g. FWC MAPD API")
