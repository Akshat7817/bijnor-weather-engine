# src/features.py
import numpy as np
import pandas as pd

def _series(df_dict: dict, name: str) -> np.ndarray:
    return np.array(df_dict.get(name, []), dtype=float)

def build_features(snapshot: dict) -> dict:
    bijnor = snapshot.get("Bijnor", {})
    model_data = bijnor.get("ecmwf_ifs025") or bijnor.get("gfs_global") or {}
    if not model_data:
        raise RuntimeError("No Bijnor ECMWF/GFS data in snapshot")

    h = model_data["hourly"]
    time = pd.to_datetime(h["time"])
    now = pd.Timestamp.now(tz="Asia/Kolkata").floor("h")
    mask = (time >= now) & (time <= now + pd.Timedelta(hours=36))
    idx = np.where(mask)[0]
    if len(idx) == 0:
        raise RuntimeError("No forecast hours in window")

    def s(name): return _series(h, name)[idx]

    sp = s("surface_pressure")
    n24 = min(24, len(sp))
    drop_24h = float(sp[0] - np.nanmin(sp[:n24])) if n24 else 0.0

    hari = snapshot.get("Haridwar", {}).get("ecmwf_ifs025", {}).get("hourly")
    grad_hpa = 0.0
    if hari:
        h_sp = _series(hari, "surface_pressure")
        if len(h_sp) > idx[0]: grad_hpa = float(h_sp[idx[0]] - sp[0])

    w850_s, w850_d = s("wind_speed_850hPa"), s("wind_direction_850hPa")
    w500_s, w500_d = s("wind_speed_500hPa"), s("wind_direction_500hPa")

    def uv(speed, direction_deg):
        rad = np.deg2rad(direction_deg)
        return -speed * np.sin(rad), -speed * np.cos(rad)

    u850, v850 = uv(w850_s, w850_d)
    u500, v500 = uv(w500_s, w500_d)
    shear = np.sqrt((u500 - u850) ** 2 + (v500 - v850) ** 2)

    return {
        "sp_now": float(sp[0]), "mslp_drop_24h": drop_24h, "gradient_hari": grad_hpa,
        "td": float(s("dew_point_2m")[0]), "rh2m": float(s("relative_humidity_2m")[0]),
        "t2m": float(s("temperature_2m")[0]), "pwat_mm": float(np.nanmean(s("precipitable_water"))),
        "mucape": float(np.nanmax(s("cape"))), "mucin": float(np.nanmin(s("cin"))),
        "lifted_index": float(np.nanmin(s("lifted_index"))),
        "wind_dir_850": float(w850_d[0]), "wind_spd_850": float(w850_s[0]),
        "wind_dir_500": float(w500_d[0]), "wind_spd_500": float(w500_s[0]),
        "bulk_shear_0_6": float(np.nanmean(shear)),
        "omega700": float(np.nanmin(s("vertical_velocity_700hPa"))),
        "omega700_max": float(np.nanmax(s("vertical_velocity_700hPa"))),
        "omega500": float(np.nanmin(s("vertical_velocity_500hPa"))),
        "z500_m": float(np.nanmean(s("geopotential_height_500hPa"))),
        "model_rain_mm": float(sum(model_data["daily"].get("precipitation_sum", [0]))),
        "cloud_cover": float(np.nanmean(s("cloud_cover"))),
        "forecast_times": [str(t) for t in time[idx[:6]]],
    }
