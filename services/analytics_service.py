
import logging

import numpy as np
import pandas as pd

from utils.exceptions import DataProcessingException

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = [
    "date",
    "temperature_max",
    "temperature_min",
    "temperature_mean",
    "humidity_mean",
    "rainfall",
]

WEATHER_COLUMNS = [
    "temperature_max",
    "temperature_min",
    "temperature_mean",
    "humidity_mean",
    "rainfall",
]


def clean_weather_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Validate and clean historical weather data.

    Rules:
    - Validate required columns.
    - Normalize dates.
    - Convert measurements to numeric values.
    - Remove invalid measurements.
    - Remove exact duplicate records.
    - Aggregate conflicting records for the same date.
    - Remove completely empty weather records.
    - Sort records chronologically.

    Missing measurements remain NaN.
    """

    if not isinstance(df, pd.DataFrame):
        raise DataProcessingException(
            "Weather data must be a pandas DataFrame."
        )

    if df.empty:
        raise DataProcessingException("Weather dataset is empty.")

    missing_columns = set(REQUIRED_COLUMNS) - set(df.columns)

    if missing_columns:
        raise DataProcessingException(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    original_attrs = df.attrs.copy()
    original_count = len(df)

    try:
        cleaned = df[REQUIRED_COLUMNS].copy()

        # 1. Normalize dates.
        cleaned["date"] = pd.to_datetime(
            cleaned["date"],
            errors="coerce",
        ).dt.normalize()

        invalid_dates = int(cleaned["date"].isna().sum())
        cleaned = cleaned.dropna(subset=["date"])

        # 2. Convert weather measurements to numeric.
        for column in WEATHER_COLUMNS:
            cleaned[column] = pd.to_numeric(
                cleaned[column],
                errors="coerce",
            )

        # 3. Replace infinite values with NaN.
        cleaned[WEATHER_COLUMNS] = cleaned[
            WEATHER_COLUMNS
        ].replace([np.inf, -np.inf], np.nan)

        # 4. Validate humidity range.
        invalid_humidity = (
            (cleaned["humidity_mean"] < 0)
            | (cleaned["humidity_mean"] > 100)
        )

        cleaned.loc[invalid_humidity, "humidity_mean"] = np.nan

        # 5. Rainfall cannot be negative.
        cleaned.loc[
            cleaned["rainfall"] < 0,
            "rainfall",
        ] = np.nan

        # 6. Maximum temperature cannot be below minimum.
        invalid_temperature = (
            cleaned["temperature_max"].notna()
            & cleaned["temperature_min"].notna()
            & (
                cleaned["temperature_max"]
                < cleaned["temperature_min"]
            )
        )

        cleaned.loc[
            invalid_temperature,
            ["temperature_max", "temperature_min"],
        ] = np.nan

        # 7. Mean temperature should be within available
        # minimum and maximum temperature values.
        invalid_mean = (
            cleaned["temperature_mean"].notna()
            & cleaned["temperature_min"].notna()
            & cleaned["temperature_max"].notna()
            & (
                (
                    cleaned["temperature_mean"]
                    < cleaned["temperature_min"]
                )
                | (
                    cleaned["temperature_mean"]
                    > cleaned["temperature_max"]
                )
            )
        )

        cleaned.loc[
            invalid_mean,
            "temperature_mean",
        ] = np.nan

        # 8. Remove exact duplicate records.
        before_duplicates = len(cleaned)
        cleaned = cleaned.drop_duplicates()

        exact_duplicates_removed = (
            before_duplicates - len(cleaned)
        )

        # 9. Resolve conflicting records for the same date.
        conflicting_duplicate_rows = int(
            cleaned.duplicated(
                subset=["date"],
                keep=False,
            ).sum()
        )

        if conflicting_duplicate_rows:
            cleaned = (
                cleaned.groupby("date", as_index=False)[WEATHER_COLUMNS]
                .mean()
            )

        # 10. Remove records where all measurements are missing.
        before_empty_rows = len(cleaned)

        cleaned = cleaned.dropna(
            subset=WEATHER_COLUMNS,
            how="all",
        )

        empty_rows_removed = before_empty_rows - len(cleaned)

        # 11. Sort records chronologically.
        cleaned = (
            cleaned.sort_values("date")
            .reset_index(drop=True)
        )

        if cleaned.empty:
            raise DataProcessingException(
                "No usable weather records remain after cleaning."
            )

        # 12. Preserve source metadata.
        cleaned.attrs.update(original_attrs)

        cleaned.attrs["cleaning_summary"] = {
            "original_records": original_count,
            "invalid_dates_removed": invalid_dates,
            "exact_duplicates_removed": exact_duplicates_removed,
            "conflicting_duplicate_rows": conflicting_duplicate_rows,
            "empty_rows_removed": empty_rows_removed,
            "final_records": len(cleaned),
        }

        logger.info(
            "Weather cleaning completed: %s -> %s records",
            original_count,
            len(cleaned),
        )

        return cleaned

    except DataProcessingException:
        raise

    except Exception as exc:
        logger.exception("Weather data cleaning failed.")

        raise DataProcessingException(
            "Failed to clean weather data.",
            detail=str(exc),
        ) from exc


def calculate_weather_statistics(
    df: pd.DataFrame,
) -> dict:
    """
    Calculate overall weather statistics and trends.

    Returns a dictionary suitable for dashboard display
    and PDF report generation.
    """

    if not isinstance(df, pd.DataFrame) or df.empty:
        raise DataProcessingException(
            "Cannot calculate statistics from empty data."
        )

    missing_columns = set(REQUIRED_COLUMNS) - set(df.columns)

    if missing_columns:
        raise DataProcessingException(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    try:
    # Work on a copy to avoid modifying the caller's DataFrame.
        df = df.copy()

        # Normalize date values to Pandas datetime.
        df["date"] = pd.to_datetime(
            df["date"],
            errors="coerce"
        )

        # Reject records with invalid dates.
        if df["date"].isna().any():
            raise DataProcessingException(
                "Weather data contains invalid dates."
            )

        stats = {}

        # Temperature statistics.
        stats["average_temperature"] = (
            float(df["temperature_mean"].mean())
            if df["temperature_mean"].notna().any()
            else None
        )

        stats["maximum_temperature"] = (
            float(df["temperature_max"].max())
            if df["temperature_max"].notna().any()
            else None
        )

        stats["minimum_temperature"] = (
            float(df["temperature_min"].min())
            if df["temperature_min"].notna().any()
            else None
        )

        # Humidity statistics.
        stats["average_humidity"] = (
            float(df["humidity_mean"].mean())
            if df["humidity_mean"].notna().any()
            else None
        )

        # Rainfall statistics.
        stats["total_rainfall"] = (
            float(df["rainfall"].sum(min_count=1))
            if df["rainfall"].notna().any()
            else None
        )

        stats["maximum_daily_rainfall"] = (
            float(df["rainfall"].max())
            if df["rainfall"].notna().any()
            else None
        )

        stats["rainy_days"] = (
            int((df["rainfall"] > 0).sum())
            if df["rainfall"].notna().any()
            else None
        )

        # Dataset information.
        stats["total_records"] = int(len(df))

        stats["start_date"] = df["date"].min().strftime("%Y-%m-%d")
        stats["end_date"] = df["date"].max().strftime("%Y-%m-%d")

        # Temperature range.
        if (
            stats["maximum_temperature"] is not None
            and stats["minimum_temperature"] is not None
        ):
            stats["temperature_range"] = round(
                stats["maximum_temperature"]
                - stats["minimum_temperature"],
                2,
            )
        else:
            stats["temperature_range"] = None

        # Temperature trend using linear regression.
        valid_temperature = df["temperature_mean"].dropna()

        if len(valid_temperature) >= 2:
            x = np.arange(len(valid_temperature))
            slope = np.polyfit(
                x,
                valid_temperature.to_numpy(),
                1,
            )[0]

            stats["temperature_trend"] = (
                "Increasing"
                if slope > 0.05
                else "Decreasing"
                if slope < -0.05
                else "Stable"
            )

            stats["temperature_trend_slope"] = round(
                float(slope),
                4,
            )
        else:
            stats["temperature_trend"] = "Insufficient data"
            stats["temperature_trend_slope"] = None

        # Rainfall trend.
        valid_rainfall = df["rainfall"].dropna()

        if len(valid_rainfall) >= 2:
            rainfall_slope = np.polyfit(
                np.arange(len(valid_rainfall)),
                valid_rainfall.to_numpy(),
                1,
            )[0]

            stats["rainfall_trend"] = (
                "Increasing"
                if rainfall_slope > 0.05
                else "Decreasing"
                if rainfall_slope < -0.05
                else "Stable"
            )

            stats["rainfall_trend_slope"] = round(
                float(rainfall_slope),
                4,
            )
        else:
            stats["rainfall_trend"] = "Insufficient data"
            stats["rainfall_trend_slope"] = None

        # Data completeness.
        total_measurements = len(df) * len(WEATHER_COLUMNS)

        available_measurements = int(
            df[WEATHER_COLUMNS].notna().sum().sum()
        )

        stats["data_completeness"] = round(
            available_measurements / total_measurements * 100,
            2,
        )

        return stats

    except Exception as exc:
        logger.exception("Weather statistics calculation failed.")

        raise DataProcessingException(
            "Failed to calculate weather statistics.",
            detail=str(exc),
        ) from exc


def generate_weather_observations(stats: dict) -> list[str]:
    """
    Generate readable weather observations for the PDF report.
    """

    observations = []

    average_temp = stats.get("average_temperature")
    maximum_temp = stats.get("maximum_temperature")
    minimum_temp = stats.get("minimum_temperature")
    average_humidity = stats.get("average_humidity")
    total_rainfall = stats.get("total_rainfall")
    max_rainfall = stats.get("maximum_daily_rainfall")

    if average_temp is not None:
        observations.append(
            f"Average temperature during the selected period "
            f"was {average_temp:.1f}°C."
        )

    if maximum_temp is not None and minimum_temp is not None:
        observations.append(
            f"The highest recorded maximum temperature was "
            f"{maximum_temp:.1f}°C, while the lowest recorded "
            f"minimum temperature was {minimum_temp:.1f}°C."
        )

    if average_humidity is not None:
        observations.append(
            f"Average relative humidity was "
            f"{average_humidity:.1f}%."
        )

    if total_rainfall is not None:
        observations.append(
            f"Total recorded precipitation was "
            f"{total_rainfall:.1f} mm."
        )

    if max_rainfall is not None:
        observations.append(
            f"Maximum daily precipitation was "
            f"{max_rainfall:.1f} mm."
        )

    if stats.get("rainy_days") is not None:
        observations.append(
            f"Rainfall was recorded on "
            f"{stats['rainy_days']} days."
        )

    if stats.get("temperature_trend"):
        observations.append(
            f"Temperature trend: {stats['temperature_trend']}."
        )

    if stats.get("rainfall_trend"):
        observations.append(
            f"Precipitation trend: {stats['rainfall_trend']}."
        )

    return observations
