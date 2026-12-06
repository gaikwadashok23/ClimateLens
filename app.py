
import re
from datetime import date, timedelta
from pathlib import Path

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


# --------------------------------------------------
# Application configuration
# --------------------------------------------------

st.set_page_config(
    page_title="FlexNfab Weather Analytics",
    page_icon="🌦️",
    layout="wide",
)

st.title("🌦️ FlexNfab Weather Analytics")
st.caption(
    "Historical weather analysis, visualization and PDF reporting"
)


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def get_city_label(city):
    parts = [city.name]

    if city.admin1:
        parts.append(city.admin1)

    if city.country:
        parts.append(city.country)

    return ", ".join(parts)


def safe_filename(value):
    value = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(value))
    return value.strip("_").lower()


def format_metric(value, suffix=""):
    if value is None:
        return "N/A"

    try:
        if value != value:  # NaN check
            return "N/A"
    except TypeError:
        return "N/A"

    if isinstance(value, (int, float)):
        return f"{value:.2f}{suffix}"

    return f"{value}{suffix}"


def render_dashboard(stats):
    st.subheader("Weather Analytics Summary")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Average Temperature",
        format_metric(stats.get("average_temperature"), " °C"),
    )

    col2.metric(
        "Maximum Temperature",
        format_metric(stats.get("maximum_temperature"), " °C"),
    )

    col3.metric(
        "Minimum Temperature",
        format_metric(stats.get("minimum_temperature"), " °C"),
    )

    col4.metric(
        "Average Humidity",
        format_metric(stats.get("average_humidity"), "%"),
    )

    col5, col6, col7, col8 = st.columns(4)

    col5.metric(
        "Total Precipitation",
        format_metric(stats.get("total_rainfall"), " mm"),
    )

    col6.metric(
        "Rainy Days",
        format_metric(stats.get("rainy_days")),
    )

    col7.metric(
        "Temperature Trend",
        str(stats.get("temperature_trend", "N/A")),
    )

    col8.metric(
        "Data Completeness",
        format_metric(stats.get("data_completeness"), "%"),
    )


# --------------------------------------------------
# City search
# --------------------------------------------------

st.sidebar.header("Weather Report Configuration")

city_query = st.sidebar.text_input(
    "Enter city name",
    placeholder="e.g. Pune, Mumbai, Delhi",
)

