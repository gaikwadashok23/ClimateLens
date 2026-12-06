
from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class CityLocation(BaseModel):
    """Geographical information returned by the geocoding API."""

    model_config = ConfigDict(frozen=True)

    name: str
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    country: Optional[str] = None
    country_code: Optional[str] = None
    admin1: Optional[str] = None
    timezone: Optional[str] = None
    population: Optional[int] = None


class WeatherRecord(BaseModel):
    """Weather information for a single date."""

    date: date
    temperature_max: Optional[float] = None
    temperature_min: Optional[float] = None
    temperature_mean: Optional[float] = None
    humidity_mean: Optional[float] = None
    rainfall: Optional[float] = None


class WeatherResult(BaseModel):
    """Metadata describing a weather data response."""

    city: str
    country: Optional[str] = None
    latitude: float
    longitude: float
    start_date: date
    end_date: date
    source: str
