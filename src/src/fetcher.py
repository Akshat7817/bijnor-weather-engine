# src/fetcher.py
import json
import logging
from pathlib import Path
from datetime import datetime, timezone

import openmeteo_requests
import pandas as pd
import requests_cache
from retry_requests import retry

from .config import (
    OPEN_METEO_URL, MODELS, HOURLY_VARS, DAILY_VARS, GRID_POINTS,
)

log = logging.getLogger(__name__)
CACHE_DIR = Path("data/cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)

def _client():
    cache_session = requests_cache.CachedSession(
        str(CACHE_DIR / "openmeteo"), expire_after=3600
    )
    retry_session = retry(cache_session, retries=4, backoff_factor=0.3)
    return openmeteo_requests.Client(session=retry_session)

def fetch_point(lat: float, lon: float, model: str) -> dict:
    client = _client()
    params = {
        "latitude": lat, "longitude": lon,
        "hourly": HOURLY_VARS, "daily": DAILY_VARS,
        "models": model, "timezone": "Asia/Kolkata",
        "forecast_days": 3, "past_days": 1,
    }
    try:
        responses = client.weather_api(OPEN_METEO_URL, params=params)
        r = responses[0]
    except Exception as e:
        log.error(f"Fetch failed {model} @ ({lat},{lon}): {e}")
        return {}

    hourly = r.Hourly()
    times = pd.date_range(
        start=pd.to_datetime(hourly.Time(), unit="s", utc=True).tz_convert("Asia/Kolkata"),
        end=pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True).tz_convert("Asia/Kolkata"),
        freq=pd.Timedelta(seconds=hourly.Interval()), inclusive="left",
    )
    df = pd.DataFrame({"time": times})
    for i, name in enumerate(HOURLY_VARS):
        df[name] = hourly.Variables(i).ValuesAsNumpy()

    daily = r.Daily()
    daily_df = pd.DataFrame({
        "date": pd.date_range(
            start=pd.to_datetime(daily.Time(), unit="s", utc=True).tz_convert("Asia/Kolkata").date(),
            periods=daily.Variables(0).ValuesAsNumpy().shape[0], freq="D",
        ),
    })
    for i, name in enumerate(DAILY_VARS):
        daily_df[name] = daily.Variables(i).ValuesAsNumpy()

    return {
        "model": model, "lat": lat, "lon": lon,
        "hourly": df.to_dict(orient="list"),
        "daily": daily_df.to_dict(orient="list"),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }

def fetch_all() -> dict:
    out = {}
    for point_name, (lat, lon) in GRID_POINTS.items():
        out[point_name] = {}
        for model in MODELS:
            log.info(f"Fetching {point_name} / {model}")
            out[point_name][model] = fetch_point(lat, lon, model)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H")
    path = CACHE_DIR / f"snapshot_{stamp}.json"
    path.write_text(json.dumps(out, default=str))
    return out
