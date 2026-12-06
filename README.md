# 🌦️ ClimateLens – Weather Analytics Platform

A Python-based weather analytics application for historical weather analysis, multi-city comparison, interactive dashboards, PDF reports, and conversational weather forecasting.

## 🚀 Features

- **Historical Weather Analytics:** Temperature, humidity, rainfall, rainy days, and weather trends.
- **Multi-City Comparison:** Compare weather conditions across multiple cities.
- **Forecast Assistant:** Ask questions about upcoming weather using Open-Meteo forecast data.
- **Interactive Dashboard:** Weather KPIs, charts, and visualizations.
- **Caching:** Reduce repeated API requests and improve performance.
- **PDF & CSV Reports:** Generate downloadable weather reports.
- **Unit Testing:** Automated tests using Pytest.
- **Docker Support:** Run the application using Docker Compose.

## 🛠️ Tech Stack

- Python 3.12
- Streamlit
- Pandas, NumPy
- Matplotlib, Seaborn
- Pydantic
- Open-Meteo API, NASA POWER API
- ReportLab
- Pytest
- Docker & Docker Compose
- uv

## 🏗️ Project Structure

```text
flexnfab_weather/
├── app.py
├── forecast_chatbot.py
├── config/
├── schemas/
├── services/
│   ├── providers/
│   ├── analytics_service.py
│   ├── weather_service.py
│   └── report_service.py
├── utils/
├── tests/
├── reports/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── pyproject.toml
└── README.md
```

## ⚙️ Local Setup

Clone the repository:

```bash
git clone <https://github.com/gaikwadashok23/ClimateLens.git>
cd flexnfab_weather
```

Create environment and install dependencies:

```bash
uv venv
uv sync
```

Run the application:

```bash
uv run streamlit run app.py
```

Open: http://localhost:8501

## 🐳 Docker Setup

Build the Docker image:

```bash
docker compose build
```

Start the application:

```bash
docker compose up -d
```

Access: http://localhost:8501

Stop the application:

```bash
docker compose down
```

## 🧪 Run Tests

```bash
uv run pytest -v
```

## 🌐 Weather Data Sources

- [Open-Meteo](https://open-meteo.com/)
- [NASA POWER](https://power.larc.nasa.gov/)

## 👨‍💻 Author

Ashok Gaikwad

Python Developer | Backend Development | GenAI