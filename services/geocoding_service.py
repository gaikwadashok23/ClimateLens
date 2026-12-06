
import logging

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config.settings import Settings
from schemas.weather_schema import CityLocation
from utils.exceptions import (
    CityNotFoundException,
    GeocodingException,
)

logger = logging.getLogger(__name__)


class GeocodingService:
    """
    Service responsible for converting city names
    into geographic coordinates using Open-Meteo.
    """

    def __init__(self):
        self.settings = Settings.load()
        self.session = self._create_session()

    def _create_session(self) -> requests.Session:
        """Create an HTTP session with retry configuration."""

        retry_strategy = Retry(
            total=self.settings.API_MAX_RETRIES,
            connect=self.settings.API_MAX_RETRIES,
            read=self.settings.API_MAX_RETRIES,
            status=self.settings.API_MAX_RETRIES,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
            raise_on_status=False,
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)

        session = requests.Session()
        session.mount("https://", adapter)
        session.mount("http://", adapter)

        return session

    def search_cities(
        self,
        city_name: str,
        count: int = 5,
    ) -> list[CityLocation]:
        """
        Search for cities by name.

        Returns multiple matches because different countries
        can contain cities with the same name.
        """

        if not isinstance(city_name, str) or not city_name.strip():
            raise GeocodingException("City name cannot be empty.")

        if not 1 <= count <= 100:
            raise GeocodingException("Count must be between 1 and 100.")

        city_name = city_name.strip()

        params = {
            "name": city_name,
            "count": count,
            "language": "en",
            "format": "json",
        }

        try:
            response = self.session.get(
                self.settings.GEOCODING_API_URL,
                params=params,
                timeout=self.settings.API_TIMEOUT,
            )

            response.raise_for_status()
            payload = response.json()

        except requests.Timeout as exc:
            logger.exception("Geocoding API request timed out.")
            raise GeocodingException(
                "City search timed out. Please try again."
            ) from exc

        except requests.RequestException as exc:
            logger.exception("Geocoding API request failed.")
            raise GeocodingException(
                "Unable to connect to the geocoding service."
            ) from exc

        except ValueError as exc:
            logger.exception("Invalid JSON received from geocoding API.")
            raise GeocodingException(
                "Geocoding service returned an invalid response."
            ) from exc

        if not isinstance(payload, dict):
            raise GeocodingException(
                "Geocoding service returned an unexpected response."
            )

        results = payload.get("results")

        if not results:
            raise CityNotFoundException(
                f"No matching city found for '{city_name}'."
            )

        if not isinstance(results, list):
            raise GeocodingException(
                "Geocoding service returned invalid city results."
            )

        locations = []

        for item in results:
            try:
                location = CityLocation(
                    name=item["name"],
                    latitude=item["latitude"],
                    longitude=item["longitude"],
                    country=item.get("country"),
                    country_code=item.get("country_code"),
                    admin1=item.get("admin1"),
                    timezone=item.get("timezone"),
                    population=item.get("population"),
                )

                locations.append(location)

            except (KeyError, ValueError, TypeError) as exc:
                logger.warning(
                    "Skipping invalid geocoding result: %s", exc
                )
                continue

        if not locations:
            raise GeocodingException(
                "No valid city coordinates were returned."
            )

        logger.info(
            "Found %d city matches for '%s'.",
            len(locations),
            city_name,
        )

        return locations

    def close(self) -> None:
        """Close the HTTP session."""

        self.session.close()
