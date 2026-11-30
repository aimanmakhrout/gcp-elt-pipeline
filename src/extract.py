"""Extract: fetch hourly weather from Open-Meteo and save raw JSON locally."""
import json
import time
from datetime import date, timedelta
from pathlib import Path

import requests

from src.config import City, Settings, get_settings

API_URL = API_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY_VARS = "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m"


def fetch_city(city: City, day: date, settings: Settings) -> dict:
    params = {
        "latitude": city.lat,
        "longitude": city.lon,
        "hourly": HOURLY_VARS,
        "start_date": day.isoformat(),
        "end_date": day.isoformat(),
        "timezone": "Africa/Casablanca",
    }
    for attempt in range(1, settings.http_retries + 1):
        try:
            resp = requests.get(API_URL, params=params, timeout=settings.http_timeout)
            if resp.status_code < 500:
                resp.raise_for_status()  # 4xx: our mistake, fail now (no retry)
                return resp.json()       # 200: success
            print(f"[{city.name}] attempt {attempt}: server error {resp.status_code}")
        except (requests.ConnectionError, requests.Timeout) as err:
            print(f"[{city.name}] attempt {attempt}: {err}")
        if attempt < settings.http_retries:
            time.sleep(2 ** attempt)
    raise RuntimeError(f"[{city.name}] failed after {settings.http_retries} attempts")


def save_raw(city: City, day: date, payload: dict, settings: Settings) -> Path:
    folder = settings.local_raw_dir / f"date={day.isoformat()}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{city.name.lower()}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def extract_all(day: date, settings: Settings) -> list[Path]:
    paths = []
    for city in settings.cities:
        payload = fetch_city(city, day, settings)
        payload["city"] = city.name  # the API does not return the city name
        path = save_raw(city, day, payload, settings)
        print(f"[{city.name}] saved {path}")
        paths.append(path)
    return paths


if __name__ == "__main__":
    yesterday = date.today() - timedelta(days=1)
    extract_all(yesterday, get_settings())