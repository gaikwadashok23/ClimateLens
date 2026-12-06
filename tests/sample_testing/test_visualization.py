
import pandas as pd
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from services.analytics_service import clean_weather_data
from services.visualization_service import (
    generate_weather_visualizations,
)


def main():

    raw_data = pd.DataFrame({
        "date": pd.date_range(
            start="2025-01-01",
            periods=10,
            freq="D",
        ),
        "temperature_max": [
            28, 29, 30, 31, 32, 30, 29, 28, 27, 29
        ],
        "temperature_min": [
            18, 19, 20, 21, 22, 20, 19, 18, 17, 19
        ],
        "temperature_mean": [
            23, 24, 25, 26, 27, 25, 24, 23, 22, 24
        ],
        "humidity_mean": [
            50, 55, 60, 65, 70, 75, 72, 68, 62, 58
        ],
        "rainfall": [
            0, 0, 2, 5, 0, 10, 3, 0, 0, 1
        ],
    })

    # Clean data before visualization.
    clean_data = clean_weather_data(raw_data)

    # Generate all charts.
    charts = generate_weather_visualizations(clean_data)

    print("\nGENERATED VISUALIZATIONS")

    for chart_name, chart_path in charts.items():
        print(f"{chart_name}: {chart_path}")

    assert len(charts) == 5

    print("\nAll five visualizations generated successfully!")


if __name__ == "__main__":
    main()
