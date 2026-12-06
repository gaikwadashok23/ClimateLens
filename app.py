import logging
import re
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from services.geocoding_service import GeocodingService
from services.weather_service import WeatherService
from services.analytics_service import (
    clean_weather_data,
    calculate_weather_statistics,
    generate_weather_observations,
)
from services.visualization_service import generate_weather_visualizations
from services.report_service import WeatherReportService


# =========================================================
# LOGGING
# =========================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


# =========================================================
# APPLICATION CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="ClimateLens",
    page_icon="🌦️",
    layout="wide",
)

st.title("🌦️ ClimateLens")
st.caption(
    "Historical weather analysis, multi-city comparison, "
    "visualization and PDF reporting."
)


# =========================================================
# SESSION STATE INITIALIZATION
# =========================================================

if "selected_cities" not in st.session_state:
    st.session_state["selected_cities"] = []

if "city_matches" not in st.session_state:
    st.session_state["city_matches"] = []

if "weather_result" not in st.session_state:
    st.session_state["weather_result"] = None

if "comparison_result" not in st.session_state:
    st.session_state["comparison_result"] = None


# =========================================================
# CACHE CONFIGURATION
# =========================================================

CITY_CACHE_TTL = 86400       # 24 hours
WEATHER_CACHE_TTL = 3600     # 1 hour
MAX_COMPARISON_CITIES = 5


# =========================================================
# CACHED SERVICE FUNCTIONS
# =========================================================

@st.cache_data(ttl=CITY_CACHE_TTL, show_spinner=False)
def get_cached_cities(city_name: str, count: int = 5):
    """
    Search cities and cache the geocoding results.

    Cache key:
        city_name
        count
    """
    service = GeocodingService()

    try:
        return service.search_cities(city_name, count=count)
    finally:
        service.close()


@st.cache_data(ttl=WEATHER_CACHE_TTL, show_spinner=False)
def get_cached_weather(
    city_name: str,
    latitude: float,
    longitude: float,
    country: str,
    start_date: date,
    end_date: date,
):
    """
    Fetch historical weather and cache the DataFrame.

    Primitive arguments create a stable cache key. Each city and
    date range therefore has an independent cache entry.
    """
    from schemas.weather_schema import CityLocation

    location = CityLocation(
        name=city_name,
        latitude=latitude,
        longitude=longitude,
        country=country or None,
    )

    service = WeatherService()

    try:
        return service.fetch_weather(
            location=location,
            start_date=start_date,
            end_date=end_date,
        )
    finally:
        service.close()


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def get_city_label(city):
    """Build a readable label for a geocoded city."""
    parts = [city.name]

    if city.admin1:
        parts.append(city.admin1)

    if city.country:
        parts.append(city.country)

    return ", ".join(parts)


def get_city_identity(city):
    """
    Return a stable identity for duplicate-city checks.

    Coordinates are rounded to avoid tiny floating-point
    differences causing duplicate entries.
    """
    return (
        round(float(city.latitude), 5),
        round(float(city.longitude), 5),
    )


def safe_filename(value):
    value = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        str(value),
    )
    return value.strip("_").lower()


def format_metric(value, suffix=""):
    if value is None:
        return "N/A"

    try:
        if pd.isna(value):
            return "N/A"
    except (TypeError, ValueError):
        return "N/A"

    if isinstance(value, (int, float)):
        return f"{value:.2f}{suffix}"

    return f"{value}{suffix}"





