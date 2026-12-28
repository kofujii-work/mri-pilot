"""税・頻度・比率・積立の切り分け。 python research/laws.py → research/laws.json"""
import io, contextlib, json
from run import *
from numpy.random import default_rng
X = {}; r2 = lambda v, d=2: round(float(v), d); med = lambda o, y: r2((np.median(o["net"] / o["paid"]) ** (1 / y) - 1) * 100)
NT = dict(tax=0, cost=0, integer=0)
PER = {"毎日": 1, "毎週": 5, "毎月": 21, "3か月": 63, "半年": 126, "1年": 252, "2年": 504, "3年": 756, "5年": 1260}
print("## A 頻度×税×市場 20年 中央値(税費用なし / 手数料だけ / 税だけ / 両方)"); X["freq"] = {}
for n, m in MK.items():
    y = 10 if n == "SOX" else 20; st = m.month_starts(); st = st[st + y * Q <= len(m.days)]; X["freq"][n] = {}
    for k, d in {**PER, "戻さない": 0, "TQQQ100%": -1}.items():
        c = dict(mode=0) if d == 0 else dict(mode=0, w=1) if d < 0 else cal(d)
        X["freq"][n][k] = [med(m.run(st, y * Q, 3, **c, **kw), y) for kw in (NT, dict(tax=0), dict(cost=0, integer=0), {})]
    X["freq"][n]["指数"] = [med(m.run(st, y * Q, 1, mode=0, w=1, **kw), y) for kw in (NT, dict(tax=0), dict(cost=0, integer=0), {})]
    print(n, X["freq"][n])
print("\n## B 分散比 VR(k)=k日収益の分散/(k×1日の分散) 1より大=流れが続く"); X["vr"] = {}
for n, m in MK.items():
    l = np.log1p(m.lev[1][1:]); c = np.r_[0, np.cumsum(l)]; X["vr"][n] = {k: r2(np.var(c[k:] - c[:-k]) / (k * np.var(l))) for k in (5, 21, 63, 126, 252, 504)}; print(n, X["vr"][n])
print("\n## C シャッフル: 塊の長さ別、税費用なしの20年中央値（塊1日=流れを完全に消す）")
def paths(m, blk, n, T, seed):
    g = default_rng(seed); N_ = len(m.days) - 1
    for _ in range(n):
        j = g.random(T) < 1 / blk; j[0] = True; s = g.integers(0, N_, T); a = np.maximum.accumulate(np.where(j, np.arange(T), 0)); yield (s[a] + np.arange(T) - a) % N_ + 1
