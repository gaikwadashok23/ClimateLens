
import pandas as pd
import pytest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.analytics_service import (
    clean_weather_data,
    calculate_weather_statistics,
    generate_weather_observations,
)



@pytest.fixture
def sample_weather_data():
    """Provide sample weather data for testing."""

    return pd.DataFrame({
        "date": [
            "2025-01-01",
            "2025-01-02",
            "2025-01-03",
            "2025-01-04",
        ],
        "temperature_max": [30, 32, 29, 31],
        "temperature_min": [20, 21, 19, 20],
        "temperature_mean": [25, 26.5, 24, 25.5],
        "humidity_mean": [60, 65, 55, 70],
        "rainfall": [0, 2, 0.5, 0],
    })


class TestCleanWeatherData:

    def test_clean_valid_weather_data(self, sample_weather_data):
        result = clean_weather_data(sample_weather_data)

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 4
        assert result["date"].is_monotonic_increasing

    def test_remove_duplicate_records(self, sample_weather_data):
        duplicated_data = pd.concat(
            [sample_weather_data, sample_weather_data.iloc[[0]]],
            ignore_index=True,
        )

        result = clean_weather_data(duplicated_data)

        assert len(result) == 4
        assert not result.duplicated().any()

    def test_handle_invalid_humidity(self, sample_weather_data):
        sample_weather_data.loc[0, "humidity_mean"] = 150

        result = clean_weather_data(sample_weather_data)

        assert pd.isna(result.loc[0, "humidity_mean"])

    def test_handle_negative_rainfall(self, sample_weather_data):
        sample_weather_data.loc[0, "rainfall"] = -5

        result = clean_weather_data(sample_weather_data)

        assert pd.isna(result.loc[0, "rainfall"])

    def test_handle_invalid_temperature_range(self, sample_weather_data):
        sample_weather_data.loc[0, "temperature_max"] = 15
        sample_weather_data.loc[0, "temperature_min"] = 25

        result = clean_weather_data(sample_weather_data)

        assert pd.isna(result.loc[0, "temperature_max"])
        assert pd.isna(result.loc[0, "temperature_min"])


class TestWeatherStatistics:

    def test_calculate_average_temperature(self, sample_weather_data):
        stats = calculate_weather_statistics(sample_weather_data)

        assert stats["average_temperature"] == pytest.approx(25.25)

    def test_calculate_maximum_temperature(self, sample_weather_data):
        stats = calculate_weather_statistics(sample_weather_data)

        assert stats["maximum_temperature"] == 32

    def test_calculate_minimum_temperature(self, sample_weather_data):
        stats = calculate_weather_statistics(sample_weather_data)

        assert stats["minimum_temperature"] == 19

    def test_calculate_average_humidity(self, sample_weather_data):
        stats = calculate_weather_statistics(sample_weather_data)

        assert stats["average_humidity"] == pytest.approx(62.5)

    def test_calculate_total_rainfall(self, sample_weather_data):
        stats = calculate_weather_statistics(sample_weather_data)

        assert stats["total_rainfall"] == pytest.approx(2.5)

    def test_calculate_rainy_days(self, sample_weather_data):
        stats = calculate_weather_statistics(sample_weather_data)

        assert stats["rainy_days"] == 2


class TestWeatherObservations:

    def test_generate_observations(self, sample_weather_data):
        stats = calculate_weather_statistics(sample_weather_data)

        observations = generate_weather_observations(stats)

        assert isinstance(observations, list)
        assert len(observations) > 0

    def test_observations_contain_strings(self, sample_weather_data):
        stats = calculate_weather_statistics(sample_weather_data)

        observations = generate_weather_observations(stats)

        assert all(isinstance(item, str) for item in observations)
