
from datetime import date

import streamlit as st

from services.geocoding_service import GeocodingService
from services.weather_service import WeatherService
from schemas.weather_schema import CityLocation


# --------------------------------------------------
# Geocoding cache: 24 hours
# --------------------------------------------------

@st.cache_data(ttl=86400, max_entries=100, show_spinner=False)
def get_cached_cities(city_name: str, count: int = 5):
    geocoding_service = GeocodingService()

    try:
        return geocoding_service.search_cities(
            city_name=city_name,
            count=count,
        )
    finally:
        geocoding_service.close()


# --------------------------------------------------
# Historical weather cache: 1 hour
# --------------------------------------------------

@st.cache_data(ttl=3600, max_entries=200, show_spinner=False)
def get_cached_weather(
    city_name: str,
    latitude: float,
    longitude: float,
    country: str,
    start_date: str,
    end_date: str,
):
    # Reconstruct the location object from primitive cache-key values.
    location = CityLocation(
        name=city_name,
        latitude=latitude,
        longitude=longitude,
        country=country or None,
    )

    weather_service = WeatherService()

    try:
        return weather_service.fetch_weather(
            location=location,
            start_date=date.fromisoformat(start_date),
            end_date=date.fromisoformat(end_date),
        )
    finally:
        weather_service.close()
