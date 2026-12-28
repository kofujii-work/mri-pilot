"""再現性の検証。 python research/robust.py → research/robust.json"""
import json
from run import *
from numpy.random import default_rng
O = {}
r2 = lambda x, d=2: round(float(x), d)
KEY = {k: ALL[k] for k in ("ndx", "x2", "x3", "app", "app_noevent", "app_nomacd", "app_nocost", "app_onlysell", "cal21", "cal63", "cal126", "cal252", "cal504", "band5", "band10", "band20", "band30", "app_b1", "app_b10", "app_b15", "app_b20", "app_b25", "app_b30", "w33")}
F = ("med", "p10", "worst", "loss", "win", "dd", "ddw", "tr")
FAM = {k: v for k, v in ALL.items() if k.startswith(("app_b", "band", "cal")) or k == "app"}; FAM.pop("app_b5")

print("### 1 他の指数 20年")
for n, m in MK.items():
    if n == "NDX": continue
    y = 10 if n == "SOX" else 20
    t, _ = table(m, y, KEY); O[f"oos_{n}"] = t; print(f"\n{n} {y}年 n={t['app']['n']}"); show(t, f=F)
print("\n### 2 日経平均 1989年末から")
m = MK["N225"]; a = int(np.searchsorted(m.days, 19891229)); O["n225_1989"] = {}
for k in ("ndx", "x3", "app", "app_b15", "app_b20", "cal252", "band20", "w33"):
    lev, c = ALL[k]; o, v = m.curve(a, len(m.days) - a, lev, **c); O["n225_1989"][k] = dict(x=r2(o["net"] / 1e4, 3), dd=r2(o["maxdd"] * 100, 1), c=[r2(x / 1e4, 4) for x in v[::63]]); print(k, O["n225_1989"][k]["x"], O["n225_1989"][k]["dd"])

print("\n### 3 順位の再現性（10年・中央値の順位相関）")
def rk(m, frm, to, y=10): t, _ = table(m, y, {**FAM, "ndx": ALL["ndx"]}, frm, to); return {k: t[k]["med"] for k in FAM}
S = {"NDX前半(1985-2005)": rk(N, 0, 20060101), "NDX後半(2006-2026)": rk(N, 20060101, 99999999), "SPX": rk(MK["SPX"], 0, 99999999), "日経": rk(MK["N225"], 0, 99999999), "SOX": rk(MK["SOX"], 0, 99999999)}
rank = lambda d: np.argsort(np.argsort([d[k] for k in FAM])); nm = list(S)
O["rank"] = {a: {b: r2(np.corrcoef(rank(S[a]), rank(S[b]))[0, 1]) for b in nm} for a in nm}
for a in nm: print(a, O["rank"][a])
for a in nm:
    q = sorted(FAM, key=lambda k: -S[a][k]); print(a, "上位5", [(k, S[a][k]) for k in q[:5]], "app順位", q.index("app") + 1, "cal252", q.index("cal252") + 1, "/", len(q))
b = max(FAM, key=lambda k: S[nm[0]][k]); q = sorted(FAM, key=lambda k: -S[nm[1]][k]); O["wf"] = dict(pick=b, rank=q.index(b) + 1, of=len(q), top=q[0]); print("前半の1位を後半で:", O["wf"])

