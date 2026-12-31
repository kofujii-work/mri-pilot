"""検証用の長期日次データを集める（手動実行だけ）。 python research/fetch.py"""
import csv, sys, time
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine.sources import get

SY = {"NDX": "%5ENDX", "SPX": "%5EGSPC", "N225": "%5EN225", "SOX": "%5ESOX", "IRX": "%5EIRX", "USDJPY": "JPY=X", "TQQQ": "TQQQ", "SOXL": "SOXL", "UPRO": "UPRO", "QLD": "QLD", "QQQ": "QQQ", "GOLD": "GC=F", "GLD": "GLD", "GLDM": "GLDM", "TLT": "TLT", "IEF": "IEF", "TNX": "%5ETNX", "TYX": "%5ETYX", "TMF": "TMF"}
(Path(__file__).parent / "data").mkdir(exist_ok=True)
for name, s in SY.items():
    try:
        now = int(time.time())
        j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval=1d&period1=-315619200&period2={now}").json()["chart"]["result"][0]
        q, off = j["indicators"], j["meta"].get("gmtoffset", 0)
        c = q["quote"][0]["close"]
        a = q.get("adjclose", [{}])[0].get("adjclose") or c
        out = {}
        for t, x, y in zip(j["timestamp"], c, a):
            if x:
                d = datetime.fromtimestamp(t + off, timezone.utc)
                if d.weekday() < 5:
                    out[d.strftime("%Y%m%d")] = (round(x, 5), round(y, 6))
        with (Path(__file__).parent / "data" / f"{name}.csv").open("w", newline="") as f:
            w = csv.writer(f); w.writerow(["date", "close", "adj"]); w.writerows([k, *v] for k, v in sorted(out.items()))
        print(name, len(out), min(out), max(out), j["meta"].get("dataGranularity"))
    except Exception as e:
        print(name, "失敗", repr(e)[:200])
