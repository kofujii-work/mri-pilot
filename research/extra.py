"""損益分岐の成長率、比率、分割リバランス、代表的な資産推移。 python research/extra.py → research/extra.json"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from robust import *
X = {}
print("## 成長率ごとの勝率（NDXに勝つ割合 / 中央値）"); X["growth"] = {}
for g in (0, .03, .05, .08, .10, .12, .14, .16):
    t = boot(N, g, 1500, seed=7); X["growth"][g] = {k: {a: t[k][a] for a in ("med", "p10", "loss", "win", "dd")} for k in ("ndx", "app", "app_b15", "cal252", "w33")}
    print(g, {k: (v["med"], v["win"]) for k, v in X["growth"][g].items()})
print("## 比率（年1回） 並べ替え"); 
save = dict(ALL)
def bootw(ws, paths=2000):
    global ALL
    import robust
    out = {}
    n = len(N.days) - 1; g = default_rng(3); T = 5040; A = {w: np.zeros(paths, R) for w in ws}; mon = (np.arange(T) // 21).astype("i4"); yr = (np.arange(T) // 252).astype("i4"); z = np.zeros(T, "i1"); e = np.zeros(T, "i4")
    for p in range(paths):
        j = g.random(T) < 1 / 126; j[0] = True; s = g.integers(0, n, T); a = np.maximum.accumulate(np.where(j, np.arange(T), 0)); idx = (s[a] + np.arange(T) - a) % n + 1
        r, c = N.lev[3][idx].copy(), N.cash[idx].copy()
        for w in ws: cc = cfg(mode=1, period=252, w=w / 100); L.sim(T, ptr(r), ptr(c), ptr(z), ptr(e), ptr(mon), ptr(yr), C.byref(cc), C.c_void_p(A[w].ctypes.data + p * R.itemsize), None)
    for w in ws:
        x = A[w]["net"] / 1e4; out[w] = dict(med=r2((np.median(x) ** .05 - 1) * 100), p10=r2((np.percentile(x, 10) ** .05 - 1) * 100), loss=r2(np.mean(x < 1) * 100), dd=r2(np.median(A[w]["maxdd"]) * 100), ddw=r2(np.percentile(A[w]["maxdd"], 5) * 100))
    return out
X["weight"] = bootw((20, 30, 40, 50, 60, 70, 80))
for w, v in X["weight"].items(): print(w, v)
print("## 年1回を4回に分けて別々の日に"); X["tranche"] = {}
for y0 in (1987, 1995, 1999, 2005):
    st = np.array([i for i, d in enumerate(N.days) if d // 10000 == y0 and i + 5040 <= len(N.days)]); b = N.run(st, 5040, 1, mode=0, w=1)["net"]
    one = N.run(st, 5040, 3, mode=1)["net"] / b; four = sum(N.run(st, 5040, 3, mode=1, period=252, offset=o or 252, cash0=2500, cap=5.5)["net"] for o in (0, 63, 126, 189)) / b
    X["tranche"][y0] = [[r2(np.percentile(v, q)) for q in (5, 50, 95)] for v in (one, four)]; print(y0, X["tranche"][y0])
print("## 2010年以降に始めた10年"); t, _ = table(N, 10, KEY, 20100301); X["recent"] = t; show(t, f=("med", "worst", "win", "dd", "ddw", "tr"))
X["curves"] = {}
for nm_, d0 in (("1985", 19851002), ("2000", 20000327), ("2010", 20100212)):
    a = int(np.searchsorted(N.days, d0)); q = {}
    for k in ("ndx", "x3", "app", "app_b15", "cal252"):
        o, v = N.curve(a, len(N.days) - a, ALL[k][0], **ALL[k][1]); q[k] = dict(x=r2(o["net"] / 1e4), dd=r2(o["maxdd"] * 100, 1), cagr=r2(((o["net"] / 1e4) ** (252 / (len(N.days) - a)) - 1) * 100, 1), c=[r2(z / 1e4, 4) for z in v[::42]] + [r2(v[-1] / 1e4, 4)])
    X["curves"][nm_] = dict(d0=int(N.days[a]), d1=int(N.days[-1]), d=[int(z) for z in N.days[a::42]] + [int(N.days[-1])], r=q); print(nm_, {k: (v["x"], v["cagr"], v["dd"]) for k, v in q.items()})
json.dump(X, open(H / "extra.json", "w"), separators=(",", ":"))