def render_dashboard(stats):
    st.subheader("Weather Analytics Summary")
    st.caption("Key weather indicators for the selected city and date range.")

    def get_stat(*keys, default=None):
        """Return the first available key from the stats dictionary."""
        for key in keys:
            if key in stats and stats[key] is not None:
                return stats[key]
        return default

    def format_value(value, suffix="", decimals=2):
        if value is None or pd.isna(value):
            return "N/A"

        return f"{float(value):.{decimals}f}{suffix}"

    def render_kpi(column, title, value, color, help_text):
        with column:
            st.markdown(
                f"""
                <div style="
                    background-color: {color}15;
                    border-left: 5px solid {color};
                    border-radius: 10px;
                    padding: 16px;
                    min-height: 115px;
                ">
                    <div style="
                        color: #555555;
                        font-size: 14px;
                        font-weight: 600;
                    ">{title}</div>
                    <div style="
                        color: {color};
                        font-size: 26px;
                        font-weight: 700;
                        margin-top: 10px;
                    ">{value}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.caption(help_text)

    # Extract analytics values
    avg_temp = get_stat("average_temperature")
    max_temp = get_stat("maximum_temperature")
    min_temp = get_stat("minimum_temperature")
    avg_humidity = get_stat("average_humidity")

    # Support both possible precipitation key names
    total_rainfall = get_stat(
        "total_precipitation",
        "total_rainfall"
    )

    rainy_days = get_stat("rainy_days")
    temp_trend = get_stat("temperature_trend", default="N/A")
    completeness = get_stat("data_completeness")

    # First row: Temperature and humidity
    row1 = st.columns(4)

    render_kpi(
        row1[0],
        "Average Temperature",
        format_value(avg_temp, " °C"),
        "#E67E22",
        "Average temperature during the selected period."
    )

    render_kpi(
        row1[1],
        "Maximum Temperature",
        format_value(max_temp, " °C"),
        "#E74C3C",
        "Highest recorded temperature."
    )

    render_kpi(
        row1[2],
        "Minimum Temperature",
        format_value(min_temp, " °C"),
        "#3498DB",
        "Lowest recorded temperature."
    )

    render_kpi(
        row1[3],
        "Average Humidity",
        format_value(avg_humidity, "%"),
        "#16A085",
        "Average relative humidity."
    )

    # Second row: Rainfall and data quality
    row2 = st.columns(4)

    render_kpi(
        row2[0],
        "Total Precipitation",
        format_value(total_rainfall, " mm"),
        "#2980B9",
        "Total precipitation during the selected period."
    )

    render_kpi(
        row2[1],
        "Rainy Days",
        format_value(rainy_days, " days", decimals=0),
        "#6C5CE7",
        "Number of days with recorded rainfall."
    )

    render_kpi(
        row2[2],
        "Temperature Trend",
        str(temp_trend).title(),
        "#8E44AD",
        "Overall historical temperature trend."
    )

    render_kpi(
        row2[3],
        "Data Completeness",
        format_value(completeness, "%"),
        "#27AE60",
        "Percentage of complete weather records."
    )


def fetch_and_analyze_city(city, start_date, end_date):
    """
    Fetch, clean and analyze weather data for one city.

    This function uses the shared cached weather function, so
    repeat requests for the same city and dates avoid API calls.
    """
    raw_df = get_cached_weather(
        city_name=city.name,
        latitude=city.latitude,
        longitude=city.longitude,
        country=city.country or "",
        start_date=start_date,
        end_date=end_date,
    )

    if raw_df.empty:
        raise ValueError("No weather records available.")

    clean_df = clean_weather_data(raw_df.copy())

    if clean_df.empty:
        raise ValueError("No valid weather records after cleaning.")

    stats = calculate_weather_statistics(clean_df)
    observations = generate_weather_observations(stats)

    data_source = clean_df.attrs.get(
        "source",
        raw_df.attrs.get("source", "Unknown"),
    )

    return {
        "data": clean_df,
        "stats": stats,
        "observations": observations,
        "data_source": data_source,
        "cleaning_summary": clean_df.attrs.get("cleaning_summary", {}),
    }


def generate_city_comparison(selected_cities, start_date, end_date):
    """
    Generate comparison metrics for up to five cities.

    A failure for one city does not stop processing the other
    selected cities. Successful results are retained.
    """
    comparison_rows = []
    city_weather_data = {}
    errors = []

    for city in selected_cities:
        city_label = get_city_label(city)

        try:
            city_result = fetch_and_analyze_city(
                city=city,
                start_date=start_date,
                end_date=end_date,
            )

            stats = city_result["stats"]

            comparison_rows.append({
                "City": city_label,
                "Average Temperature (°C)": stats.get(
                    "average_temperature"
                ),
                "Maximum Temperature (°C)": stats.get(
                    "maximum_temperature"
                ),
                "Minimum Temperature (°C)": stats.get(
                    "minimum_temperature"
                ),
                "Average Humidity (%)": stats.get(
                    "average_humidity"
                ),
                "Total Rainfall (mm)": stats.get(
                    "total_rainfall"
                ),
                "Rainy Days": stats.get("rainy_days"),
                "Data Completeness (%)": stats.get(
                    "data_completeness"
                ),
                "Weather Source": city_result["data_source"],
            })

            city_weather_data[city_label] = city_result["data"]

            logger.info(
                "Comparison data prepared for city: %s",
                city_label,
            )

        except Exception as exc:
            logger.exception(
                "Weather comparison failed for city: %s",
                city_label,
            )
            errors.append(f"{city_label}: {exc}")

    return comparison_rows, city_weather_data, errors


def build_daily_comparison_frame(city_weather_data, column):
    """
    Combine one daily weather variable from all cities into a
    date-indexed DataFrame suitable for Streamlit line charts.
    """
    series_list = []

    for city_label, weather_df in city_weather_data.items():
        if column not in weather_df.columns:
            continue

        city_series = weather_df[["date", column]].copy()
        city_series["date"] = pd.to_datetime(
            city_series["date"],
            errors="coerce",
        )
        city_series = city_series.dropna(subset=["date"])
        city_series = city_series.drop_duplicates(
            subset=["date"],
            keep="last",
        )
        city_series = city_series.set_index("date")[column]
        city_series.name = city_label
        series_list.append(city_series)

    if not series_list:
        return pd.DataFrame()

    return pd.concat(series_list, axis=1).sort_index()


# =========================================================
# SIDEBAR: CONFIGURATION
# =========================================================

st.sidebar.header("Weather Report Configuration")


# ---------------------------------------------------------
# Cache management
# ---------------------------------------------------------

if st.sidebar.button(
    "Clear Application Cache",
    use_container_width=True,
):
    st.cache_data.clear()
    st.sidebar.success("Application cache cleared.")


# ---------------------------------------------------------
# City search
# ---------------------------------------------------------

city_query = st.sidebar.text_input(
    "Enter city name",
    placeholder="e.g. Pune, Mumbai, Delhi",
)

if st.sidebar.button(
    "Search City",
    use_container_width=True,
    key="search_city_button",
):
    if not city_query.strip():
        st.sidebar.warning("Please enter a city name.")
    else:
        try:
            with st.spinner("Searching cities..."):
                cities = get_cached_cities(
                    city_query.strip(),
                    count=5,
                )

            st.session_state["city_matches"] = cities

            if cities:
                st.sidebar.success(
                    f"Found {len(cities)} matching locations."
                )
            else:
                st.sidebar.warning("No matching cities found.")

        except Exception as exc:
            logger.exception("City search failed")
            st.sidebar.error(f"City search failed: {exc}")


# ---------------------------------------------------------
# Single-city selection (existing report feature)
# ---------------------------------------------------------

cities = st.session_state.get("city_matches", [])
selected_city = None

if cities:
    selected_city = st.sidebar.selectbox(
        "Select city for individual report",
        options=cities,
        format_func=get_city_label,
        key="single_city_select",
    )


# ---------------------------------------------------------
# Multi-city selection
# ---------------------------------------------------------

st.sidebar.divider()
st.sidebar.subheader("Multi-City Comparison")
st.sidebar.caption(
    f"Add 2 to {MAX_COMPARISON_CITIES} cities to compare weather."
)

if cities:
    if st.sidebar.button(
        "Add Selected City to Comparison",
        use_container_width=True,
        key="add_comparison_city_button",
    ):
        if selected_city is not None:
            selected_cities = st.session_state["selected_cities"]
            selected_identity = get_city_identity(selected_city)

            already_added = any(
                get_city_identity(city) == selected_identity
                for city in selected_cities
            )

            if already_added:
                st.sidebar.warning("This city is already in the comparison.")
            elif len(selected_cities) >= MAX_COMPARISON_CITIES:
                st.sidebar.warning(
                    f"You can compare a maximum of "
                    f"{MAX_COMPARISON_CITIES} cities."
                )
            else:
                selected_cities.append(selected_city)
                st.session_state["selected_cities"] = selected_cities
                st.sidebar.success(
                    f"{get_city_label(selected_city)} added."
                )
                st.rerun()

selected_cities = st.session_state["selected_cities"]

if selected_cities:
    st.sidebar.write("**Selected cities**")

    for index, city in enumerate(selected_cities):
        city_col, remove_col = st.sidebar.columns([5, 1])

        city_col.caption(get_city_label(city))

        if remove_col.button(
            "✕",
            key=f"remove_comparison_city_{index}",
            help=f"Remove {city.name}",
        ):
            updated_cities = [
                existing_city
                for current_index, existing_city
                in enumerate(selected_cities)
                if current_index != index
            ]
            st.session_state["selected_cities"] = updated_cities
            st.rerun()

    st.sidebar.caption(
        f"{len(selected_cities)}/{MAX_COMPARISON_CITIES} selected"
    )

    if st.sidebar.button(
        "Clear Selected Cities",
        use_container_width=True,
        key="clear_comparison_cities_button",
    ):
        st.session_state["selected_cities"] = []
        st.session_state["comparison_result"] = None
        st.rerun()
else:
    st.sidebar.caption("No comparison cities selected yet.")


# ---------------------------------------------------------
# Date selection (shared by both features)
# ---------------------------------------------------------

st.sidebar.divider()
st.sidebar.subheader("Historical Date Range")

latest_available_date = date.today() - timedelta(days=5)
default_start_date = latest_available_date - timedelta(days=29)

selected_dates = st.sidebar.date_input(
    "Select date range",
    value=(default_start_date, latest_available_date),
    min_value=date(1981, 1, 1),
    max_value=latest_available_date,
)


# =========================================================
# DATE RANGE VALIDATION
# =========================================================

date_range_valid = (
    isinstance(selected_dates, (tuple, list))
    and len(selected_dates) == 2
)

if date_range_valid:
    start_date, end_date = selected_dates
    date_range_valid = start_date <= end_date


# =========================================================
# GENERATE SINGLE-CITY WEATHER REPORT
# =========================================================

generate_report = st.sidebar.button(
    "Generate Weather Report",
    type="primary",
    use_container_width=True,
    key="generate_weather_report_button",
)

if generate_report:
    if selected_city is None:
        st.sidebar.error("Please search and select a city.")
    elif not date_range_valid:
        st.sidebar.error("Please select a valid start and end date.")
    else:
        try:
            with st.spinner(
                "Fetching weather data and generating analytics..."
            ):
                city_result = fetch_and_analyze_city(
                    city=selected_city,
                    start_date=start_date,
                    end_date=end_date,
                )

                clean_df = city_result["data"]
                stats = city_result["stats"]
                observations = city_result["observations"]
                data_source = city_result["data_source"]
                cleaning_summary = city_result["cleaning_summary"]

                city_filename = safe_filename(selected_city.name)

                chart_dir = (
                    Path("reports")
                    / "charts"
                    / (
                        f"{city_filename}_"
                        f"{start_date}_"
                        f"{end_date}"
                    )
                )

                chart_paths = generate_weather_visualizations(
                    clean_df,
                    output_dir=str(chart_dir),
                )

                pdf_path = (
                    Path("reports")
                    / (
                        f"{city_filename}_"
                        f"{start_date}_"
                        f"{end_date}_weather_report.pdf"
                    )
                )

                report_service = WeatherReportService()
                report_service.generate_pdf(
                    city_name=selected_city.name,
                    country=selected_city.country,
                    start_date=start_date,
                    end_date=end_date,
                    stats=stats,
                    observations=observations,
                    chart_paths=chart_paths,
                    data_source=data_source,
                    output_path=str(pdf_path),
                    cleaning_summary=cleaning_summary,
                )

                st.session_state["weather_result"] = {
                    "data": clean_df,
                    "stats": stats,
                    "observations": observations,
                    "chart_paths": chart_paths,
                    "pdf_path": str(pdf_path),
                    "data_source": data_source,
                    "city": selected_city.name,
                    "country": selected_city.country,
                    "start_date": start_date,
                    "end_date": end_date,
                }

            st.success("Weather report generated successfully!")

        except Exception as exc:
            logger.exception("Unable to generate single-city weather report")
            st.error(f"Unable to generate weather report: {exc}")


# =========================================================
# GENERATE MULTI-CITY COMPARISON
# =========================================================

generate_comparison = st.sidebar.button(
    "Compare Selected Cities",
    use_container_width=True,
    key="generate_city_comparison_button",
)

if generate_comparison:
    selected_cities = st.session_state.get("selected_cities", [])

    if len(selected_cities) < 2:
        st.sidebar.error("Select at least 2 cities for comparison.")
    elif len(selected_cities) > MAX_COMPARISON_CITIES:
        st.sidebar.error(
            f"You can compare a maximum of {MAX_COMPARISON_CITIES} cities."
        )
    elif not date_range_valid:
        st.sidebar.error("Please select a valid start and end date.")
    else:
        try:
            with st.spinner(
                f"Comparing weather across {len(selected_cities)} cities..."
            ):
                rows, weather_data, errors = generate_city_comparison(
                    selected_cities=selected_cities,
                    start_date=start_date,
                    end_date=end_date,
                )

                st.session_state["comparison_result"] = {
                    "results": rows,
                    "weather_data": weather_data,
                    "errors": errors,
                    "start_date": start_date,
                    "end_date": end_date,
                }

            if rows:
                st.success(
                    f"Comparison completed for {len(rows)} "
                    f"of {len(selected_cities)} cities."
                )
            else:
                st.error("No city data could be retrieved.")

        except Exception as exc:
            logger.exception("Multi-city comparison failed")
            st.error(f"Unable to compare cities: {exc}")


# =========================================================
# DISPLAY SINGLE-CITY WEATHER DASHBOARD
# =========================================================

result = st.session_state.get("weather_result")

if result:
    st.divider()

    st.header(
        f"{result['city']}, {result['country'] or ''}"
    )

    st.write(
        f"**Period:** {result['start_date']} to {result['end_date']}"
    )
    st.write(f"**Weather Source:** {result['data_source']}")

    render_dashboard(result["stats"])

    st.divider()
    st.subheader("Key Weather Observations")

    for observation in result["observations"]:
        st.markdown(f"- {observation}")

    st.divider()
    st.subheader("Weather Visualizations")

    chart_paths = result["chart_paths"]

    chart_titles = {
        "temperature_trends": "Temperature Trends",
        "daily_rainfall": "Daily Precipitation",
        "daily_humidity": "Daily Humidity",
        "temperature_rainfall_relationship": (
            "Temperature vs Precipitation"
        ),
        "weather_heatmap": "Weather Conditions Heatmap",
    }

    chart_keys = list(chart_titles.keys())

    for index in range(0, len(chart_keys), 2):
        col1, col2 = st.columns(2)

        first_key = chart_keys[index]

        with col1:
            st.markdown(f"**{chart_titles[first_key]}**")
            st.image(
                chart_paths[first_key],
                use_container_width=True,
            )

        if index + 1 < len(chart_keys):
            second_key = chart_keys[index + 1]

            with col2:
                st.markdown(f"**{chart_titles[second_key]}**")
                st.image(
                    chart_paths[second_key],
                    use_container_width=True,
                )

    with st.expander("View Historical Weather Records"):
        st.dataframe(
            result["data"],
            use_container_width=True,
            hide_index=True,
        )

    st.divider()
    st.subheader("Download Reports")

    pdf_path = Path(result["pdf_path"])
    download_col1, download_col2 = st.columns(2)

    with download_col1:
        if pdf_path.exists():
            st.download_button(
                label="Download PDF Report",
                data=pdf_path.read_bytes(),
                file_name=pdf_path.name,
                mime="application/pdf",
                type="primary",
                use_container_width=True,
            )
        else:
            st.warning("The generated PDF file is not available.")

    with download_col2:
        csv_data = result["data"].to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Download CSV Data",
            data=csv_data,
            file_name=(
                f"{safe_filename(result['city'])}_"
                f"weather_data.csv"
            ),
            mime="text/csv",
            use_container_width=True,
        )


# =========================================================
# DISPLAY MULTI-CITY COMPARISON DASHBOARD
# =========================================================

comparison = st.session_state.get("comparison_result")

if comparison:
    st.divider()
    st.header("🌍 Multi-City Weather Comparison")

    st.write(
        f"**Period:** {comparison['start_date']} "
        f"to {comparison['end_date']}"
    )

    comparison_rows = comparison["results"]
    city_weather_data = comparison["weather_data"]

    if comparison_rows:
        comparison_df = pd.DataFrame(comparison_rows)

        st.subheader("Weather Statistics Comparison")

        st.dataframe(
            comparison_df,
            use_container_width=True,
            hide_index=True,
        )

        st.subheader("Average Temperature by City")

        average_temperature = comparison_df[
            ["City", "Average Temperature (°C)"]
        ].dropna().set_index("City")

        if not average_temperature.empty:
            st.bar_chart(average_temperature)
        else:
            st.info("Average temperature data is unavailable.")

        st.subheader("Total Rainfall by City")

        total_rainfall = comparison_df[
            ["City", "Total Rainfall (mm)"]
        ].dropna().set_index("City")

        if not total_rainfall.empty:
            st.bar_chart(total_rainfall)
        else:
            st.info("Rainfall data is unavailable.")

        # Daily trends across cities
        st.divider()
        st.subheader("Daily Temperature Trends")

        temperature_comparison = build_daily_comparison_frame(
            city_weather_data,
            "temperature_mean",
        )

        if not temperature_comparison.empty:
            st.line_chart(
                temperature_comparison,
                use_container_width=True,
            )
        else:
            st.info("Daily temperature comparison is unavailable.")

        st.subheader("Daily Humidity Trends")

        humidity_comparison = build_daily_comparison_frame(
            city_weather_data,
            "humidity_mean",
        )

        if not humidity_comparison.empty:
            st.line_chart(
                humidity_comparison,
                use_container_width=True,
            )
        else:
            st.info("Daily humidity comparison is unavailable.")

        st.subheader("Daily Rainfall Trends")

        rainfall_comparison = build_daily_comparison_frame(
            city_weather_data,
            "rainfall",
        )

        if not rainfall_comparison.empty:
            st.line_chart(
                rainfall_comparison,
                use_container_width=True,
            )
        else:
            st.info("Daily rainfall comparison is unavailable.")

        with st.expander("View Individual City Weather Records"):
            for city_label, city_df in city_weather_data.items():
                st.markdown(f"**{city_label}**")
                st.dataframe(
                    city_df,
                    use_container_width=True,
                    hide_index=True,
                )

        comparison_csv = comparison_df.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            label="Download City Comparison CSV",
            data=comparison_csv,
            file_name="multi_city_weather_comparison.csv",
            mime="text/csv",
        )

    if comparison["errors"]:
        st.warning(
            "Some cities could not be processed. "
            "Successful city results are still displayed."
        )

        for error in comparison["errors"]:
            st.write(f"- {error}")


# =========================================================
# EMPTY STATE
# =========================================================

if not result and not comparison:
    st.info(
        "Search for a city, select a historical date range, "
        "and generate a weather report. You can also add "
        "2 to 5 cities to compare their weather conditions."
    )
