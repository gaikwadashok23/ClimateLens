
from datetime import date

from services.geocoding_service import GeocodingService
from services.weather_service import WeatherService
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

geocoder = GeocodingService()
weather_service = WeatherService()

try:
    locations = geocoder.search_cities("pune")

    if not locations:
        raise RuntimeError("City not found")

    city = locations[0]

    print("Selected city:", city.name, city.country)

    df = weather_service.fetch_weather(
        location=city,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 10),
    )

    print("\nWeather source:", df.attrs["source"])
    print("\nWeather data:")
    print(df)

    print("\nData types:")
    print(df.dtypes)

    print("\nTotal records:", len(df))

finally:
    geocoder.close()
    weather_service.close()
