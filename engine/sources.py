"""公開データの取得。1つ失敗しても他は続ける。失敗した項目は store/ の前回値を使い、status に残す。"""
import csv
import io
import json
import re
import time
from datetime import datetime, timezone

import requests

UA = {"User-Agent": "Mozilla/5.0 (personal research; low frequency)", "Accept-Language": "en-US,en;q=0.9"}


def get(url, tries=3, **kw):
    err = None
    for i in range(tries):
        try:
            r = requests.get(url, headers={**UA, **kw.pop("headers", {})}, timeout=40, **kw)
            if r.ok:
                return r
            err = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            err = type(e).__name__
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"{url.split('?')[0]}: {err}")


def _day(s):
    m, d, y = s.split("/")
    return int(y) * 10000 + int(m) * 100 + int(d)


def cboe(name):
    """公式の日次CSV。VIXは {日: (高値, 終値)}、SKEW・SPXは {日: 終値}。"""
    h = {"Origin": "https://www.cboe.com", "Referer": "https://www.cboe.com/"}
    rows = list(csv.reader(io.StringIO(get(f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{name}_History.csv", headers=h).text)))
    out = {}
    for r in rows:
        if r and re.match(r"\d+/\d+/\d{4}$", r[0].strip()):
            v = [float(x) for x in r[1:] if x.strip()]
            out[_day(r[0].strip())] = (v[1], v[3]) if name == "VIX" and len(v) >= 4 else v[-1]
    if len(out) < 100:
        raise RuntimeError(f"{name}: 行が少なすぎる")
    return out


def yahoo(sym, interval="1d", rng="10y"):
    """{日: 分配金調整後終値}, 最新の実勢価格, {日: 実際の終値}, [(分割日, 倍率)]"""
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval={interval}&range={rng}&events=split").json()["chart"]["result"][0]
    q = j["indicators"]
    c = q.get("adjclose", [{}])[0].get("adjclose") or q["quote"][0]["close"]
    off = j["meta"].get("gmtoffset", 0)
    d = lambda t: int(datetime.fromtimestamp(t + off, timezone.utc).strftime("%Y%m%d"))
    pick = lambda xs: {d(t): round(v, 5) for t, v in zip(j["timestamp"], xs) if v}
    sp = sorted((d(x["date"]), x["numerator"] / x["denominator"]) for x in j.get("events", {}).get("splits", {}).values())
    return pick(c), float(j["meta"]["regularMarketPrice"]), pick(q["quote"][0]["close"]), sp


def vix_today():
    """取引時間中のVIX: (日, その日の高値, 現在値)。イベントの早期検知だけに使い、確定値としては保存しない。"""
    m = get("https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX?interval=1d&range=5d").json()["chart"]["result"][0]["meta"]
    day = int(datetime.fromtimestamp(m["regularMarketTime"] + m.get("gmtoffset", 0), timezone.utc).strftime("%Y%m%d"))
    return day, float(m["regularMarketDayHigh"]), float(m["regularMarketPrice"])


def stooq(sym):
    rows = list(csv.DictReader(io.StringIO(get(f"https://stooq.com/q/d/l/?s={sym.lower()}.us&i=d").text)))
    out = {int(r["Date"].replace("-", "")): float(r["Close"]) for r in rows if r.get("Close")}
    if not out:
        raise RuntimeError(f"stooq {sym}: 空")
    return out, out[max(out)], out, []


def etf(sym):
    try:
        return yahoo(sym)
    except Exception:  # noqa: BLE001
        return stooq(sym)


def shiller():
    """Shiller教授の月次表。{yyyymm: (CAPE, E10)}"""
    import xlrd
    urls = []
    try:
        urls = re.findall(r'href="([^"]*ie_data[^"]*\.xls[^"]*)"', get("https://shillerdata.com/").text, re.I)
    except RuntimeError:
        pass
    urls = [u if u.startswith("http") else "https:" + u if u.startswith("//") else "https://shillerdata.com" + u for u in urls]
    err = None
    for u in urls + ["http://www.econ.yale.edu/~shiller/data/ie_data.xls"]:
        try:
            sh = xlrd.open_workbook(file_contents=get(u).content).sheet_by_name("Data")
            head = next(i for i in range(20) if str(sh.cell_value(i, 0)).strip() == "Date")
            col = next(c for c in range(sh.ncols) if str(sh.cell_value(head, c)).strip() in ("CAPE", "P/E10 or"))
            out = {}
            for i in range(head + 1, sh.nrows):
                a, p, c = sh.cell_value(i, 0), sh.cell_value(i, 1), sh.cell_value(i, col)
                if all(isinstance(x, float) for x in (a, p, c)) and c > 0 and a >= 1990:
                    out[round(a * 100)] = (round(c, 3), round(p / c, 4))
            if len(out) > 200:
                return out
        except Exception as e:  # noqa: BLE001
            err = e
    raise RuntimeError(f"Shiller: {err}")
