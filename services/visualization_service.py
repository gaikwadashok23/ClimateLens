
import logging
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import seaborn as sns

from utils.exceptions import VisualizationException

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = [
    "date",
    "temperature_max",
    "temperature_min",
    "temperature_mean",
    "humidity_mean",
    "rainfall",
]


def _validate_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and prepare the input DataFrame."""

    if not isinstance(df, pd.DataFrame) or df.empty:
        raise VisualizationException("Weather dataset is empty.")

    missing_columns = set(REQUIRED_COLUMNS) - set(df.columns)

    if missing_columns:
        raise VisualizationException(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    data = df[REQUIRED_COLUMNS].copy()

    data["date"] = pd.to_datetime(
        data["date"],
        errors="coerce",
    )

    data = data.dropna(subset=["date"])
    data = data.sort_values("date").reset_index(drop=True)

    if data.empty:
        raise VisualizationException(
            "No valid dates available for visualization."
        )

    return data


def _format_date_axis(ax):
    """Format dates consistently across visualizations."""

    locator = mdates.AutoDateLocator(minticks=4, maxticks=10)

    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(
        mdates.ConciseDateFormatter(locator)
    )

    ax.tick_params(axis="x", rotation=30)


def _add_no_data_message(ax, message="No valid data available"):
    """Display a message when a measurement is unavailable."""

    ax.text(
        0.5,
        0.5,
        message,
        horizontalalignment="center",
        verticalalignment="center",
        transform=ax.transAxes,
        fontsize=12,
    )


def _save_figure(fig, output_path: Path):
    """Save and release a Matplotlib figure."""

    fig.tight_layout()

    fig.savefig(
        output_path,
        dpi=180,
        bbox_inches="tight",
        facecolor="white",
    )

    plt.close(fig)


def plot_temperature_trends(
    df: pd.DataFrame,
    output_path: Path,
) -> str:
    """Chart 1: Daily maximum and minimum temperature."""

    fig, ax = plt.subplots(figsize=(11, 5))

    max_data = df.dropna(subset=["temperature_max"])
    min_data = df.dropna(subset=["temperature_min"])

    if max_data.empty and min_data.empty:
        _add_no_data_message(ax)
    else:
        if not max_data.empty:
            ax.plot(
                max_data["date"],
                max_data["temperature_max"],
                label="Maximum temperature",
                marker="o",
                linewidth=2,
            )

        if not min_data.empty:
            ax.plot(
                min_data["date"],
                min_data["temperature_min"],
                label="Minimum temperature",
                marker="o",
                linewidth=2,
            )

        ax.legend()
        ax.grid(alpha=0.3)

    ax.set_title(
        "Daily Maximum and Minimum Temperature",
        fontsize=15,
        fontweight="bold",
    )
    ax.set_xlabel("Date")
    ax.set_ylabel("Temperature (°C)")

    _format_date_axis(ax)
    _save_figure(fig, output_path)

    return str(output_path)


def plot_daily_rainfall(
    df: pd.DataFrame,
    output_path: Path,
) -> str:
    """Chart 2: Daily precipitation distribution."""

    fig, ax = plt.subplots(figsize=(11, 5))

    rainfall_data = df.dropna(subset=["rainfall"])

    if rainfall_data.empty:
        _add_no_data_message(ax)
    else:
        ax.bar(
            rainfall_data["date"],
            rainfall_data["rainfall"],
            width=0.7,
            label="Daily precipitation",
        )

        ax.legend()
        ax.grid(axis="y", alpha=0.3)

    ax.set_title(
        "Daily Rainfall Distribution",
        fontsize=15,
        fontweight="bold",
    )
    ax.set_xlabel("Date")
    ax.set_ylabel("Precipitation (mm)")

    _format_date_axis(ax)
    _save_figure(fig, output_path)

    return str(output_path)


def plot_daily_humidity(
    df: pd.DataFrame,
    output_path: Path,
) -> str:
    """Chart 3: Daily relative humidity variation."""

    fig, ax = plt.subplots(figsize=(11, 5))

    humidity_data = df.dropna(subset=["humidity_mean"])

    if humidity_data.empty:
        _add_no_data_message(ax)
    else:
        ax.plot(
            humidity_data["date"],
            humidity_data["humidity_mean"],
            marker="o",
            linewidth=2,
            label="Relative humidity",
        )

        ax.set_ylim(0, 100)
        ax.legend()
        ax.grid(alpha=0.3)

    ax.set_title(
        "Daily Relative Humidity Variation",
        fontsize=15,
        fontweight="bold",
    )
    ax.set_xlabel("Date")
    ax.set_ylabel("Relative Humidity (%)")

    _format_date_axis(ax)
    _save_figure(fig, output_path)

    return str(output_path)


def plot_temperature_rainfall_relationship(
    df: pd.DataFrame,
    output_path: Path,
) -> str:
    """
    Chart 4: Relationship between mean temperature
    and daily precipitation.
    """

    fig, ax = plt.subplots(figsize=(9, 6))

    valid_data = df.dropna(
        subset=["temperature_mean", "rainfall"]
    )

    if valid_data.empty:
        _add_no_data_message(ax)
    else:
        sns.scatterplot(
            data=valid_data,
            x="temperature_mean",
            y="rainfall",
            s=90,
            alpha=0.8,
            ax=ax,
            label="Daily observations",
        )

        # Calculate correlation only when both variables vary.
        if (
            len(valid_data) >= 2
            and valid_data["temperature_mean"].nunique() > 1
            and valid_data["rainfall"].nunique() > 1
        ):
            correlation = valid_data[
                ["temperature_mean", "rainfall"]
            ].corr().iloc[0, 1]

            ax.text(
                0.05,
                0.95,
                f"Pearson correlation: {correlation:.2f}",
                transform=ax.transAxes,
                verticalalignment="top",
                bbox={
                    "boxstyle": "round",
                    "facecolor": "white",
                    "alpha": 0.8,
                },
            )

    ax.set_title(
        "Temperature vs Precipitation",
        fontsize=15,
        fontweight="bold",
    )
    ax.set_xlabel("Mean Temperature (°C)")
    ax.set_ylabel("Daily Precipitation (mm)")
    ax.grid(alpha=0.3)

    _save_figure(fig, output_path)

    return str(output_path)



def plot_weather_heatmap(
    df: pd.DataFrame,
    output_path: Path,
) -> str:
    """
    Chart 5: Heatmap of normalized daily weather conditions.

    Each weather metric is normalized independently
    to a scale between 0 and 1.
    """

    metrics = {
        "Mean Temperature (°C)": "temperature_mean",
        "Humidity (%)": "humidity_mean",
        "Precipitation (mm)": "rainfall",
    }

    try:
        normalized_columns = {}

        for label, column in metrics.items():

            values = df[column]

            if values.notna().sum() == 0:
                continue

            min_value = values.min()
            max_value = values.max()

            if max_value == min_value:
                normalized = values.where(
                    values.isna(),
                    0.5,
                )
            else:
                normalized = (
                    (values - min_value)
                    / (max_value - min_value)
                )

            normalized_columns[label] = normalized.to_numpy()

        if not normalized_columns:
            raise VisualizationException(
                "No valid weather measurements for heatmap."
            )

        # Correct structure: rows = metrics, columns = dates.
        heatmap_data = pd.DataFrame(
            normalized_columns,
            index=df["date"].dt.strftime("%Y-%m-%d"),
        ).T

        fig_width = max(
            11,
            min(len(df) * 0.35, 24),
        )

        fig, ax = plt.subplots(
            figsize=(fig_width, 4.5)
        )

        sns.heatmap(
            heatmap_data,
            cmap="YlOrRd",
            vmin=0,
            vmax=1,
            linewidths=0.3,
            linecolor="white",
            cbar_kws={
                "label": "Relative intensity (0 = low, 1 = high)"
            },
            ax=ax,
        )

        # Show a manageable number of date labels.
        number_of_dates = len(heatmap_data.columns)
        step = max(1, number_of_dates // 12)

        positions = list(
            range(0, number_of_dates, step)
        )

        ax.set_xticks(
            [position + 0.5 for position in positions]
        )

        ax.set_xticklabels(
            [
                heatmap_data.columns[position]
                for position in positions
            ],
            rotation=45,
            ha="right",
        )

        ax.set_title(
            "Daily Weather Conditions Heatmap",
            fontsize=15,
            fontweight="bold",
        )

        ax.set_xlabel("Date")
        ax.set_ylabel("Weather Metric")

        _save_figure(fig, output_path)

        return str(output_path)

    except VisualizationException:
        raise

    except Exception as exc:
        logger.exception("Heatmap generation failed.")

        raise VisualizationException(
            "Failed to generate weather heatmap.",
            detail=str(exc),
        ) from exc



def generate_weather_visualizations(
    df: pd.DataFrame,
    output_dir: str = "reports/charts",
) -> dict[str, str]:
    """
    Generate all five weather visualizations.

    Returns:
        Dictionary containing visualization names and file paths.
    """

    try:
        data = _validate_dataframe(df)

        output_path = Path(output_dir)
        output_path.mkdir(
            parents=True,
            exist_ok=True,
        )

        sns.set_theme(style="whitegrid")

        charts = {
            "temperature_trends": plot_temperature_trends,
            "daily_rainfall": plot_daily_rainfall,
            "daily_humidity": plot_daily_humidity,
            "temperature_rainfall_relationship":
                plot_temperature_rainfall_relationship,
            "weather_heatmap": plot_weather_heatmap,
        }

        generated_charts = {}

        for chart_name, chart_function in charts.items():
            chart_file = output_path / f"{chart_name}.png"

            generated_charts[chart_name] = chart_function(
                data,
                chart_file,
            )

            logger.info(
                "Generated visualization: %s",
                chart_file,
            )

        return generated_charts

    except VisualizationException:
        raise

    except Exception as exc:
        logger.exception("Weather visualization generation failed.")

        raise VisualizationException(
            "Failed to generate weather visualizations.",
            detail=str(exc),
        ) from exc
