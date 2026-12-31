"""米国上場のAHLトレンドETFなどがYahooで取れるか"""
import requests
from datetime import datetime, timezone
H = {"User-Agent": "Mozilla/5.0 (personal research; low frequency)"}
for q in ("JP90C000R0J2", "Man AHL Trend"):
    r = requests.get("https://query1.finance.yahoo.com/v1/finance/search", params={"q": q, "quotesCount": 10}, headers=H, timeout=30); print("==", q, r.status_code, [(x.get("symbol"), x.get("longname") or x.get("shortname"), x.get("exchange")) for x in r.json().get("quotes", [])] if r.ok else r.text[:100])
for s in ("AHLT", "GLDM", "JPY=X"):
    r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval=1d&range=3y", headers=H, timeout=30); j = r.json()["chart"]["result"]; j = j[0]; t = j["timestamp"]; c = j["indicators"].get("adjclose", [{}])[0].get("adjclose"); print("==", s, r.status_code, j["meta"].get("longName"), len(t)); print("CSV", s, ";".join(f"{datetime.fromtimestamp(a + j['meta'].get('gmtoffset', 0), timezone.utc):%Y%m%d}:{b:.3f}" for a, b in zip(t, c) if b and a > 1723000000))
