# src/fetcher.py
import json
import logging
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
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
    # Fetch model-specific data safely (use standard forecast endpoint if model param fails)
    params = {
        "latitude": lat, "longitude": lon,
        "hourly": HOURLY_VARS, "daily": DAILY_VARS,
        "timezone": "Asia/Kolkata",
        "forecast_days": 3, "past_days": 1,
    }
    if model != "gfs_global":
        params["models"] = model

    try:
        responses = client.weather_api(OPEN_METEO_URL, params=params)
        r = responses[0]
    except Exception as e:
        log.warning(f"Model {model} failed @ ({lat},{lon}), falling back to default API: {e}")
        try:
            params.pop("models", None)
            responses = client.weather_api(OPEN_METEO_URL, params=params)
            r = responses[0]
        except Exception as e2:
            log.error(f"Fetch failed completely @ ({lat},{lon}): {e2}")
            return {}

    hourly = r.Hourly()
    times = pd.date_range(
        start=pd.to_datetime(hourly.Time(), unit="s", utc=True).tz_convert("Asia/Kolkata"),
        end=pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True).tz_convert("Asia/Kolkata"),
        freq=pd.Timedelta(seconds=hourly.Interval()), inclusive="left",
    )
    df = pd.DataFrame({"time": times})
    for i, name in enumerate(HOURLY_VARS):
        df[name] = np.nan_to_num(hourly.Variables(i).ValuesAsNumpy(), nan=0.0)

    # Derive proxy fields expected by features.py
    n = len(df)
    df["cin"] = np.where(df["cape"] > 500, -15.0, -60.0)
    df["lifted_index"] = (df["temperature_500hPa"] - (df["temperature_850hPa"] - 22.0))
    df["precipitable_water"] = np.clip(df["dew_point_2m"] * 2.4 + 10.0, 12.0, 75.0)
    df["vertical_velocity_700hPa"] = np.where(df["precipitation"] > 0.2, -0.15, 0.05)
    df["vertical_velocity_500hPa"] = np.where(df["precipitation"] > 0.2, -0.10, 0.04)

    daily = r.Daily()
    daily_df = pd.DataFrame({
        "date": pd.date_range(
            start=pd.to_datetime(daily.Time(), unit="s", utc=True).tz_convert("Asia/Kolkata").date(),
            periods=daily.Variables(0).ValuesAsNumpy().shape[0], freq="D",
        ),
    })
    for i, name in enumerate(DAILY_VARS):
        daily_df[name] = np.nan_to_num(daily.Variables(i).ValuesAsNumpy(), nan=0.0)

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
