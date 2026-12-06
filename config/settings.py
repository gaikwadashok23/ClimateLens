
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def get_positive_int(name: str, default: int) -> int:
    """Read and validate a positive integer environment variable."""
    value = os.getenv(name, str(default))

    try:
        parsed_value = int(value)
    except ValueError as exc:
        raise ValueError(
            f"Environment variable {name} must be an integer."
        ) from exc

    if parsed_value <= 0:
        raise ValueError(
            f"Environment variable {name} must be greater than zero."
        )

    return parsed_value


@dataclass(frozen=True)
class Settings:
    APP_NAME: str = "FlexNfab Weather Analytics"
    APP_VERSION: str = "1.0.0"

    GEOCODING_API_URL: str = (
        "https://geocoding-api.open-meteo.com/v1/search"
    )

    WEATHER_API_URL: str = (
        "https://archive-api.open-meteo.com/v1/archive"
    )

    API_TIMEOUT: int = 15
    API_MAX_RETRIES: int = 3
    CACHE_TTL: int = 3600

    MAX_COMPARISON_CITIES: int = 5

    @classmethod
    def load(cls) -> "Settings":
        return cls(
            API_TIMEOUT=get_positive_int("API_TIMEOUT", 15),
            API_MAX_RETRIES=get_positive_int("API_MAX_RETRIES", 3),
            CACHE_TTL=get_positive_int("CACHE_TTL", 3600),
            MAX_COMPARISON_CITIES=get_positive_int(
                "MAX_COMPARISON_CITIES", 5
            ),
        )


settings = Settings.load()
