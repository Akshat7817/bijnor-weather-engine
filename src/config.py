# src/config.py
from dataclasses import dataclass
from typing import Dict, Tuple

BIJNOR = {"name": "Bijnor", "lat": 29.372, "lon": 78.135, "elev_m": 225}
GRID_POINTS = {
    "Bijnor":        (29.372, 78.135),
    "Haridwar":      (29.945, 78.164),
    "Muzaffarnagar": (29.472, 77.708),
    "Dehradun":      (30.317, 78.032),
    "Moradabad":     (28.838, 78.773),
}
TIMEZONE = "Asia/Kolkata"

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
MODELS = ["gfs_global", "ecmwf_ifs025", "icon_global"]

# Valid Open-Meteo variables supported across models
HOURLY_VARS = [
    "temperature_2m", "dew_point_2m", "relative_humidity_2m",
    "surface_pressure", "precipitation", "cloud_cover",
    "wind_speed_10m", "wind_direction_10m",
    "cape",
    "wind_speed_850hPa", "wind_direction_850hPa",
    "wind_speed_500hPa", "wind_direction_500hPa",
    "geopotential_height_500hPa",
    "temperature_850hPa", "temperature_500hPa",
    "relative_humidity_700hPa",
]
DAILY_VARS = ["precipitation_sum", "temperature_2m_max", "temperature_2m_min"]

@dataclass
class WDThresholds:
    trough_lon_min: float = 68.0
    trough_lon_max: float = 75.0
    mslp_drop_24h_hPa: float = 3.0
    mslp_drop_24h_strong: float = 5.0
    flow_sector_se: Tuple[float, float] = (120.0, 150.0)
    flow_sector_sw: Tuple[float, float] = (200.0, 230.0)

@dataclass
class PulseDelugeThresholds:
    mucape_min: float = 2500.0
    sbCAPE_grid_min: float = 900.0
    mucin_abs_max: float = 25.0
    shear_0_6km_max_ms: float = 6.0
    brn_min: float = 45.0
    pwat_min_mm: float = 68.0
    k_index_min: float = 38.0
    total_totals_min: float = 40.0
    lifted_index_max: float = -4.0
    lcl_max_hpa: float = 918.0
    omega700_max_pas: float = 0.10
    peak_hours_ist: Tuple[int, int] = (10, 15)

@dataclass
class SubsidenceParadox:
    omega700_suppress_pas: float = 0.25
    omega700_strong_suppress_pas: float = 0.50
    suppress_factor: float = 0.02

@dataclass
class AxisParallel:
    dir_min: float = 115.0
    dir_max: float = 122.0
    omega700_neutral_pas: float = -0.05
    penalty_factor: float = 0.10

@dataclass
class Orographic:
    inflow_dir: Tuple[float, float] = (130.0, 160.0)
    inflow_speed_min: float = 4.0
    inflow_speed_max: float = 9.0
    gradient_hpa_per_km: float = 0.5

@dataclass
class MoistureThresholds:
    td_monsoon_heavy_c: float = 25.5
    td_monsoon_extreme_c: float = 27.0
    td_premonsoon_c: float = 18.0
    td_winter_wd_c: float = 11.0
    rh700_dryslot_max: float = 40.0

SEASON_WEIGHTS: Dict[str, Dict[str, float]] = {
    "DJF":  {"wd_trough": 0.40, "mslp_drop": 0.25, "moist_advect": 0.20, "td": 0.15},
    "MAM":  {"cape": 0.35, "shear": 0.25, "wd_trough": 0.20, "td": 0.20},
    "JJAS": {"pulse": 0.45, "orographic": 0.25, "synoptic": 0.20, "moisture": 0.10},
    "ON":   {"wd_trough": 0.35, "recurving_lpa": 0.35, "moist_advect": 0.15, "td": 0.15},
}
