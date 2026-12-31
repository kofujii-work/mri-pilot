"""理由のある候補だけを1985-2005で選び、2006年以降と他市場で採点する。 python research/search.py"""
import json
from multi import *
MK = {"NDX": Mkt("NDX", .0055), "SPX": Mkt("SPX", .006), "N225": Mkt("N225", .0055, False), "SOX": Mkt("SOX", .0035)}
W0 = 320                                             # 助走(移動平均など)
def ma(p, n): c = np.cumsum(np.r_[0, p]); o = np.full(len(p), np.nan); o[n - 1:] = (c[n:] - c[:-n]) / n; return o
class U:
    def __init__(s, m):
        s.m = m; s.p = np.cumprod(1 + m.one); s.n = len(m.days); s.gold = gold(m.days); s.bd = bond(m.days); s.b3 = np.maximum(-1, 3 * s.bd - (2 * (m.rf + .005) + .0095) / 252)
        s.me = np.r_[m.mon[1:] != m.mon[:-1], True]; s.R = np.c_[m.lev[1], m.lev[3], s.gold, s.bd]    # 0:指数 1:3倍 2:金 3:債券
        s.R3 = np.c_[m.lev[1], m.lev[3], s.gold, s.b3]; s.l = np.log1p(m.one)
    def vol(s, n): x = ma(s.l ** 2, n) - ma(s.l, n) ** 2; return np.sqrt(np.maximum(x, 1e-10) * 252)
    def trend(s, n, how):                               # 指数がn日平均の上か
        a = np.nan_to_num(s.p > ma(s.p, n)).astype(float)
        if how == "月":
            o = np.empty(s.n); c = a[0]
            for i in range(s.n): c = a[i] if s.me[i] else c; o[i] = c
            return o
        x = ma(s.p, n); o = np.empty(s.n); c = 0.       # 日: ±2%の遊び
        for i in range(s.n):
            if s.p[i] > x[i] * 1.02: c = 1.
            elif s.p[i] < x[i] * .98: c = 0.
            o[i] = c
        return o
def lev_to_w(L): L = np.clip(L, 0, 3); hi = np.maximum(0, (L - 1) / 2); return np.where(L <= 1, L, 1 - hi), np.where(L <= 1, 0, hi)   # L倍を 指数＋3倍ETF で作る
def T4(u, a=0, b=0, g=0, d=0): return np.c_[tuple(np.broadcast_to(np.asarray(x, float), (u.n,)) for x in (a, b, g, d))].copy()
def ch(T): return np.r_[True, np.abs(np.diff(T, axis=0)).max(1) > 1e-9]
def cands(u):
    o = {}; yr = np.arange(u.n) % 252 == 0; fx = lambda T, R3=False: (T, yr, 9, R3)
    o["指数"] = (T4(u, 1), yr * False, 9, False); o["半々年1回"] = (T4(u, 0, .5), yr, 9, False)
    for n in (100, 150, 200, 250, 300):
        for how in ("月", "日"):
            t = u.trend(n, how)
            for L in (1, 1.5, 2, 3):
                a, b = lev_to_w(np.full(u.n, float(L))); T = T4(u, a * t, b * t); o[f"流れ{n}{how} {L}倍/現金"] = (T, ch(T), .2, False)
            a, b = lev_to_w(np.full(u.n, 2.)); T = T4(u, a * t, b * t, .5 * (1 - t), .5 * (1 - t)); o[f"流れ{n}{how} 2倍/金債券"] = (T, ch(T), .2, False)
    for tg in (.2, .25, .3, .35):
        for n in (20, 60):
            L = np.where(u.me, tg / u.vol(n), np.nan); q = np.where(np.isfinite(L), np.arange(u.n), 0); L = np.nan_to_num(L[np.maximum.accumulate(q)], nan=1.); a, b = lev_to_w(L); T = T4(u, a, b); o[f"荒さ一定{tg*100:.0f}%({n}日)"] = (T, u.me, .15, False)
            t = u.trend(200, "月"); T = T4(u, a * t, b * t); o[f"荒さ一定{tg*100:.0f}%({n}日)＋流れ200"] = (T, u.me, .15, False)
    for w in ((.3, .35, .35), (.4, .3, .3), (.5, .25, .25), (.4, 0, .6), (.4, .6, 0), (.5, .5, 0), (.5, 0, .5), (.6, .3, .1)):
        o[f"分散 3倍{w[0]*100:.0f}債券{w[2]*100:.0f}金{w[1]*100:.0f}"] = fx(T4(u, 0, w[0], w[1], w[2]))
    for w in ((.5, .2, .3), (.4, .2, .4), (.55, 0, .45), (.35, .3, .35)): o[f"分散 3倍株{w[0]*100:.0f}3倍債{w[2]*100:.0f}金{w[1]*100:.0f}"] = fx(T4(u, 0, w[0], w[1], w[2]), True)
    t = u.trend(200, "月")
    for w in ((.5, .25), (.6, .2), (.4, .3)): T = T4(u, 0, w[0] * t, w[1] + w[0] * (1 - t) / 2, 1 - w[0] - w[1] + w[0] * (1 - t) / 2); o[f"分散＋流れ200 3倍{w[0]*100:.0f}金{w[1]*100:.0f}"] = (T, ch(T) | yr, .15, False)
    lg, lb, lc = np.log1p(u.gold), np.log1p(u.bd), np.log1p(u.m.cash); mo = lambda x, n: ma(x, n) * n
    for n in (126, 252):
        s_ = np.c_[mo(u.l, n), mo(lg, n), mo(lb, n), mo(lc, n)]; k = np.where(u.me, np.nan_to_num(s_, nan=-9).argmax(1), -1); q = np.where(k >= 0, np.arange(u.n), 0); k = k[np.maximum.accumulate(q)]; k = np.where(k < 0, 3, k)
        for L in (1, 2, 3): a, b = lev_to_w(np.full(u.n, float(L))); T = T4(u, a * (k == 0), b * (k == 0), k == 1, k == 2); o[f"一番強い資産{n//21}か月 株{L}倍"] = (T, ch(T), .2, False)
    return o
