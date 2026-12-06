
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.report_service import WeatherReportService
# Use the same sample analytics output you generated earlier.
stats = {
    "average_temperature": 24.62,
    "maximum_temperature": 30.0,
    "minimum_temperature": 18.5,
    "average_humidity": 60.83,
    "total_rainfall": 6.0,
    "maximum_daily_rainfall": 5.0,
    "rainy_days": 2,
    "temperature_trend": "Increasing",
    "rainfall_trend": "Decreasing",
    "data_completeness": 80.0,
    "total_records": 4,
}

observations = [
    "Average temperature was 24.62 °C.",
    "Temperature showed an increasing trend.",
    "Total precipitation was 6 mm.",
]

chart_paths = {
    "temperature_trends": "reports/charts/temperature_trends.png",
    "daily_rainfall": "reports/charts/daily_rainfall.png",
    "daily_humidity": "reports/charts/daily_humidity.png",
    "temperature_rainfall_relationship":
        "reports/charts/temperature_rainfall_relationship.png",
    "weather_heatmap": "reports/charts/weather_heatmap.png",
}

cleaning_summary = {
    "original_records": 5,
    "invalid_dates_removed": 0,
    "exact_duplicates_removed": 0,
    "conflicting_duplicate_rows": 2,
    "empty_rows_removed": 0,
    "final_records": 4,
}

service = WeatherReportService()

pdf_path = service.generate_pdf(
    city_name="Kolkata",
    country="India",
    start_date="2025-01-01",
    end_date="2025-01-04",
    stats=stats,
    observations=observations,
    chart_paths=chart_paths,
    data_source="Sample Dataset",
    cleaning_summary=cleaning_summary,
)

print("PDF generated:", pdf_path)
