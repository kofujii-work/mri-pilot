"""株×金×トレンド追随を、国内で100円から買える商品の費用で検証（月次・税・手数料込み）。 python research/stack.py
トレンドは AQR の月次系列を「形」だけ使い、平均を実在ファンド並みに削る(前後半それぞれ金利+3.5%, 荒さ14%)"""
from multi import *
def mon_of(n, c=2):
    p = rd(n, c); m = {}
    for k in sorted(p): m[k // 100] = p[k]
    ks = sorted(m); return {b: m[b] / m[a] - 1 for a, b in zip(ks, ks[1:])}
def aqr():
    T = {}
    for r in csv.reader(open(H / "data/AQR_Time-Series-_TSMOM_Factors.csv")):
        try: T[int(r[0][:10].replace("-", "")[:6])] = float(r[1])
        except (ValueError, IndexError): pass
    return T
class Mon:
    def __init__(s, name="NDX", spread=.0055, prem=.035, tvol=.14, goldadj=0., eqadj=0., real=False, jpy=False, tcorr=None):
        m = s.m = MK[name]; e = np.r_[np.where(m.mon[1:] != m.mon[:-1])[0], len(m.days) - 1]; s.e = e; ym = m.days[e] // 100
        agg = lambda r: np.r_[0, np.diff(np.cumsum(np.log1p(np.maximum(r, -.999)))[e])]; ex = lambda x: np.expm1(x)
        L = {k: ex(agg(m.lev[k]) + (eqadj * k / 12)) for k in (1, 2, 3)}; g = ex(agg(gold(m.days)) + goldadj / 12); rf = ex(agg(m.cash))
        A = aqr(); a = np.array([A.get(int(k), np.nan) for k in ym]); ok = np.isfinite(a); t = np.full(len(ym), np.nan)
        for lo, hi in ((0, 200512), (200600, 999999)):
            z = ok & (ym >= lo) & (ym <= hi); t[z] = (a[z] - a[z].mean()) / a[z].std() * tvol / 12 ** .5 + prem / 12
        s.fund = None; F = [mon_of(n) for n in ("AQMIX", "AHLPX", "ABYIX", "PQTIX", "ASFYX", "DBMF", "KMLM", "CTA", "RYMFX")]; fm = np.array([np.mean([f[int(k)] for f in F if int(k) in f]) if any(int(k) in f for f in F) else np.nan for k in ym]) - rf
        k = np.isfinite(fm); fs = fm / fm[k].std() * tvol / 12 ** .5; fs = np.where(k, fs, np.nan)      # 実在ファンド平均を荒さだけ合わせる(平均は削らない)
        t = np.where(np.isfinite(t), t, fs); t = np.where(np.isfinite(fs), fs, t) if real else t; t = np.where(np.isfinite(t), t, 0)
        c = lambda y: y / 12
        s.ym, s.rf, s.g = ym, rf, g; gf = g - rf - c(.004)                                              # 金先物: 金利分と乗換費用を引く
        fx = np.zeros(len(ym)); rj = rf
        if jpy: U = mon_of("USDJPY", 1); fx = np.array([U.get(int(k), 0.) for k in ym]); rj = np.where(ym < 200001, .004, np.where(ym < 202403, .0005, .004)) / 12
        f = lambda r, q=1.: (1 + r) * (1 + q * fx) - 1
        # 0:指数投信 1:2倍 2:3倍ETF 3:ゴルナス(指数100+金100) 4:トレンド投信 5:金 6:現金
        s.R = np.c_[f(L[1] - c(.002)), f(L[2]), f(L[3]), (1 + f(L[1] - c(.0027))) * (1 + gf) - 1 if False else f(L[1] - c(.0027)) + gf, f(rf + t), f(g - c(.002)), f(rf) if not jpy else rj]
        s.cash = rj if jpy else rf; s.t = t; s.i0 = int(np.searchsorted(ym, 198702))
COST = np.array([0, 0, .00495, 0, 0, 0, 0.])
def port(M, w, starts, n, every=12, phase=None, tax=.20315, contrib=0., cost=COST, curve=False, band=9.):
    """starts: 開始月の配列。毎年 phase か月目に比率を戻す。返り値: 手取り倍率(元本比), 月次資産曲線"""
    w = np.asarray(w, float); st = np.asarray(starts); P, A = len(st), len(w); ph = np.full(P, every - 1) if phase is None else np.asarray(phase); q = np.outer(np.ones(P), w) * (contrib or 1.); paid = np.full(P, contrib or 1.); bas = q * (1 + cost); q0 = q.sum(1); q = q * (1 / (1 + cost)); bas = np.outer(np.ones(P), w) * (contrib or 1.); yg = np.zeros(P); car = np.zeros((P, 3)); wh = np.zeros(P); V = np.empty((n, P)); yr = M.ym // 100
    def settle(x):
        g = x.copy(); 
        for j in range(3): z = np.minimum(car[:, j], np.maximum(g, 0)); g = g - z
        return np.maximum(g, 0) * tax
    for i in range(n):
        t = st + i; q *= 1 + M.R[t]; v = q.sum(1); V[i] = v
        if i:
            c = contrib
            if c:
                T = (v + c)[:, None] * w; sh = np.maximum(T - q, 0); sh /= sh.sum(1, keepdims=True); q += sh * c / (1 + cost); bas += sh * c; paid += c; v = v + c
        do = ((i + 1) % every == (ph + 1) % every) | (np.abs(q / v[:, None] - w).max(1) > band)
        if do.any() and i < n - 1 and (w > 0).sum() > 1:
            T = v[:, None] * w; d = np.where(do[:, None], T - q, 0); f = np.where(d < 0, -d / np.maximum(q, 1e-12), 0); sold = f * q; pr = sold * (1 - cost); yg += (pr - bas * f).sum(1); bas *= 1 - f; q -= sold; x = settle(yg); due = x - wh; wh = x; cash = pr.sum(1) - due; b = np.maximum(d, 0); sb = b.sum(1); k = np.where(sb > 0, cash / np.maximum(sb, 1e-12), 0); neg = k < 0; k = np.maximum(k, 0); q += b * k[:, None] / (1 + cost); bas += b * k[:, None]
        nx = np.minimum(t + 1, len(yr) - 1); ny = yr[nx] != yr[t]
        if ny.any():
            for p in np.where(ny)[0]:
                g = yg[p]
                if g < 0: car[p] = [car[p, 1], car[p, 2], -g]
                else:
                    for j in range(3): z = min(car[p, j], g); car[p, j] -= z; g -= z
                    car[p] = [car[p, 1], car[p, 2], 0]
                yg[p] = wh[p] = 0
    g = yg + (q * (1 - cost) - bas).sum(1); return ((q * (1 - cost)).sum(1) - (settle(g) - wh)) / paid, V
def st(M, V, s):
    r = np.diff(V, axis=0) / V[:-1]; x = np.array([r[:, p] - M.cash[s[p] + 1:s[p] + len(V)] for p in range(V.shape[1])]); dd = (V / np.maximum.accumulate(V, 0) - 1).min(0) * 100; return x.mean(1) / x.std(1) * 12 ** .5, dd, x, x.std(1) * 12 ** .5 * 100
def full(M, w, a, b, **k):                                  # 調整月12通り
    s = np.full(12, a); m, V = port(M, w, s, b - a, phase=np.arange(12), **k); sr, dd, x, vol = st(M, V, s); return (m ** (12 / (b - a)) - 1) * 100, sr, dd, vol
def app(M, a, b, tax=.20315, cost=.00495):                       # 今のアプリ: 開始月を12通りずらす
    o = []
    for k in range(12):
        A, B = M.e[a - 1 + k] if False else M.e[a - 1], M.e[b - 1] + 1
        A = int(np.searchsorted(M.m.days, M.m.days[A])) + k * 2; v, c, _ = king(M.m, 0, gold(M.m.days) if False else np.zeros(len(M.m.days)), A, B, tax=tax, cost=cost); s_, _ = stats(c, M.m, A); o.append(((v ** (252 / (B - A)) - 1) * 100, s_["sr"], s_["dd"], s_["vol"]))
    return [np.array(z) for z in zip(*o)]
MK = {"NDX": Mkt("NDX", .0055), "SPX": Mkt("SPX", .006), "SOX": Mkt("SOX", .0035)}
#        指数 2倍 3倍 ゴルナス トレンド 金 現金
C = {"指数だけ": (1, 0, 0, 0, 0, 0, 0), "3倍50 現金50": (0, 0, .5, 0, 0, 0, .5), "3倍50 金50": (0, 0, .5, 0, 0, .5, 0), "3倍50 トレ50": (0, 0, .5, 0, .5, 0, 0), "3倍50 トレ25 金25": (0, 0, .5, 0, .25, .25, 0), "3倍40 トレ60": (0, 0, .4, 0, .6, 0, 0), "3倍40 トレ30 金30": (0, 0, .4, 0, .3, .3, 0), "3倍40 トレ40 金20": (0, 0, .4, 0, .4, .2, 0), "3倍30 トレ40 金30": (0, 0, .3, 0, .4, .3, 0), "3倍50 トレ20 金20 現金10": (0, 0, .5, 0, .2, .2, .1),
     "ゴル100": (0, 0, 0, 1, 0, 0, 0), "ゴル80 トレ20": (0, 0, 0, .8, .2, 0, 0), "ゴル70 トレ30": (0, 0, 0, .7, .3, 0, 0), "ゴル60 トレ40": (0, 0, 0, .6, .4, 0, 0), "ゴル50 トレ50": (0, 0, 0, .5, .5, 0, 0), "ゴル60 2倍20 トレ20": (0, .2, 0, .6, .2, 0, 0), "ゴル50 3倍20 トレ30": (0, 0, .2, .5, .3, 0, 0), "ゴル40 3倍20 トレ40": (0, 0, .2, .4, .4, 0, 0), "ゴル40 3倍30 トレ30": (0, 0, .3, .4, .3, 0, 0), "ゴル30 3倍30 トレ40": (0, 0, .3, .3, .4, 0, 0), "ゴル60 3倍10 トレ30": (0, 0, .1, .6, .3, 0, 0), "ゴル80 3倍20": (0, 0, .2, .8, 0, 0, 0),
     "2倍100": (0, 1, 0, 0, 0, 0, 0), "2倍70 トレ30": (0, .7, 0, 0, .3, 0, 0), "2倍60 トレ40": (0, .6, 0, 0, .4, 0, 0), "2倍60 トレ20 金20": (0, .6, 0, 0, .2, .2, 0), "2倍60 金40": (0, .6, 0, 0, 0, .4, 0), "2倍50 トレ30 金20": (0, .5, 0, 0, .3, .2, 0), "指数70 トレ30": (.7, 0, 0, 0, .3, 0, 0), "指数60 トレ20 金20": (.6, 0, 0, 0, .2, .2, 0)}
if __name__ == "__main__":
    M = Mon(); a = M.i0; cut = int(np.searchsorted(M.ym, 200601)); E = len(M.ym); print("期間", M.ym[a], M.ym[cut], M.ym[E - 1], "候補", len(C))
    f = lambda z: f"{np.median(z[0]):5.1f}({z[0].min():.0f}-{z[0].max():.0f}) SR{np.median(z[1]):.2f}({z[1].min():.2f}-{z[1].max():.2f}) 下落{np.median(z[2]):.0f} 荒{np.median(z[3]):.0f}"
    R = {k: [full(M, w, x, y) for x, y in ((a, cut), (cut, E), (a, E))] for k, w in C.items()}; R["今のアプリ"] = [app(M, x, y) for x, y in ((a, cut), (cut, E), (a, E))]
    for k, v in R.items(): print(f"{k:22s}| 前 {f(v[0])} | 後 {f(v[1])} | 全 {f(v[2])}")
    md = lambda k, i, j: np.median(R[k][i][j]); q = [k for k in C if md(k, 0, 0) >= md("今のアプリ", 0, 0) - 1 and md(k, 0, 0) > md("指数だけ", 0, 0) and md(k, 0, 1) > md("指数だけ", 0, 1)]
    print("\n前半で合格(指数超・アプリ-1pt以上・SR指数超)", q); print("後半でも合格", [k for k in q if md(k, 1, 0) >= md("今のアプリ", 1, 0) - 1 and md(k, 1, 0) > md("指数だけ", 1, 0) and md(k, 1, 1) > md("指数だけ", 1, 1)])
