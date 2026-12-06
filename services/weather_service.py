
import logging
from datetime import date

import pandas as pd

from services.providers.open_meteo import OpenMeteoProvider
from services.providers.nasa_power import NASAPowerProvider

from schemas.weather_schema import CityLocation
from utils.exceptions import (
    ValidationException,
    WeatherAppException,
    WeatherAPIException,
)

logger = logging.getLogger(__name__)


class WeatherService:
    """Coordinates weather providers and manages fallback."""

    def __init__(self):
        self.primary = OpenMeteoProvider()
        self.secondary = NASAPowerProvider()

    def fetch_weather(
        self,
        location: CityLocation,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:

        if start_date > end_date:
            raise ValidationException(
                "Start date cannot be after end date."
            )

        if end_date > date.today():
            raise ValidationException(
                "End date cannot be in the future."
            )

        providers = [
            ("open_meteo", self.primary),
            ("nasa_power", self.secondary),
        ]

        failures = []

        for provider_name, provider in providers:
            try:
                logger.info(
                    "Fetching weather using %s",
                    provider_name,
                )

                df = provider.fetch(
                    latitude=location.latitude,
                    longitude=location.longitude,
                    start_date=start_date,
                    end_date=end_date,
                )

                if df.empty:
                    raise WeatherAPIException(
                        f"{provider_name} returned empty data."
                    )

                expected_columns = {
                    "date",
                    "temperature_max",
                    "temperature_min",
                    "temperature_mean",
                    "humidity_mean",
                    "rainfall",
                }

                if not expected_columns.issubset(df.columns):
                    raise WeatherAPIException(
                        f"{provider_name} returned invalid columns."
                    )

                df.attrs["source"] = provider_name
                df.attrs["city"] = location.name
                df.attrs["country"] = location.country

                logger.info(
                    "Weather data successfully retrieved from %s",
                    provider_name,
                )

                return df

            except WeatherAppException as exc:
                failures.append(
                    f"{provider_name}: {exc.message}"
                )

                logger.warning(
                    "%s failed. Trying next provider. Reason: %s",
                    provider_name,
                    exc.message,
                )

        raise WeatherAPIException(
            "All weather providers failed.",
            detail="; ".join(failures),
        )

    def close(self):
        self.primary.close()
        self.secondary.close()