print("\n### 4 開始日の運（同じ1年の252日のどこで始めたか、20年後の差。最高/最低）")
O["luck"] = {}
for y0 in (1987, 1995, 1999, 2005):
    st = np.array([i for i, d in enumerate(N.days) if d // 10000 == y0 and i + 5040 <= len(N.days)]); base = N.run(st, 5040, 1, mode=0, w=1)["net"]; row = {}
    for k in ("app", "app_b15", "app_b20", "app_b30", "cal252", "cal21", "band20", "band30"):
        x = N.run(st, 5040, ALL[k][0], **ALL[k][1])["net"] / base; row[k] = [r2(np.percentile(x, 5)), r2(np.median(x)), r2(np.percentile(x, 95))]
    O["luck"][y0] = row; print(y0, {k: f"{v[0]}〜{v[1]}〜{v[2]}" for k, v in row.items()})

print("\n### 5 金額（10年中央値の年率）")
O["amount"] = {}
for c0 in (500, 1000, 3000, 5000, 10000, 50000, 200000):
    t, _ = table(N, 10, {k: KEY[k] for k in ("ndx", "app", "app_b1", "app_b15", "cal252", "cal21")}, cash0=c0); O["amount"][c0] = {k: t[k]["med"] for k in t}; print(c0, O["amount"][c0])
print("\n### 6 費用と税（20年中央値の年率）")
O["cost"] = {}
for nm_, kw in (("なし", dict(cost=0, tax=0, integer=0)), ("手数料だけ", dict(tax=0)), ("税だけ", dict(cost=0)), ("両方", {}), ("両方・当日約定", dict(lag=0))):
    t, _ = table(N, 20, {k: ALL[k] for k in ("ndx", "app", "app_b15", "app_b30", "cal252", "cal21", "band5")}, **kw); O["cost"][nm_] = {k: t[k]["med"] for k in t}; print(nm_, O["cost"][nm_])
print("\n### 7 積立（初回1000ドル＋毎月500ドル、20年。元本に対する倍率）")
t, _ = table(N, 20, {k: KEY[k] for k in ("ndx", "x2", "x3", "app", "app_b15", "app_b20", "cal252", "cal21", "band20")}, cash0=1000, contrib=500); O["dca"] = {k: {a: t[k][a] for a in ("mult", "minx", "win", "dd")} for k in t}
for k, v in O["dca"].items(): print(k, v)

print("\n### 8 並べ替え（平均126日の塊を抽選、20年、3000本）")
def boot(m, target, paths=3000, days=5040, blk=126, seed=1, frm=0):
    g = default_rng(seed); W = 800; T = W + days; s0 = max(frm, 1); n = len(m.days) - s0; B = {k: ALL[k] for k in ("ndx", "x2", "x3", "app", "app_noevent", "app_nomacd", "app_nocost", "app_onlysell", "cal21", "cal126", "cal252", "band5", "band20", "band30", "app_b1", "app_b10", "app_b15", "app_b20", "app_b30", "w33")}
    mu = np.log1p(m.lev[1][s0:]).mean() * 252; sh = 0 if target is None else (mu - math.log(1 + target)) / 252
    mon = (np.arange(T) // 21).astype("i4"); yr = (np.arange(T) // 252).astype("i4"); res = {k: np.zeros(paths, R) for k in B}
    for p in range(paths):
        jump = g.random(T) < 1 / blk; jump[0] = True; start = g.integers(0, n, T); idx = np.empty(T, int); c = 0
        for i in range(T):
            c = start[i] if jump[i] else (c + 1) % n; idx[i] = c
        idx += s0; rr = {k: np.maximum(-1, m.lev[k][idx] - k * sh) for k in (1, 2, 3)}; cash = m.cash[idx]; ev = np.zeros(T, "i4"); f = m.flag[idx].copy(); L.events(T, ptr(f), ptr(ev))
        gate = np.zeros(T, "i1"); q = np.cumprod(1 + rr[3]); L.gates(T, ptr(q), ptr(mon), ptr(gate))
        A = [x[W:].copy() for x in (cash, gate, ev, mon, yr)]; RR = {k: rr[k][W:].copy() for k in rr}
        for k, (lev, c_) in B.items():
            cc = cfg(**c_); L.sim(days, ptr(RR[lev]), *(ptr(x) for x in A), C.byref(cc), C.c_void_p(res[k].ctypes.data + p * R.itemsize), None)
    out = {}
    for k, o in res.items():
        x = o["net"] / 1e4; y = (x ** (252 / days) - 1) * 100
        out[k] = dict(med=np.median(y), p10=np.percentile(y, 10), worst=np.percentile(y, 5), loss=np.mean(x < 1) * 100, win=np.mean(o["net"] > res["ndx"]["net"]) * 100, dd=np.median(o["maxdd"]) * 100, ddw=np.percentile(o["maxdd"], 5) * 100, tr=o["trades"].mean() / 20, wa=np.mean(o["net"] > res["cal252"]["net"]) * 100, wapp=np.mean(o["net"] > res["app"]["net"]) * 100)
        out[k] = {a: r2(v) for a, v in out[k].items()}
    return out
for nm_, tg in (("過去と同じ", None), ("NDX年8%", .08), ("NDX年5%", .05), ("NDX年0%", .0)):
    t = boot(N, tg, 3000 if tg is None else 1500); O["boot_" + nm_] = t; print("\n" + nm_); show(t, f=("med", "p10", "worst", "loss", "win", "dd", "ddw", "tr", "wa", "wapp"))
json.dump(O, open(H / "robust.json", "w"), separators=(",", ":"), ensure_ascii=False)
