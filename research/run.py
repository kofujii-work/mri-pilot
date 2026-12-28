"""検証一式。 python research/run.py → research/results.json"""
import json
from lab import *
N, Q = Mkt("NDX", .0055), 252
MK = {"NDX": N, "SPX": Mkt("SPX", .006), "N225": Mkt("N225", .0055, False), "SOX": Mkt("SOX", .0035)}
OUT = {}
cal = lambda d, **k: dict(mode=1, period=d, **k)
HOLD = {"ndx": (1, dict(mode=0, w=1)), "x2": (2, dict(mode=0, w=1)), "x3": (3, dict(mode=0, w=1))}
APP = {"app": (3, dict(mode=3)), "app_noevent": (3, dict(mode=3, f_event=0)), "app_nomacd": (3, dict(mode=3, f_macd=0)), "app_nocost": (3, dict(mode=3, f_cost=0)),
       "app_nomonth": (3, dict(mode=3, f_month=0)), "app_onlysell": (3, dict(mode=3, f_macd=0, f_month=0, f_cost=0, f_event=0))}
CAL = {f"cal{d}": (3, cal(d)) for d in (1, 5, 21, 63, 126, 252, 504)}; CAL["never"] = (3, dict(mode=0))
BD = (.01, .025, .05, .075, .10, .15, .20, .25, .30)
BAND = {f"band{b * 100:g}": (3, dict(mode=2, band=b)) for b in BD}
KB = {f"app_b{b * 100:g}": (3, dict(mode=3, band=b)) for b in BD}
WT = {f"w{w}": (3, cal(252, w=w / 100)) for w in (20, 30, 33, 40, 50, 60, 70, 80, 100)}
ALL = {**HOLD, **APP, **CAL, **BAND, **KB, **WT}

def table(m, yrs, cfgs, frm=0, to=99999999, **kw):
    n = int(yrs * Q); st = m.month_starts(frm); st = st[(st + n <= len(m.days))]; st = st[m.days[np.minimum(st + n - 1, len(m.days) - 1)] <= to]
    if not len(st): return None, None
    res = {k: m.run(st, n, lev, **{**c, **kw}) for k, (lev, c) in cfgs.items()}
    out = {}
    for k, o in res.items():
        x = o["net"] / o["paid"]; g = (x ** (1 / yrs) - 1) * 100; b = res["ndx"]["net"] / res["ndx"]["paid"]
        out[k] = dict(med=np.median(g), p10=np.percentile(g, 10), worst=g.min(), best=g.max(), mult=np.median(x), minx=x.min(), loss=np.mean(x < 1) * 100, win=np.mean(x > b) * 100,
                      dd=np.median(o["maxdd"]) * 100, ddw=o["maxdd"].min() * 100, under=np.median(o["under"]) / Q, underw=o["under"].max() / Q, tr=np.mean(o["trades"]) / yrs, n=len(st))
        out[k] = {a: round(float(v), 2) for a, v in out[k].items()}
    return out, (res, st)

def show(t, ks=None, f=("med", "p10", "worst", "minx", "loss", "win", "dd", "ddw", "under", "tr")):
    print(f"{'':14s}" + "".join(f"{x:>8s}" for x in f))
    for k in ks or t: print(f"{k:14s}" + "".join(f"{t[k][x]:8.2f}" for x in f))

if __name__ == "__main__":
    for y in (5, 10, 20, 25):
        OUT[f"ndx{y}"], raw = table(N, y, ALL); print(f"\n## NDX {y}年 n={OUT[f'ndx{y}']['app']['n']}"); show(OUT[f"ndx{y}"])
        if y in (10, 20): OUT[f"starts{y}"] = {"d": [int(N.days[i]) for i in raw[1]], **{k: [round(float(v), 2) for v in ((raw[0][k]["net"] / 1e4) ** (1 / y) - 1) * 100] for k in ("app", "cal252", "ndx", "x3", "band20")}}
    # ポストの主張: 25年、年1回、税と費用なし / あり。毎日始めた場合
    n = 25 * Q; st = np.arange(1, len(N.days) - n + 1)
    for nm, kw in (("なし", dict(tax=0, cost=0, integer=0, lag=0)), ("あり", {})):
        a = N.run(st, n, 3, **cal(252), **kw)["net"]; r = {k: round(float(np.mean(a > N.run(st, n, l, **c, **kw)["net"]) * 100), 1) for k, (l, c) in HOLD.items()}
        print("25年 毎日スタート 税費用", nm, len(st), "勝率", r); OUT["claim_" + nm] = {**r, "n": len(st)}
    for y in (10, 15, 20):
        n = y * Q; st = np.arange(1, len(N.days) - n + 1); a = N.run(st, n, 3, **cal(252))["net"]; r = {k: round(float(np.mean(a > N.run(st, n, l, **c)["net"]) * 100), 1) for k, (l, c) in HOLD.items()}; print(y, "年 毎日スタート", r); OUT[f"claim_{y}"] = r
    json.dump(OUT, open(H / "results.json", "w"), separators=(",", ":"))
