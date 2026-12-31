"""検証用の長期日次データを集める（手動実行だけ）。 python research/fetch.py"""
import csv, sys, time
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine.sources import get

SY = {"NDX": "%5ENDX", "SPX": "%5EGSPC", "N225": "%5EN225", "SOX": "%5ESOX", "IRX": "%5EIRX", "USDJPY": "JPY=X", "TQQQ": "TQQQ", "SOXL": "SOXL", "UPRO": "UPRO", "QLD": "QLD", "QQQ": "QQQ", "GOLD": "GC=F", "GLD": "GLD", "GLDM": "GLDM", "TLT": "TLT", "IEF": "IEF", "TNX": "%5ETNX", "TYX": "%5ETYX", "TMF": "TMF",
      "DBMF": "DBMF", "KMLM": "KMLM", "CTA": "CTA", "WTMF": "WTMF", "RSST": "RSST", "RYMFX": "RYMFX", "AQMIX": "AQMIX", "AHLPX": "AHLPX", "ABYIX": "ABYIX", "PQTIX": "PQTIX", "ASFYX": "ASFYX", "EQCHX": "EQCHX", "CSAIX": "CSAIX", "BTAL": "BTAL", "GDE": "GDE", "NTSX": "NTSX", "UGL": "UGL"}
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

# 学術データ(AQR)と国内投信の基準価額。取れたものだけ保存
import io, re
import requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}
D = Path(__file__).parent / "data"
B = "https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/"
for n in ("Time-Series-Momentum-Factors-Monthly", "Value-and-Momentum-Everywhere-Factors-Monthly", "Century-of-Factor-Premia-Monthly", "Betting-Against-Beta-Equity-Factors-Monthly"):
    try:
        r = requests.get(B + n + ".xlsx", headers=H, timeout=90); print(n, r.status_code, len(r.content), r.content[:2])
        if r.content[:2] != b"PK": continue
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)
        for ws in wb.worksheets:
            t = re.sub(r"\W+", "_", ws.title)[:30]; rows = [x for x in ws.iter_rows(values_only=True) if any(v is not None for v in x)]
            with (D / f"AQR_{n[:12]}_{t}.csv").open("w", newline="") as f: csv.writer(f).writerows(rows)
            print("  ", t, len(rows))
    except Exception as e: print(n, "失敗", repr(e)[:200])
for isin, code in (("JP90C000QTN0", "89311248"), ("", "")):
    for u in (f"https://toushin-lib.fwg.ne.jp/FdsWeb/FDST030000/csv-file-download?isinCd={isin}&associFundCd={code}", f"https://apl.wealthadvisor.jp/xml/chart/funddata/{code}.xml", f"https://www.sbiam.co.jp/fund/{code}.html"):
        if not code: continue
        try:
            r = requests.get(u, headers=H, timeout=60); print(u, r.status_code, len(r.content), r.content[:200])
            if r.ok: (D / ("FUND_" + code + "_" + re.sub(r"\W+", "_", u)[8:28] + ".txt")).write_bytes(r.content[:3000000])
        except Exception as e: print(u, "失敗", repr(e)[:150])
