# src/notify.py
import os, logging, requests
log = logging.getLogger(__name__)
AUTHOR_LINE = "*अक्षत कौशिक — जलवायु विशेषज्ञ*\n"

def send_whatsapp(report_text: str) -> bool:
    phone = os.getenv("CALLMEBOT_PHONE")
    apikey = os.getenv("CALLMEBOT_APIKEY")
    if not phone or not apikey:
        log.warning("CallMeBot secrets missing")
        return False
    if not report_text.startswith("*अक्षत"):
        report_text = f"{AUTHOR_LINE}{report_text}"
    url = "https://api.callmebot.com/whatsapp.php"
    try:
        r = requests.get(url, params={"phone": phone, "text": report_text, "apikey": apikey}, timeout=20)
        return r.status_code == 200
    except Exception:
        return False
