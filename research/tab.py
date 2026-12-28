"""アプリの「検証」タブ用データ。今の設定、税・手数料込み。 python research/tab.py"""
import json
from lab import *
from engine.rules import DEFAULTS
N = Mkt("NDX", .0055); B = []
for t, note, d0 in (("2010年2月から", "TQQQの実データ", 20100212), ("2000年3月から", "2010年より前は3倍ETFを合成した推計", 20000327)):
    a = int(np.searchsorted(N.days, d0)); n = len(N.days) - a; e = dict(title=t, note=note, end=int(N.days[-1]), runs=[])
    for k, l, lev, c in (("kinko", "待機金均衡法（今の設定）", 3, dict(mode=3, band=DEFAULTS["kinko_band"])), ("rebal", "年1回50:50に戻すだけ", 3, dict(mode=1)), ("hold", "TQQQを持ち続ける", 3, dict(mode=0, w=1)), ("ndx", "NASDAQ100", 1, dict(mode=0, w=1))):
        o, v = N.curve(a, n, lev, **c); i = list(range(0, n, 21)) + [n - 1]; x = o["net"] / 1e4
        e["runs"].append(dict(k=k, label=l, x=round(x, 2), cagr=round((x ** (252 / n) - 1) * 100, 1), dd=round(o["maxdd"] * 100, 1), underYears=round(o["under"] / 252, 1), curve=[[int(N.days[a + j]), round(v[j] / 1e4, 4)] for j in i])); print(t, l, {q: e["runs"][-1][q] for q in ("x", "cagr", "dd", "underYears")})
    B.append(e)
json.dump(B, open(H.parent / "docs/data/backtest.json", "w"), ensure_ascii=False, separators=(",", ":"), default=float)