def ev(u, c, a, b, **k):
    T, tr, bd, R3 = c; v, cv, t = simw(u.m, u.R3 if R3 else u.R, T, tr, a, b, band=bd, **k); s, x = stats(cv, u.m, a); s["net"] = (v ** (252 / (b - a)) - 1) * 100; s["tr"] = t / ((b - a) / 252); s["mult"] = v; return s, x, cv
if __name__ == "__main__":
    UU = {n: U(m) for n, m in MK.items()}; u = UU["NDX"]; cc = cands(u); cut = int(np.searchsorted(u.m.days, 20060101)); E = u.n
    print("候補数", len(cc)); G = u.gold; res = {}
    for k, c in cc.items(): res[k] = {t: ev(u, c, a, b)[0] for t, a, b in (("前", W0, cut), ("後", cut, E), ("全", W0, E), ("後税なし", cut, E)) if t != "後税なし"}
    def kstat(a, b): v, cv, t = king(u.m, 0, G, a, b); s, x = stats(cv, u.m, a); s["net"] = (v ** (252 / (b - a)) - 1) * 100; s["tr"] = t / ((b - a) / 252); return s
    res["今のアプリ"] = {"前": kstat(W0, cut), "後": kstat(cut, E), "全": kstat(W0, E)}
    f = lambda s: f"手取年率{s['net']:5.1f} SR{s['sr']:.2f} 下落{s['dd']:4.0f} 売買{s['tr']:.0f}"
    pr = lambda k: print(f"{k:24s} | 前 {f(res[k]['前'])} | 後 {f(res[k]['後'])} | 全 {f(res[k]['全'])}")
    for k in ("指数", "今のアプリ", "半々年1回"): pr(k)
    ap, ix = res["今のアプリ"], res["指数"]
    q = [k for k in cc if res[k]["前"]["net"] >= ap["前"]["net"] and res[k]["前"]["sr"] > ix["前"]["sr"]]; print("\n前半で条件(手取りがアプリ以上, SRが指数超)を満たした数", len(q)); print("そのうち後半でも満たす", [k for k in q if res[k]["後"]["net"] >= ap["後"]["net"] and res[k]["後"]["sr"] > ix["後"]["sr"]])
    print("後半: アプリ以上", sum(res[k]["後"]["net"] >= ap["後"]["net"] for k in q), " 指数の手取り超", sum(res[k]["後"]["net"] > ix["後"]["net"] for k in q), " SR指数超", sum(res[k]["後"]["sr"] > ix["後"]["sr"] for k in q))
    nt = {k: {t: ev(u, c, a, b, tax=0., cost=0.)[0] for t, a, b in (("前", W0, cut), ("後", cut, E), ("全", W0, E))} for k, c in cc.items()}; print("\n税と手数料なしでSRが指数を超える数 前", sum(nt[k]["前"]["sr"] > nt["指数"]["前"]["sr"] for k in cc), "後", sum(nt[k]["後"]["sr"] > nt["指数"]["後"]["sr"] for k in cc), "全", sum(nt[k]["全"]["sr"] > nt["指数"]["全"]["sr"] for k in cc), "指数SR", {t: round(v["sr"], 2) for t, v in nt["指数"].items()})
    for k in sorted(cc, key=lambda k: -nt[k]["全"]["sr"])[:8]: print("   税なし", k, {t: (round(v["net"], 1), round(v["sr"], 2), round(v["dd"])) for t, v in nt[k].items()})
    print("\n前半SR上位12"); [pr(k) for k in sorted(cc, key=lambda k: -res[k]["前"]["sr"])[:12]]
    print("\n前半で条件を満たし手取り上位12"); [pr(k) for k in sorted(q, key=lambda k: -res[k]["前"]["net"])[:12]]
    print("\n後知恵: 後半で両方満たすもの"); z = [k for k in cc if res[k]["後"]["net"] >= ap["後"]["net"] and res[k]["後"]["sr"] > ix["後"]["sr"]]; [pr(k) for k in z]
    print("\n後知恵: 全期間で両方満たすもの", sum(1 for k in cc if res[k]["全"]["net"] >= ap["全"]["net"] and res[k]["全"]["sr"] > ix["全"]["sr"])); [pr(k) for k in sorted((k for k in cc if res[k]["全"]["net"] >= ap["全"]["net"] and res[k]["全"]["sr"] > ix["全"]["sr"]), key=lambda k: -res[k]["全"]["sr"])[:15]]
    x = [res[k]["前"]["sr"] for k in cc]; y = [res[k]["後"]["sr"] for k in cc]; r = lambda v: np.argsort(np.argsort(v)); print("\nSRの前後半の順位相関", np.corrcoef(r(x), r(y))[0, 1].round(2), "手取り", np.corrcoef(r([res[k]['前']['net'] for k in cc]), r([res[k]['後']['net'] for k in cc]))[0, 1].round(2))
    top = sorted(q, key=lambda k: -res[k]["前"]["sr"])[:4]; watch = list(dict.fromkeys(["指数", "半々年1回"] + top + ["流れ200月 2倍/現金", "流れ200日 2倍/現金", "流れ200月 3倍/現金", "流れ200月 2倍/金債券", "荒さ一定30%(60日)", "荒さ一定30%(60日)＋流れ200", "分散 3倍50債券25金25", "分散 3倍40債券30金30", "分散 3倍株50 3倍債30金20", "分散＋流れ200 3倍50金25", "一番強い資産12か月 株2倍"])); watch = [k for k in watch if k in cc]
    print("\n他市場（全期間 SPX 1975-, 日経 1970-, SOX）: 手取年率/SR/下落")
    for n, d0 in (("SPX", 19750102), ("N225", 19700105), ("SOX", 19950901)):
        w = UU[n]; c2 = cands(w); a = max(W0, int(np.searchsorted(w.m.days, d0))); v, cv, _ = king(w.m, 0, w.gold, a, w.n); s, _ = stats(cv, w.m, a); print(n, "今のアプリ", round((v ** (252 / (w.n - a)) - 1) * 100, 1), round(s["sr"], 2), round(s["dd"]))
        for k in watch:
            if n == "N225" and ("金" in k or "債" in k or "強い" in k): continue
            s, _, _ = ev(w, c2[k], a, w.n); print(f"    {k:24s} {s['net']:.1f} / {s['sr']:.2f} / {s['dd']:.0f}")
    print("\n10年・20年の全開始月（税込み）指数・アプリに勝つ割合, 中央値, 悪い1割, 下落中央")
    for yv in (10, 20):
        st = [s for s in u.m.month_starts() if s >= W0 and s + yv * 252 <= E][::2]; I = np.array([ev(u, cc["指数"], s, s + yv * 252)[0]["net"] for s in st]); K = np.array([(king(u.m, 0, G, s, s + yv * 252)[0] ** (1 / yv) - 1) * 100 for s in st]); print(yv, "年 n", len(st), "指数 中央", np.median(I).round(1), "悪い1割", np.percentile(I, 10).round(1), "| アプリ", np.median(K).round(1), np.percentile(K, 10).round(1))
        for k in watch[1:]: e = [ev(u, cc[k], s, s + yv * 252)[0] for s in st]; X = np.array([z["net"] for z in e]); print(f"    {k:24s} 中央{np.median(X):.1f} 悪い1割{np.percentile(X,10):.1f} 指数に勝つ{np.mean(X>I)*100:.0f}% アプリに勝つ{np.mean(X>K)*100:.0f}% 下落中央{np.median([z['dd'] for z in e]):.0f}")
    print("\nSR差の偶然性（全期間, 12か月塊3000回, 指数との差）"); g = np.random.default_rng(6); X0 = {k: ev(u, cc[k], W0, E)[1] for k in watch}; T = len(X0["指数"])
    B = {k: [] for k in watch}
    for _ in range(3000):
        i = (g.integers(0, T, T // 12 + 1)[:, None] + np.arange(12)).ravel()[:T] % T; b0 = X0["指数"][i].mean() / X0["指数"][i].std()
        for k in watch: B[k].append((X0[k][i].mean() / X0[k][i].std() - b0) * 12 ** .5)
    for k in watch[1:]: print(f"    {k:24s} {np.percentile(B[k],2.5):+.2f}〜{np.percentile(B[k],97.5):+.2f} 上回る{np.mean(np.array(B[k])>0)*100:.0f}%")
    print("\n期間別 SR/手取年率"); 
    for t, a, b in (("2000-02", 20000327, 20021009), ("2003-07", 20030101, 20071231), ("2008-09", 20080101, 20091231), ("2010-19", 20100101, 20191231), ("2020-26", 20200101, 20261230), ("2022", 20220101, 20221231)):
        ia, ib = int(np.searchsorted(u.m.days, a)), int(np.searchsorted(u.m.days, b)); print(t, {k: round(ev(u, cc[k], ia, ib)[0]["net"], 1) for k in watch}, "アプリ", round((king(u.m, 0, G, ia, ib)[0] ** (252 / (ib - ia)) - 1) * 100, 1))
