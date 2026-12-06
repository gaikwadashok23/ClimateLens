from config.settings import settings
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
print("Application:", settings.APP_NAME)
print("Weather API:", settings.WEATHER_API_URL)
print("Timeout:", settings.API_TIMEOUT)
print("Retries:", settings.API_MAX_RETRIES)
print("Cache TTL:", settings.CACHE_TTL)