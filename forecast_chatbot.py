"""
FlexNfab Weather Forecast Assistant
Standalone Streamlit component using Open-Meteo (no API key required).

Integration:
    from forecast_chatbot import render_forecast_chatbot
    render_forecast_chatbot()
"""

from __future__ import annotations

import html
import re
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
import requests
import streamlit as st


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 15

WEATHER_CODES = {
    0: ("Clear sky", "☀️"),
    1: ("Mainly clear", "🌤️"),
    2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"),
    48: ("Depositing rime fog", "🌫️"),
    51: ("Light drizzle", "🌦️"),
    53: ("Moderate drizzle", "🌦️"),
    55: ("Dense drizzle", "🌧️"),
    56: ("Freezing drizzle", "🌧️"),
    57: ("Heavy freezing drizzle", "🌧️"),
    61: ("Slight rain", "🌦️"),
    63: ("Moderate rain", "🌧️"),
    65: ("Heavy rain", "🌧️"),
    66: ("Freezing rain", "🌧️"),
    67: ("Heavy freezing rain", "🌧️"),
    71: ("Slight snow", "🌨️"),
    73: ("Moderate snow", "🌨️"),
    75: ("Heavy snow", "❄️"),
    77: ("Snow grains", "🌨️"),
    80: ("Rain showers", "🌦️"),
    81: ("Moderate rain showers", "🌧️"),
    82: ("Violent rain showers", "⛈️"),
    85: ("Snow showers", "🌨️"),
    86: ("Heavy snow showers", "❄️"),
    95: ("Thunderstorm", "⛈️"),
    96: ("Thunderstorm with hail", "⛈️"),
    99: ("Heavy thunderstorm with hail", "⛈️"),
}


