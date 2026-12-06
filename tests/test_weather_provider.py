
from datetime import date

import pandas as pd
import pytest
import requests

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.providers.open_meteo import OpenMeteoProvider
from utils.exceptions import WeatherAPIException, WeatherDataException


class TestOpenMeteoProvider:

    @pytest.fixture
    def provider(self):
        provider = OpenMeteoProvider()
        yield provider
        provider.close()

    def test_fetch_weather_success(self, provider, mocker):
        mock_response = {
            "daily": {
                "time": ["2025-01-01", "2025-01-02"],
                "temperature_2m_max": [30.0, 32.0],
                "temperature_2m_min": [20.0, 21.0],
                "temperature_2m_mean": [25.0, 26.5],
                "relative_humidity_2m_mean": [60.0, 65.0],
                "rain_sum": [0.0, 2.0],
            }
        }

        mocker.patch.object(
            provider.session,
            "get",
            return_value=mocker.Mock(
                status_code=200,
                json=lambda: mock_response,
                raise_for_status=lambda: None,
            ),
        )

        result = provider.fetch(
            latitude=18.5204,
            longitude=73.8567,
            start_date=date(2025, 1, 1),
            end_date=date(2025, 1, 2),
        )

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert result["temperature_max"].tolist() == [30.0, 32.0]
        assert result["rainfall"].tolist() == [0.0, 2.0]

    def test_fetch_weather_api_failure(self, provider, mocker):
        mocker.patch.object(
            provider.session,
            "get",
            side_effect=requests.exceptions.ConnectionError(
                "API unavailable"
            ),
        )

        with pytest.raises(WeatherAPIException):
            provider.fetch(
                latitude=18.5204,
                longitude=73.8567,
                start_date=date(2025, 1, 1),
                end_date=date(2025, 1, 2),
            )

    def test_fetch_weather_empty_data(self, provider, mocker):
        mock_response = {"daily": {}}

        mocker.patch.object(
            provider.session,
            "get",
            return_value=mocker.Mock(
                status_code=200,
                json=lambda: mock_response,
                raise_for_status=lambda: None,
            ),
        )

        with pytest.raises(WeatherDataException):
            provider.fetch(
                latitude=18.5204,
                longitude=73.8567,
                start_date=date(2025, 1, 1),
                end_date=date(2025, 1, 2),
            )
