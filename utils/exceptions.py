
class WeatherAppException(Exception):
    """Base exception for the FlexNfab application."""

    def __init__(
        self,
        message: str,
        detail: str | None = None,
    ):
        self.message = message
        self.detail = detail
        super().__init__(message)


class ValidationException(WeatherAppException):
    """Invalid user input or configuration."""


class CityNotFoundException(WeatherAppException):
    """Requested city could not be found."""


class GeocodingException(WeatherAppException):
    """Geocoding API failure."""


class WeatherAPIException(WeatherAppException):
    """Historical weather API failure."""


class WeatherAPITimeoutException(WeatherAPIException):
    """Historical weather API request timed out."""


class WeatherDataException(WeatherAppException):
    """Invalid, missing or unusable weather data."""


class DataProcessingException(WeatherAppException):
    """Failure during data processing or analysis."""


class VisualizationException(WeatherAppException):
    """Failure during chart generation."""


class ReportGenerationException(WeatherAppException):
    """Failure during PDF generation."""
