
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

NASA_API_URL = (
    "https://power.larc.nasa.gov/api/temporal/daily/point"
)


class NASAPowerProvider:
    """Secondary historical weather data provider."""

    FIELD_MAPPING = {
        "T2M_MAX": "temperature_max",
        "T2M_MIN": "temperature_min",
        "T2M": "temperature_mean",
        "RH2M": "humidity_mean",
        "PRECTOTCORR": "rainfall",
    }

    def __init__(self):
        self.session = requests.Session()

        retry = Retry(
            total=settings.API_MAX_RETRIES,
            connect=settings.API_MAX_RETRIES,
            read=settings.API_MAX_RETRIES,
            status=settings.API_MAX_RETRIES,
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
        """Fetch and normalize daily weather data from NASA POWER."""

        params = {
            "parameters": ",".join(self.FIELD_MAPPING.keys()),
            "community": "RE",
            "longitude": longitude,
            "latitude": latitude,
            "start": start_date.strftime("%Y%m%d"),
            "end": end_date.strftime("%Y%m%d"),
            "format": "JSON",
            "time-standard": "LST",
        }

        try:
            response = self.session.get(
                NASA_API_URL,
                params=params,
                timeout=settings.API_TIMEOUT,
            )

            response.raise_for_status()

            try:
                payload = response.json()
            except ValueError as exc:
                raise WeatherDataException(
                    "NASA POWER returned invalid JSON."
                ) from exc

            if not isinstance(payload, dict):
                raise WeatherDataException(
                    "Invalid NASA POWER response structure."
                )

            if payload.get("messages"):
                logger.warning(
                    "NASA POWER messages: %s",
                    payload["messages"],
                )

            properties = payload.get("properties")

            if not isinstance(properties, dict):
                raise WeatherDataException(
                    "NASA POWER properties are missing."
                )

            parameter_data = properties.get("parameter")

            if not isinstance(parameter_data, dict):
                raise WeatherDataException(
                    "NASA POWER parameter data is invalid."
                )

            # Validate individual parameter dictionaries.
            for field in self.FIELD_MAPPING:
                if not isinstance(parameter_data.get(field), dict):
                    raise WeatherDataException(
                        f"NASA POWER parameter {field} is missing or invalid."
                    )

            # Collect dates from all parameters.
            # This allows partial missing values.
            all_dates = set()

            for field in self.FIELD_MAPPING:
                all_dates.update(
                    parameter_data[field].keys()
                )

            if not all_dates:
                raise WeatherDataException(
                    "NASA POWER returned no historical records."
                )

            records = []

            for date_key in sorted(all_dates):

                parsed_date = pd.to_datetime(
                    date_key,
                    format="%Y%m%d",
                    errors="coerce",
                )

                if pd.isna(parsed_date):
                    logger.warning(
                        "Skipping invalid NASA date: %s",
                        date_key,
                    )
                    continue

                record = {
                    "date": parsed_date
                }

                for source, target in self.FIELD_MAPPING.items():

                    value = parameter_data[source].get(date_key)

                    try:
                        value = float(value)
                    except (TypeError, ValueError):
                        value = float("nan")

                    # NASA POWER missing-value indicator.
                    if value == -999:
                        value = float("nan")

                    # Reject infinite values.
                    if not pd.notna(value) or not pd.api.types.is_number(value):
                        value = float("nan")

                    if value in (float("inf"), float("-inf")):
                        value = float("nan")

                    record[target] = value

                records.append(record)

            if not records:
                raise WeatherDataException(
                    "NASA POWER returned no valid records."
                )

            df = pd.DataFrame(records)

            numeric_columns = list(self.FIELD_MAPPING.values())

            df[numeric_columns] = df[numeric_columns].apply(
                pd.to_numeric,
                errors="coerce",
            )

            # Validate useful weather values.
            if df[numeric_columns].notna().sum().sum() == 0:
                raise WeatherDataException(
                    "NASA POWER returned no usable weather values."
                )

            # Validate humidity and rainfall ranges.
            if (
                (df["humidity_mean"].dropna() < 0).any()
                or (df["humidity_mean"].dropna() > 100).any()
                or (df["rainfall"].dropna() < 0).any()
            ):
                raise WeatherDataException(
                    "NASA POWER returned values outside valid ranges."
                )

            # Validate requested date boundaries.
            df = df[
                (df["date"] >= pd.Timestamp(start_date))
                & (df["date"] <= pd.Timestamp(end_date))
            ]

            if df.empty:
                raise WeatherDataException(
                    "NASA POWER returned no data within the requested date range."
                )

            # Sort and remove duplicate dates.
            df = (
                df.sort_values("date")
                .drop_duplicates(subset=["date"], keep="last")
                .reset_index(drop=True)
            )

            df.attrs["source"] = "nasa_power"
            df.attrs["timezone"] = "local_solar_time"

            logger.info(
                "Successfully retrieved %s NASA POWER records.",
                len(df),
            )

            return df

        except requests.exceptions.Timeout as exc:
            logger.exception("NASA POWER request timed out.")
            raise WeatherAPIException(
                "NASA POWER request timed out."
            ) from exc

        except requests.exceptions.ConnectionError as exc:
            logger.exception("NASA POWER connection failed.")
            raise WeatherAPIException(
                "Unable to connect to NASA POWER."
            ) from exc

        except requests.exceptions.HTTPError as exc:
            logger.exception("NASA POWER HTTP error.")
            raise WeatherAPIException(
                "NASA POWER HTTP request failed.",
                detail=str(exc),
            ) from exc

        except requests.exceptions.RequestException as exc:
            logger.exception("NASA POWER request failed.")
            raise WeatherAPIException(
                "NASA POWER request failed."
            ) from exc

    def close(self):
        """Close HTTP session and release connections."""
        self.session.close()
