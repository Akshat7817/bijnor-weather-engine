# src/report.py
from pathlib import Path
from datetime import datetime
import pytz
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from jinja2 import Template
from weasyprint import HTML

IST = pytz.timezone("Asia/Kolkata")
OUT = Path("docs"); OUT.mkdir(exist_ok=True)
TEMPLATES = Path("templates")

SEASON_HI = {"DJF": "सर्दी", "MAM": "गर्मी", "JJAS": "मानसून", "ON": "Post-Monsoon"}
LABEL_HI = {"Low": "कम बारिश", "Moderate": "हल्की-मध्यम बारिश", "Heavy": "भारी बारिश", "Extreme / Deluge Watch": "अत्यधिक बारिश"}
LABEL_CLASS = {"Low": "low", "Moderate": "moderate", "Heavy": "heavy", "Extreme / Deluge Watch": "extreme"}
ADVICE = {"Low": "सामान्य दिन।", "Moderate": "छाता साथ रखें।", "Heavy": "भारी बारिश संभव है, सावधान रहें।", "Extreme / Deluge Watch": "घर से बाहर न निकलें!"}

def build_analysis_hi(features: dict, result) -> list:
    out = []
    wd, ws = features["wind_dir_850"], features["wind_spd_850"]
    out.append(f"850 hPa हवा {wd:.0f}° से {ws:.1f} m/s")
    if features["mucape"] >= 2500: out.append("MUCAPE अधिक है — अचानक तेज बारिश हो सकती है।")
    if features["mslp_drop_24h"] >= 3: out.append(f"दबाव {features['mslp_drop_24h']:.1f} hPa गिरा।")
    return out

def build_suppressors_hi(result) -> list:
    out = []
    if result.suppressors.get("subsidence_paradox"): out.append("Subsidence Paradox लागू।")
    return out

def render_report(features: dict, result, final_prob: float, snapshot: dict = None) -> Path:
    template = Template((TEMPLATES / "report.html.j2").read_text(encoding="utf-8"))
    html = template.render(
        now=datetime.now(IST).strftime("%d %B %Y, %H:%M"),
        season_hi=SEASON_HI.get(result.season, result.season),
        label_hi=LABEL_HI.get(result.label, result.label),
        label_class=LABEL_CLASS.get(result.label, "moderate"),
        prob_pct=f"{final_prob*100:.0f}",
        mslp=f"{features['mslp_drop_24h']:.1f}",
        w850=f"{features['wind_dir_850']:.0f}° / {features['wind_spd_850']:.1f}",
        cape=f"{features['mucape']:.0f}", td=f"{features['td']:.1f}",
        analysis_hi=build_analysis_hi(features, result),
        suppressors=build_suppressors_hi(result), advice=ADVICE.get(result.label, "")
    )
    html_path = OUT / "index.html"
    html_path.write_text(html, encoding="utf-8")
    try: HTML(string=html, base_url=".").write_pdf(str(OUT / "report_latest.pdf"))
    except: pass
    return html_path
