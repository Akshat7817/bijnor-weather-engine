# src/rule_engine.py
from dataclasses import dataclass
from datetime import datetime
import pytz
from .config import (
    WDThresholds, PulseDelugeThresholds, SubsidenceParadox,
    AxisParallel, Orographic, MoistureThresholds, SEASON_WEIGHTS,
)

IST = pytz.timezone("Asia/Kolkata")

def _in_sector(d, lo, hi):
    if lo <= hi: return lo <= d <= hi
    return d >= lo or d <= hi

def season_of(dt: datetime) -> str:
    m = dt.month
    if m in (12, 1, 2):   return "DJF"
    if m in (3, 4, 5):    return "MAM"
    if m in (6, 7, 8, 9): return "JJAS"
    return "ON"

@dataclass
class RuleResult:
    season: str; scores: dict; weighted: float; suppressors: dict
    final_score: float; probability: float; label: str; narrative: list

def score_wd_trough(f: dict) -> float:
    score = 0.0
    if f["mslp_drop_24h"] >= WDThresholds.mslp_drop_24h_strong: score += 5
    elif f["mslp_drop_24h"] >= WDThresholds.mslp_drop_24h_hPa: score += 3
    if _in_sector(f["wind_dir_850"], *WDThresholds.flow_sector_se): score += 3
    if _in_sector(f["wind_dir_850"], *WDThresholds.flow_sector_sw): score += 2
    if abs(f["gradient_hari"]) >= 1.0: score += 2
    return min(10.0, score)

def score_pulse_deluge(f: dict) -> float:
    p = PulseDelugeThresholds; score = 0.0
    if f["mucape"] >= p.mucape_min: score += 3
    elif f["mucape"] >= p.sbCAPE_grid_min: score += 1.5
    if abs(f["mucin"]) <= p.mucin_abs_max: score += 2
    if f["bulk_shear_0_6"] <= p.shear_0_6km_max_ms: score += 2.5
    if f["pwat_mm"] >= p.pwat_min_mm: score += 1.5
    if f["lifted_index"] <= p.lifted_index_max: score += 1.0
    if f["omega700"] <= p.omega700_max_pas: score += 1.0
    return min(10.0, score)

def score_orographic(f: dict) -> float:
    o = Orographic; score = 0.0
    if _in_sector(f["wind_dir_850"], *o.inflow_dir):
        score += 3
        if o.inflow_speed_min <= f["wind_spd_850"] <= o.inflow_speed_max: score += 3
    if f["omega700"] < -0.05: score += 3
    if f["pwat_mm"] >= 60: score += 1
    return min(10.0, score)

def score_moisture(f: dict, season: str) -> float:
    m = MoistureThresholds; td = f["td"]
    if season == "JJAS":
        if td >= m.td_monsoon_extreme_c: return 10.0
        if td >= m.td_monsoon_heavy_c: return 7.0
        if td >= 23: return 4.0
    elif season == "MAM": return 8.0 if td >= m.td_premonsoon_c else 2.0
    elif season == "DJF": return 8.0 if td >= m.td_winter_wd_c else 2.0
    return 5.0 if td >= 18 else 2.0

def score_premonsoon_cape(f: dict) -> float:
    score = 0.0
    if f["mucape"] >= 2000: score += 4
    if f["bulk_shear_0_6"] >= 12: score += 4
    if f["lifted_index"] <= -4: score += 2
    return min(10.0, score)

def apply_suppressors(f: dict):
    mult = 1.0; fired = {}; notes = []
    if f["omega700_max"] >= SubsidenceParadox.omega700_strong_suppress_pas:
        mult *= SubsidenceParadox.suppress_factor
        fired["subsidence_paradox_strong"] = True
        notes.append(f"SUBSIDENCE PARADOX (strong): omega700 max = +{f['omega700_max']:.2f}")
    elif f["omega700_max"] >= SubsidenceParadox.omega700_suppress_pas:
        mult *= 0.15; fired["subsidence_paradox"] = True
        notes.append(f"SUBSIDENCE: omega700 max = +{f['omega700_max']:.2f}")
    if _in_sector(f["wind_dir_850"], AxisParallel.dir_min, AxisParallel.dir_max) \
            and f["omega700"] >= AxisParallel.omega700_neutral_pas:
        mult *= AxisParallel.penalty_factor; fired["axis_parallel"] = True
        notes.append("Axis-parallel 115-122 deg flow")
    if f["rh2m"] < 40 and f["td"] < 12:
        mult *= 0.3; fired["dry_slot"] = True; notes.append("Dry boundary layer")
    return mult, fired, notes

def _score_to_prob(s: float) -> float:
    table = [(0, 0.05), (2, 0.20), (4, 0.45), (6, 0.70), (8, 0.88), (10, 0.95)]
    for i in range(len(table) - 1):
        x0, p0 = table[i]; x1, p1 = table[i + 1]
        if x0 <= s <= x1: return p0 + (p1 - p0) * (s - x0) / (x1 - x0)
    return 0.95

def evaluate(features: dict, now: datetime = None) -> RuleResult:
    now = now or datetime.now(IST); season = season_of(now); w = SEASON_WEIGHTS[season]
    components = {}
    if season == "DJF":
        components["wd_trough"] = score_wd_trough(features)
        components["mslp_drop"] = min(10.0, features["mslp_drop_24h"] * 2)
        components["moist_advect"] = score_orographic(features)
        components["td"] = score_moisture(features, season)
    elif season == "MAM":
        components["cape"] = score_premonsoon_cape(features)
        components["shear"] = min(10.0, features["bulk_shear_0_6"])
        components["wd_trough"] = score_wd_trough(features)
        components["td"] = score_moisture(features, season)
    elif season == "JJAS":
        components["pulse"] = score_pulse_deluge(features)
        components["orographic"] = score_orographic(features)
        components["synoptic"] = score_wd_trough(features)
        components["moisture"] = score_moisture(features, season)
    else:
        components["wd_trough"] = score_wd_trough(features)
        components["recurving_lpa"] = score_orographic(features)
        components["moist_advect"] = score_moisture(features, season)
        components["td"] = score_moisture(features, season)

    weighted = sum(w[k] * components[k] for k in components if k in w)
    mult, fired, notes = apply_suppressors(features)
    final_score = weighted * mult; prob = _score_to_prob(final_score)

    if prob < 0.25: label = "Low"
    elif prob < 0.50: label = "Moderate"
    elif prob < 0.75: label = "Heavy"
    else: label = "Extreme / Deluge Watch"

    return RuleResult(
        season=season, scores=components, weighted=weighted, suppressors=fired,
        final_score=final_score, probability=prob, label=label, narrative=notes,
    )
