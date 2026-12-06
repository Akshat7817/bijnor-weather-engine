# src/main.py
import logging
from datetime import datetime
import pytz
from .fetcher import fetch_all
from .features import build_features
from .rule_engine import evaluate
from .report import render_report, LABEL_HI
from .notify import send_whatsapp

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)
IST = pytz.timezone("Asia/Kolkata")

def main():
    snapshot = fetch_all()
    features = build_features(snapshot)
    result = evaluate(features)
    final_prob = result.probability

    render_report(features, result, final_prob, snapshot=snapshot)
    
    page_link = "https://Akshat7817.github.io/bijnor-weather-engine/"
    now_ist = datetime.now(IST).strftime("%d %b %Y, %H:%M")
    label_hi = LABEL_HI.get(result.label, result.label)
    
    msg = (
        f"🌦️ *बिजनौर मौसम रिपोर्ट* — {now_ist} IST\n"
        f"मौसम: {result.season}\n\n"
        f"{label_hi}\n"
        f"भारी बारिश की संभावना: *{final_prob*100:.0f}%*\n\n"
        f"📊 मुख्य संकेत:\n"
        f"• दबाव गिरावट: {features['mslp_drop_24h']:.1f} hPa\n"
        f"• 850 हवा: {features['wind_dir_850']:.0f}° @ {features['wind_spd_850']:.1f} m/s\n"
        f"• MUCAPE: {features['mucape']:.0f} J/kg\n"
        f"• ओसांक: {features['td']:.1f}°C\n\n"
        f"📄 पूरी रिपोर्ट देखें:\n{page_link}"
    )
    send_whatsapp(msg)

if __name__ == "__main__":
    main()