def boot2(m, blk, cf, n=1500, y=20, seed=5, sh=0, kw=None):
    T = y * Q; mon = (np.arange(T) // 21).astype("i4"); yr = (np.arange(T) // 252).astype("i4"); z = np.zeros(T, "i1"); e = np.zeros(T, "i4"); O = {k: np.zeros(n, R) for k in cf}; kw = kw or {}
    CC = {k: (lev, cfg(**{**c, **kw})) for k, (lev, c) in cf.items()}
    for p, idx in enumerate(paths(m, blk, n, T, seed)):
        cash = m.cash[idx].copy(); rr = {l: np.maximum(-1, m.lev[l][idx] - l * sh).copy() for l in (1, 3)}
        for k, (lev, c) in CC.items(): L.sim(T, ptr(rr[lev]), ptr(cash), ptr(z), ptr(e), ptr(mon), ptr(yr), C.byref(c), C.c_void_p(O[k].ctypes.data + p * R.itemsize), None)
    return O
CF = {"毎日": (3, cal(1)), "毎月": (3, cal(21)), "半年": (3, cal(126)), "1年": (3, cal(252)), "2年": (3, cal(504)), "5年": (3, cal(1260)), "戻さない": (3, dict(mode=0)), "指数": (1, dict(mode=0, w=1)), "TQQQ100%": (3, dict(mode=0, w=1))}
X["shuffle"] = {}
for blk in (1, 21, 126, 252):
    for t, kw in (("なし", NT), ("あり", {})):
        o = boot2(N, blk, CF, kw=kw); X["shuffle"][f"{blk}_{t}"] = {k: med(v, 20) for k, v in o.items()}; print(blk, "税費用", t, X["shuffle"][f"{blk}_{t}"])
print("\n## D 比率 0〜100（年1回、20年）過去"); st = N.month_starts(); st = st[st + 5040 <= len(N.days)]; X["w"] = {}
for w in range(0, 101, 10):
    o = N.run(st, 5040, 3, mode=1, w=w / 100) if w < 100 else N.run(st, 5040, 3, mode=0, w=1); ln = np.array([1]); x = o["net"] / 1e4; b = N.run(st, 5040, 1, mode=0, w=1)["net"]
    g = (x ** .05 - 1) * 100; a = 1 + 0; full = N.curve(1, len(N.days) - 1, 3, **(dict(mode=1, w=w / 100) if w < 100 else dict(mode=0, w=1)))[0]
    X["w"][w] = dict(med=r2(np.median(g)), worst=r2(g.min()), loss=r2(np.mean(x < 1) * 100), win=r2(np.mean(o["net"] > b) * 100), dd=r2(np.median(o["maxdd"]) * 100), ddw=r2(o["maxdd"].min() * 100), full=r2(full["net"] / 1e4)); print(w, X["w"][w])
print("\n## E 最適比率は指数の伸びで変わる（並べ替え126日、税費用込み20年の中央値）")
mu = np.log1p(N.lev[1][1:]).mean() * 252; ar = N.lev[1][1:].mean() * 252; sg = N.lev[1][1:].std() * 252 ** .5; rf = N.rf[1:].mean(); X["base"] = dict(cagr=r2((math.exp(mu) - 1) * 100), vol=r2(sg * 100), rf=r2(rf * 100)); print(X["base"])
WS = (0, 10, 20, 30, 40, 50, 60, 70, 80, 90); X["opt"] = {}
for g in (.03, .06, .08, .10, .12, .14):
    o = boot2(N, 126, {w: (3, cal(252, w=w / 100)) for w in WS} | {"i": (1, dict(mode=0, w=1))}, n=1000, sh=(mu - math.log(1 + g)) / 252)
    q = {w: med(o[w], 20) for w in WS}; p = {w: r2((np.percentile(o[w]["net"] / 1e4, 10) ** .05 - 1) * 100) for w in WS}; b = max(q, key=q.get); th = (math.log(1 + g) + sg ** 2 / 2 - rf - .01) / (3 * sg ** 2)
    X["opt"][g] = dict(med=q, p10=p, best=b, bestp=max(p, key=p.get), idx=med(o["i"], 20), kelly=r2(th * 100, 0)); print(g, "最良", b, "悪い1割で最良", X["opt"][g]["bestp"], "理論", X["opt"][g]["kelly"], q)
print("\n## F 相棒は現金でよいか（税費用なし、年1回、20年窓の中央値 / 最大下落 中央・最悪）")
y10 = {int(r[0][:4]) * 100 + int(r[0][5:7]): float(r[1]) / 100 for r in csv.reader(open("/root/work/y10.csv")) if r[0][:4].isdigit()}; y10.update({k: v / 100 for k, v in {int(r[0]): float(r[1]) for r in list(csv.reader((H.parent / "store/tnx.csv").open()))[1:]}.items() if k not in y10})
mk = sorted(y10); bd = np.zeros(len(N.days))
for a, b in zip(mk, mk[1:]):
    ix = np.where(N.mon == b)[0]
    if len(ix): y0, y1 = y10[a], y10[b]; D_ = (1 - (1 + y1) ** -10) / y1; bd[ix] = ((1 + y0 / 12 - D_ * (y1 - y0)) ** (1 / len(ix))) - 1
def mix(parts, st, n, per=252):
    out = []; dd = []
    A = np.stack([np.log1p(np.maximum(p, -.999)) for _, p in parts]); w = np.array([a for a, _ in parts])
    for s in st:
        v = 1.0; cur = []
        for a in range(s, s + n, per): c = np.exp(np.cumsum(A[:, a:min(a + per, s + n)], 1)); k = v * (w[:, None] * c).sum(0); cur.append(k); v = k[-1]
        q = np.concatenate(cur); out.append(v); dd.append((q / np.maximum.accumulate(np.maximum(q, 1)) - 1).min())
    g = (np.array(out) ** (252 / n) - 1) * 100; return [r2(np.median(g)), r2(g.min()), r2(np.median(dd) * 100), r2(min(dd) * 100)]
X["partner"] = {}
for k, p in {"TQQQ50＋現金50": [(.5, N.lev[3]), (.5, N.cash)], "TQQQ50＋10年国債50": [(.5, N.lev[3]), (.5, bd)], "2倍型75＋現金25": [(.75, N.lev[2]), (.25, N.cash)], "2倍型50＋指数50": [(.5, N.lev[2]), (.5, N.lev[1])], "TQQQ25＋指数75": [(.25, N.lev[3]), (.75, N.lev[1])], "TQQQ33＋現金67": [(1 / 3, N.lev[3]), (2 / 3, N.cash)], "指数100": [(1, N.lev[1])]}.items(): X["partner"][k] = mix(p, st, 5040); print(k, X["partner"][k])
print("\n## G 毎月の積立（月615ドル=10万円、最初の残高なし）年率換算(IRR)")
def irr(x, mths):
    lo, hi = -.05, .1
    lo = np.full(len(x), lo); hi = np.full(len(x), hi)
    for _ in range(60): m = (lo + hi) / 2; f = np.where(np.abs(m) < 1e-9, 1.0, ((1 + m) ** mths - 1) / (np.where(np.abs(m) < 1e-9, 1, m) * mths)); lo = np.where(f < x, m, lo); hi = np.where(f < x, hi, m)
    return ((1 + (lo + hi) / 2) ** 12 - 1) * 100
G = {"指数": (1, dict(mode=0, w=1)), "TQQQ100%": (3, dict(mode=0, w=1)), "半々・売らない(入金で調整)": (3, dict(mode=0, dir=1)), "半々・年1回": (3, cal(252)), "半々・年1回＋入金で調整": (3, cal(252, dir=1)), "半々・毎月": (3, cal(21)), "アプリ±5": (3, dict(mode=3)), "アプリ±15": (3, dict(mode=3, band=.15)), "アプリ±15＋入金で調整": (3, dict(mode=3, band=.15, dir=1)), "今のアプリ": (3, dict(mode=3, band=.15, dir=3)), "TQQQ33・年1回＋入金で調整": (3, cal(252, w=1 / 3, dir=1)), "TQQQ70・年1回＋入金で調整": (3, cal(252, w=.7, dir=1))}
X["dca"] = {}
for y in (5, 10, 20, 30):
    s_ = N.month_starts(); s_ = s_[s_ + y * Q <= len(N.days)]; X["dca"][y] = {"n": len(s_)}; base = None
    for k, (lev, c) in G.items():
        o = N.run(s_, y * Q, lev, cash0=615, contrib=615, **c); x = o["net"] / o["paid"]; i = irr(x, y * 12); base = o["net"] if base is None else base
        X["dca"][y][k] = dict(irr=r2(np.median(i)), worst=r2(i.min()), mult=r2(np.median(x)), minx=r2(x.min()), loss=r2(np.mean(x < 1) * 100), win=r2(np.mean(o["net"] > base) * 100), tr=r2(np.mean(o["trades"]) / y, 1)); 
    print(f"\n{y}年 n={len(s_)}"); [print(f"{k:22s}", v) for k, v in X["dca"][y].items() if k != "n"]
print("\n## H 積立の日経 1989年末〜, 並べ替え積立"); m = MK["N225"]; a = int(np.searchsorted(m.days, 19891229)); X["dcaN"] = {}
for k, (lev, c) in G.items(): o = m.run([a], len(m.days) - a, lev, cash0=615, contrib=615, **c)[0]; X["dcaN"][k] = r2(o["net"] / o["paid"]); 
print(X["dcaN"])
o = boot2(N, 126, G, n=1500, kw=dict(cash0=615, contrib=615)); X["dcaB"] = {k: dict(mult=r2(np.median(v["net"] / v["paid"])), p10=r2(np.percentile(v["net"] / v["paid"], 10)), loss=r2(np.mean(v["net"] < v["paid"]) * 100), win=r2(np.mean(v["net"] > o["指数"]["net"]) * 100)) for k, v in o.items() if "アプリ" not in k}; [print(k, v) for k, v in X["dcaB"].items()]
o = boot2(N, 126, G, n=1500, sh=(mu - math.log(1.08)) / 252, kw=dict(cash0=615, contrib=615)); X["dcaB8"] = {k: dict(mult=r2(np.median(v["net"] / v["paid"])), p10=r2(np.percentile(v["net"] / v["paid"], 10)), loss=r2(np.mean(v["net"] < v["paid"]) * 100), win=r2(np.mean(v["net"] > o["指数"]["net"]) * 100)) for k, v in o.items() if "アプリ" not in k}; print("伸び8%"); [print(k, v) for k, v in X["dcaB8"].items()]
if __name__ == "__main__": json.dump(X, open(H / "laws.json", "w"), ensure_ascii=False, separators=(",", ":"))