if st.sidebar.button("Search City", use_container_width=True):

    if not city_query.strip():
        st.sidebar.warning("Please enter a city name.")

    else:
        geocoding_service = GeocodingService()

        try:
            with st.spinner("Searching for cities..."):
                cities = geocoding_service.search_cities(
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
            st.sidebar.error(f"City search failed: {exc}")

        finally:
            geocoding_service.close()


# --------------------------------------------------
# City selection
# --------------------------------------------------

cities = st.session_state.get("city_matches", [])

selected_city = None

if cities:

    selected_city = st.sidebar.selectbox(
        "Select your city",
        options=cities,
        format_func=get_city_label,
    )


# --------------------------------------------------
# Date selection
# --------------------------------------------------

st.sidebar.subheader("Historical Date Range")

# Historical weather providers may have a reporting delay.
latest_available_date = date.today() - timedelta(days=5)

default_start_date = latest_available_date - timedelta(days=29)

selected_dates = st.sidebar.date_input(
    "Select date range",
    value=(default_start_date, latest_available_date),
    min_value=date(1981, 1, 1),
    max_value=latest_available_date,
)

# --------------------------------------------------
# Fetch weather and generate report
# --------------------------------------------------

if st.sidebar.button(
    "Generate Weather Report",
    type="primary",
    use_container_width=True,
):

    if selected_city is None:
        st.sidebar.error("Please search and select a city.")

    elif not isinstance(selected_dates, (tuple, list)) or len(selected_dates) != 2:
        st.sidebar.error("Please select both start and end dates.")

    else:

        start_date, end_date = selected_dates

        if start_date > end_date:
            st.sidebar.error("Start date cannot be after end date.")

        else:

            weather_service = WeatherService()

            try:
                with st.spinner(
                    "Fetching historical weather and generating analytics..."
                ):

                    # 1. Fetch historical weather data.
                    raw_df = weather_service.fetch_weather(
                        location=selected_city,
                        start_date=start_date,
                        end_date=end_date,
                    )

                    if raw_df.empty:
                        raise ValueError(
                            "No weather records available for this date range."
                        )

                    # 2. Clean weather data.
                    clean_df = clean_weather_data(raw_df)

                    if clean_df.empty:
                        raise ValueError(
                            "No valid weather records after cleaning."
                        )

                    # 3. Calculate statistics.
                    stats = calculate_weather_statistics(clean_df)

                    # 4. Generate observations.
                    observations = generate_weather_observations(stats)

                    # 5. Generate five visualizations.
                    chart_paths = generate_weather_visualizations(
                        clean_df,
                        output_dir="reports/charts",
                    )

                    # 6. Generate PDF report.
                    data_source = clean_df.attrs.get(
                        "source",
                        raw_df.attrs.get("source", "Unknown"),
                    )

                    cleaning_summary = clean_df.attrs.get(
                        "cleaning_summary",
                        {},
                    )

                    city_filename = safe_filename(selected_city.name)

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

                    # Store results for rendering after Streamlit rerun.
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
                st.error(f"Unable to generate weather report: {exc}")

            finally:
                weather_service.close()


# --------------------------------------------------
# Display generated results
# --------------------------------------------------

result = st.session_state.get("weather_result")

if result:

    st.divider()

    st.header(
        f"{result['city']}, {result['country'] or ''}"
    )

    st.write(
        f"**Period:** {result['start_date']} to {result['end_date']}"
    )

    st.write(f"**Data Source:** {result['data_source']}")

    # Summary metrics
    render_dashboard(result["stats"])

    # Observations
    st.subheader("Key Weather Observations")

    for observation in result["observations"]:
        st.markdown(f"- {observation}")

    # Visualizations
    st.divider()
    st.subheader("Weather Visualizations")

    chart_paths = result["chart_paths"]

    chart_titles = {
        "temperature_trends": "Temperature Trends",
        "daily_rainfall": "Daily Precipitation",
        "daily_humidity": "Daily Humidity",
        "temperature_rainfall_relationship":
            "Temperature vs Precipitation",
        "weather_heatmap": "Weather Conditions Heatmap",
    }

    chart_keys = list(chart_titles.keys())

    for index in range(0, len(chart_keys), 2):

        col1, col2 = st.columns(2)

        first_key = chart_keys[index]

        with col1:
            st.markdown(f"**{chart_titles[first_key]}**")
            st.image(chart_paths[first_key], use_container_width=True)

        if index + 1 < len(chart_keys):

            second_key = chart_keys[index + 1]

            with col2:
                st.markdown(f"**{chart_titles[second_key]}**")
                st.image(
                    chart_paths[second_key],
                    use_container_width=True,
                )

    # Weather records
    with st.expander("View Historical Weather Records"):

        st.dataframe(
            result["data"],
            use_container_width=True,
            hide_index=True,
        )

    # Download options
    st.divider()
    st.subheader("Download Reports")

    pdf_file = Path(result["pdf_path"])

    col1, col2 = st.columns(2)

    with col1:
        st.download_button(
            label="Download PDF Report",
            data=pdf_file.read_bytes(),
            file_name=pdf_file.name,
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )

    with col2:
        csv_data = result["data"].to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            label="Download CSV Data",
            data=csv_data,
            file_name="historical_weather_data.csv",
            mime="text/csv",
            use_container_width=True,
        )

else:
    st.info(
        "Search for a city, select a historical date range, "
        "and generate your weather report."
    )
