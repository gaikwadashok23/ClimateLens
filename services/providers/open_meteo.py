
import logging
from datetime import date

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config.settings import settings
from utils.exceptions import (
    WeatherAPIException,
    WeatherDataException,
)

logger = logging.getLogger(__name__)


class OpenMeteoProvider:
    """Primary historical weather data provider."""

    def __init__(self):
        self.session = requests.Session()

        retry = Retry(
            total=settings.API_MAX_RETRIES,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=frozenset(["GET"]),
            respect_retry_after_header=True,
        )

        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("https://", adapter)
        
    

    

    def fetch(
        self,
        latitude: float,
        longitude: float,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "daily": ",".join([
                "temperature_2m_max",
                "temperature_2m_min",
                "temperature_2m_mean",
                "relative_humidity_2m_mean",
                "rain_sum",
            ]),
            "timezone": "auto",
        }

        logger.info(
            "OPEN-METEO API REQUEST | Latitude: %s | Longitude: %s | Start: %s | End: %s",
            latitude,
            longitude,
            start_date,
            end_date,
        )

        try:
            # Make only ONE API request
            response = self.session.get(
                settings.WEATHER_API_URL,
                params=params,
                timeout=settings.API_TIMEOUT,
            )

            response.raise_for_status()

            try:
                payload = response.json()
            except ValueError as exc:
                raise WeatherDataException(
                    "Open-Meteo returned invalid JSON."
                ) from exc

            if not isinstance(payload, dict):
                raise WeatherDataException(
                    "Invalid Open-Meteo response structure."
                )

            if payload.get("error"):
                raise WeatherAPIException(
                    "Open-Meteo API returned an error.",
                    detail=str(payload.get("reason", "")),
                )

            daily = payload.get("daily")

            if not isinstance(daily, dict):
                raise WeatherDataException(
                    "Daily weather data is missing."
                )

            required_fields = {
                "time": "date",
                "temperature_2m_max": "temperature_max",
                "temperature_2m_min": "temperature_min",
                "temperature_2m_mean": "temperature_mean",
                "relative_humidity_2m_mean": "humidity_mean",
                "rain_sum": "rainfall",
            }

            if any(field not in daily for field in required_fields):
                raise WeatherDataException(
                    "Open-Meteo response is missing required fields."
                )

            lengths = {
                len(daily[field])
                for field in required_fields
            }

            if len(lengths) != 1 or not lengths or 0 in lengths:
                raise WeatherDataException(
                    "Open-Meteo returned inconsistent or empty data."
                )

            df = pd.DataFrame({
                output: daily[source]
                for source, output in required_fields.items()
            })

            df["date"] = pd.to_datetime(
                df["date"],
                errors="coerce",
            )

            if df["date"].isna().any():
                raise WeatherDataException(
                    "Open-Meteo returned invalid dates."
                )

            for column in [
                "temperature_max",
                "temperature_min",
                "temperature_mean",
                "humidity_mean",
                "rainfall",
            ]:
                df[column] = pd.to_numeric(
                    df[column],
                    errors="coerce",
                )

            df = df.replace(
                [float("inf"), float("-inf")],
                float("nan"),
            )

            if df.drop(columns=["date"]).notna().sum().sum() == 0:
                raise WeatherDataException(
                    "Open-Meteo returned no usable weather values."
                )

            if (
                (df["humidity_mean"].dropna() < 0).any()
                or (df["humidity_mean"].dropna() > 100).any()
                or (df["rainfall"].dropna() < 0).any()
            ):
                raise WeatherDataException(
                    "Open-Meteo returned values outside valid ranges."
                )

            df = df.sort_values("date").reset_index(drop=True)

            df.attrs["source"] = "open_meteo"
            df.attrs["timezone"] = payload.get("timezone")

            logger.info(
                "OPEN-METEO API SUCCESS | Retrieved %s records | Location: (%s, %s)",
                len(df),
                latitude,
                longitude,
            )

            return df

        except requests.exceptions.Timeout as exc:
            logger.exception("OPEN-METEO API TIMEOUT")

            raise WeatherAPIException(
                "Open-Meteo request timed out."
            ) from exc

        except requests.exceptions.ConnectionError as exc:
            logger.exception("OPEN-METEO CONNECTION ERROR")

            raise WeatherAPIException(
                "Unable to connect to Open-Meteo."
            ) from exc

        except requests.exceptions.HTTPError as exc:
            logger.exception("OPEN-METEO HTTP ERROR")

            raise WeatherAPIException(
                "Open-Meteo HTTP request failed.",
                detail=str(exc),
            ) from exc

        except requests.exceptions.RequestException as exc:
            logger.exception("OPEN-METEO REQUEST FAILED")

            raise WeatherAPIException(
                "Open-Meteo request failed."
            ) from exc


    def close(self):
        """Close the HTTP session."""
        self.session.close()
        logger.info("Open-Meteo HTTP session closed.")