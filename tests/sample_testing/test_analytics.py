
import pandas as pd
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from services.analytics_service import (
    clean_weather_data,
    calculate_weather_statistics,
    generate_weather_observations,
)


def main():

    raw_data = pd.DataFrame({
        "date": [
            "2025-01-03",
            "2025-01-01",
            "2025-01-01",
            "2025-01-02",
            "2025-01-04",
        ],
        "temperature_max": [30, 28, 30, 29, 25],
        "temperature_min": [20, 18, 19, 20, 27],
        "temperature_mean": [25, 23, 24, 24, 26],
        "humidity_mean": [60, 50, 55, 150, 70],
        "rainfall": [5, 0, 2, -1, 0],
    })

    # Step 1: Clean data.
    clean_data = clean_weather_data(raw_data)

    print("\nCLEANED DATA")
    print(clean_data)

    print("\nCLEANING SUMMARY")
    print(clean_data.attrs["cleaning_summary"])

    # Step 2: Calculate statistics.
    statistics = calculate_weather_statistics(clean_data)

    print("\nWEATHER STATISTICS")

    for key, value in statistics.items():
        print(f"{key}: {value}")

    # Step 3: Generate observations.
    observations = generate_weather_observations(statistics)

    print("\nWEATHER OBSERVATIONS")

    for observation in observations:
        print("-", observation)

    # Basic assertions.
    assert clean_data["date"].is_unique
    assert clean_data["date"].is_monotonic_increasing
    assert clean_data["humidity_mean"].dropna().between(0, 100).all()
    assert (clean_data["rainfall"].dropna() >= 0).all()

    assert statistics["total_records"] == len(clean_data)
    assert statistics["average_temperature"] is not None

    print("\nAll analytics tests passed!")


if __name__ == "__main__":
    main()