@st.cache_data(ttl=3600, show_spinner=False)
def geocode_city(city: str) -> dict[str, Any]:
    response = requests.get(
        GEOCODING_URL,
        params={"name": city, "count": 1, "language": "en", "format": "json"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    results = response.json().get("results") or []
    if not results:
        raise ValueError(f"I couldn't find '{city}'. Please check the city name.")
    item = results[0]
    return {
        "name": item["name"],
        "country": item.get("country", ""),
        "admin1": item.get("admin1", ""),
        "latitude": item["latitude"],
        "longitude": item["longitude"],
        "timezone": item.get("timezone", "auto"),
    }


@st.cache_data(ttl=900, show_spinner=False)
def get_forecast(latitude: float, longitude: float, timezone: str) -> pd.DataFrame:
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": ",".join([
            "weather_code",
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_probability_max",
            "precipitation_sum",
            "relative_humidity_2m_mean",
            "wind_speed_10m_max",
        ]),
        "forecast_days": 16,
        "timezone": timezone or "auto",
    }
    response = requests.get(FORECAST_URL, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    daily = response.json().get("daily")
    if not daily or not daily.get("time"):
        raise ValueError("The forecast provider returned no daily forecast data.")

    frame = pd.DataFrame({
        "date": pd.to_datetime(daily["time"]),
        "weather_code": daily.get("weather_code", []),
        "temperature_max": daily.get("temperature_2m_max", []),
        "temperature_min": daily.get("temperature_2m_min", []),
        "rain_probability": daily.get("precipitation_probability_max", []),
        "rainfall": daily.get("precipitation_sum", []),
        "humidity": daily.get("relative_humidity_2m_mean", []),
        "wind_speed": daily.get("wind_speed_10m_max", []),
    })
    return frame


def _weather_label(code: Any) -> tuple[str, str]:
    if pd.isna(code):
        return "Conditions unavailable", "🌡️"
    return WEATHER_CODES.get(int(code), ("Variable conditions", "🌡️"))


def _target_date(question: str) -> date | None:
    q = question.lower()
    today = date.today()

    if "day after tomorrow" in q:
        return today + timedelta(days=2)
    if "tomorrow" in q:
        return today + timedelta(days=1)
    if "today" in q:
        return today

    iso = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", q)
    if iso:
        try:
            return date.fromisoformat(iso.group(1))
        except ValueError:
            return None

    dmy = re.search(r"\b(\d{1,2})[-/](\d{1,2})[-/](20\d{2})\b", q)
    if dmy:
        try:
            return date(int(dmy.group(3)), int(dmy.group(2)), int(dmy.group(1)))
        except ValueError:
            return None

    return None


def _format_number(value: Any, suffix: str = "", digits: int = 1) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{float(value):.{digits}f}{suffix}"


def _answer_question(question: str, city: dict, forecast: pd.DataFrame) -> tuple[str, dict | None]:
    q = question.lower()
    target = _target_date(question)

    if target:
        match = forecast[forecast["date"].dt.date == target]
        if match.empty:
            first = forecast["date"].min().date()
            last = forecast["date"].max().date()
            return (
                f"I can provide forecasts from **{first:%d %b %Y}** to "
                f"**{last:%d %b %Y}**. The date you asked for is outside this forecast window.",
                None,
            )
        row = match.iloc[0]
        label, emoji = _weather_label(row["weather_code"])
        rain_prob = _format_number(row["rain_probability"], "%", 0)
        rain = _format_number(row["rainfall"], " mm")
        humidity = _format_number(row["humidity"], "%", 0)
        wind = _format_number(row["wind_speed"], " km/h")
        answer = (
            f"### {emoji} {target:%A, %d %B %Y} in {city['name']}\n\n"
            f"**{label}.** The forecast indicates a high of "
            f"**{_format_number(row['temperature_max'], '°C')}** and a low of "
            f"**{_format_number(row['temperature_min'], '°C')}**.\n\n"
            f"- Rain probability: **{rain_prob}**\n"
            f"- Expected precipitation: **{rain}**\n"
            f"- Average relative humidity: **{humidity}**\n"
            f"- Maximum wind speed: **{wind}**\n\n"
        )
        if pd.notna(row["rain_probability"]) and row["rain_probability"] >= 50:
            answer += "☔ **Suggestion:** Keep an umbrella handy; the forecast shows a meaningful chance of rain."
        elif pd.notna(row["temperature_max"]) and row["temperature_max"] >= 35:
            answer += "🧴 **Suggestion:** It may be hot. Stay hydrated and limit prolonged midday exposure."
        else:
            answer += "🙂 **Suggestion:** Check the latest forecast before heading out, as conditions can change."
        return answer, row.to_dict()

    if any(word in q for word in ("hottest", "warmest", "maximum temperature")):
        row = forecast.loc[forecast["temperature_max"].idxmax()]
        answer = (
            f"🔥 The warmest forecast day is **{row['date']:%A, %d %B}**, "
            f"with a maximum temperature of **{_format_number(row['temperature_max'], '°C')}**."
        )
        return answer, row.to_dict()

    if any(word in q for word in ("rain", "umbrella", "precipitation", "wet")):
        valid = forecast.dropna(subset=["rain_probability"])
        if valid.empty:
            return "Rain probability data is unavailable in this forecast.", None
        row = valid.loc[valid["rain_probability"].idxmax()]
        return (
            f"🌧️ The highest forecast rain probability is **{_format_number(row['rain_probability'], '%', 0)}** "
            f"on **{row['date']:%A, %d %B}**. Expected precipitation that day is "
            f"**{_format_number(row['rainfall'], ' mm')}**.",
            row.to_dict(),
        )

    if any(word in q for word in ("coldest", "coolest", "minimum temperature")):
        row = forecast.loc[forecast["temperature_min"].idxmin()]
        return (
            f"❄️ The coolest forecast day is **{row['date']:%A, %d %B}**, "
            f"with a minimum temperature of **{_format_number(row['temperature_min'], '°C')}**.",
            row.to_dict(),
        )

    if any(word in q for word in ("week", "7 day", "seven day", "summary", "forecast")):
        next_week = forecast.head(7)
        avg_high = next_week["temperature_max"].mean()
        avg_low = next_week["temperature_min"].mean()
        wet_days = int((next_week["rain_probability"].fillna(0) >= 40).sum())
        return (
            f"Here's your **7-day outlook for {city['name']}**:\n\n"
            f"- Average daytime high: **{_format_number(avg_high, '°C')}**\n"
            f"- Average overnight low: **{_format_number(avg_low, '°C')}**\n"
            f"- Days with at least 40% rain probability: **{wet_days} of 7**\n\n"
            "The forecast chart below shows the daily temperature range.",
            None,
        )

    return (
        "I can help with daily forecasts, rain probability, hottest/coolest days, "
        "and a 7-day outlook. Try one of the suggested questions below.",
        None,
    )


def render_forecast_chatbot() -> None:
    """Render the standalone forecast chatbot section in a Streamlit app."""
    st.markdown(
        """
        <style>
        .fc-hero {
            padding: 25px 27px; border-radius: 20px; margin: 8px 0 18px;
            background: linear-gradient(120deg,#102a43 0%,#174c70 55%,#247ba0 100%);
            color: #fff; border: 1px solid rgba(255,255,255,.12);
        }
        .fc-hero h2 { color:#fff; margin:0 0 6px 0; font-size:27px; }
        .fc-hero p { color:#d8eaf5; margin:0; font-size:14px; }
        .fc-pill { display:inline-block; padding:5px 10px; border-radius:20px;
            background:rgba(255,255,255,.14); color:#e9f7ff; font-size:11px;
            margin-bottom:10px; letter-spacing:.4px; }
        .fc-card { padding:15px 17px; border-radius:15px; min-height:105px;
            background:linear-gradient(145deg,rgba(40,120,170,.12),rgba(40,120,170,.035));
            border:1px solid rgba(100,150,180,.22); }
        .fc-label { font-size:12px; opacity:.72; margin-bottom:8px; }
        .fc-value { font-size:25px; font-weight:700; line-height:1.2; }
        .fc-caption { font-size:11px; opacity:.65; margin-top:5px; }
        </style>
        <div class="fc-hero">
          <span class="fc-pill">LIVE FORECAST · OPEN-METEO</span>
          <h2>🌤️ Weather Assistant</h2>
          <p>Ask about upcoming weather, rainfall, temperature and the best day to plan your activities.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if "fc_messages" not in st.session_state:
        st.session_state.fc_messages = []
    if "fc_city" not in st.session_state:
        st.session_state.fc_city = "Pune"

    left, right = st.columns([3, 1])
    with left:
        city_input = st.text_input(
            "Forecast location",
            value=st.session_state.fc_city,
            placeholder="Enter a city, e.g. Pune",
            key="fc_city_input",
        )
    with right:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        load_city = st.button("Load forecast", use_container_width=True, type="primary")

    if load_city or "fc_location" not in st.session_state:
        if not city_input.strip():
            st.warning("Please enter a city name.")
            return
        try:
            with st.spinner(f"Finding {city_input} and loading its forecast..."):
                location = geocode_city(city_input.strip())
                forecast = get_forecast(
                    location["latitude"], location["longitude"], location["timezone"]
                )
            st.session_state.fc_location = location
            st.session_state.fc_forecast = forecast
            st.session_state.fc_city = location["name"]
            st.session_state.fc_messages = []
        except (requests.RequestException, ValueError, KeyError) as exc:
            st.error(f"Unable to load forecast: {exc}")
            return

    location = st.session_state.get("fc_location")
    forecast = st.session_state.get("fc_forecast")
    if location is None or forecast is None or forecast.empty:
        st.info("Enter a city and load its forecast to get started.")
        return

    city_label = ", ".join(x for x in [location["name"], location.get("admin1"), location.get("country")] if x)
    st.caption(f"📍 {city_label}  ·  Forecast updated {datetime.now():%d %b %Y, %H:%M}")

    today_row = forecast.iloc[0]
    condition, icon = _weather_label(today_row["weather_code"])
    metrics = [
        ("TODAY'S CONDITION", f"{icon} {condition}", "Current forecast day"),
        ("MAX TEMPERATURE", _format_number(today_row["temperature_max"], "°C"), "Expected daytime high"),
        ("MIN TEMPERATURE", _format_number(today_row["temperature_min"], "°C"), "Expected overnight low"),
        ("RAIN PROBABILITY", _format_number(today_row["rain_probability"], "%", 0), "Maximum probability today"),
    ]
    cols = st.columns(4)
    for col, (label, value, caption) in zip(cols, metrics):
        safe_label = html.escape(label)
        safe_value = html.escape(str(value))
        safe_caption = html.escape(caption)
        col.markdown(
            f'<div class="fc-card"><div class="fc-label">{safe_label}</div>'
            f'<div class="fc-value">{safe_value}</div>'
            f'<div class="fc-caption">{safe_caption}</div></div>',
            unsafe_allow_html=True,
        )

    st.markdown("#### 💬 Ask your Weather Assistant")
    st.caption("Ask about tomorrow, a date within the next 16 days, rain chances, or the weekly outlook.")

    suggestions = [
        "Will it rain tomorrow?",
        "What will the weather be tomorrow?",
        "Which day will be hottest?",
        "Give me a 7-day forecast",
    ]
    suggestion_cols = st.columns(4)
    for col, prompt in zip(suggestion_cols, suggestions):
        if col.button(prompt, key=f"fc_suggest_{prompt}", use_container_width=True):
            st.session_state.fc_pending_question = prompt

    chat_area = st.container(height=330, border=True)
    with chat_area:
        if not st.session_state.fc_messages:
            st.markdown(
                f"👋 **Hello! I'm your weather assistant for {location['name']}.** "
                "Ask me about the forecast and I'll retrieve the latest available data."
            )
        for message in st.session_state.fc_messages:
            with st.chat_message(message["role"], avatar="🧑" if message["role"] == "user" else "🌤️"):
                st.markdown(message["content"])

    prompt = st.chat_input(f"Ask about the weather in {location['name']}...")
    if "fc_pending_question" in st.session_state:
        prompt = st.session_state.pop("fc_pending_question")

    if prompt:
        st.session_state.fc_messages.append({"role": "user", "content": prompt})
        answer, _ = _answer_question(prompt, location, forecast)
        st.session_state.fc_messages.append({"role": "assistant", "content": answer})
        st.rerun()

    st.markdown("#### 📅 7-day forecast")
    chart_df = forecast.head(7).set_index("date")[["temperature_max", "temperature_min"]]
    chart_df.columns = ["Maximum temperature (°C)", "Minimum temperature (°C)"]
    st.line_chart(chart_df, use_container_width=True, height=250)

    display = forecast.head(7).copy()
    display["Day"] = display["date"].dt.strftime("%a, %d %b")
    display["Condition"] = display["weather_code"].apply(
        lambda code: f"{_weather_label(code)[1]} {_weather_label(code)[0]}"
    )
    display = display[[
        "Day", "Condition", "temperature_max", "temperature_min",
        "rain_probability", "rainfall", "humidity", "wind_speed"
    ]].rename(columns={
        "temperature_max": "High °C",
        "temperature_min": "Low °C",
        "rain_probability": "Rain chance %",
        "rainfall": "Rain mm",
        "humidity": "Humidity %",
        "wind_speed": "Wind km/h",
    })
    st.dataframe(display, hide_index=True, use_container_width=True)

    col_a, col_b = st.columns([1, 4])
    with col_a:
        if st.button("Clear chat", use_container_width=True):
            st.session_state.fc_messages = []
            st.rerun()
    with col_b:
        st.caption("Forecasts are estimates, not guarantees. Availability and accuracy vary by location and forecast horizon.")
