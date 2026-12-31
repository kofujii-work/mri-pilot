"""なぜ効くのか・欠点は何か。待機部分の中身だけを替えて、同じ(アプリの)ルールで比べる。 python research/why.py"""
from operate import *
base = D.R.copy(); m1 = m.lev[1] - .002 / 252
RES = {"現金": ((.5, 0, 0), 1), "金だけ": ((.5, .5, 0), 8), "トレンドだけ": ((.5, 0, .5), 8), "金+トレンド": ((.5, .25, .25), 8)}
def idx(a, b): g = np.prod(1 + m1[a + 1:b]); return g - max(0, g - 1) * .20315
def dist(yr):
    n = yr * 252; s = [int(x) for x in D.st if x + n <= E]; o = {"NASDAQ100": np.array([idx(a, a + n) for a in s])}; dd = {"NASDAQ100": np.array([(lambda c: (c / np.maximum.accumulate(c) - 1).min())(np.cumprod(1 + m1[a:a + n])) for a in s])}
    for k, (W, dl) in RES.items(): r = [D.run(a, a + n, W=W, rule=3, delay=dl, phase=i * 21 % 252) for i, a in enumerate(s)]; o[k] = np.array([x[0] for x in r]); dd[k] = np.array([(x[1] / np.maximum.accumulate(x[1]) - 1).min() for x in r])
    return s, o, dd
if __name__ == "__main__":
    for yr in (1, 3, 5, 10, 20):
        s, o, dd = dist(yr); print(f"\n■{yr}年 n={len(s)} 手取り倍率 平均 | 年率 平均/最悪/1割/25%/中央/75%/9割 | 元本割れ% | 現金版に勝つ% NASDAQに勝つ% | 下落の中央・最悪")
        for k, v in o.items(): q = an(v, yr); print(f"  {k:12s} {v.mean():6.2f} | {q.mean():5.1f}/" + "/".join(f"{x:.1f}" for x in np.percentile(q, [0, 10, 25, 50, 75, 90])) + f" | {np.mean(v<1)*100:3.0f} | {np.mean(v>o['現金'])*100:3.0f} {np.mean(v>o['NASDAQ100'])*100:3.0f} | {np.median(dd[k])*100:.0f} {dd[k].min()*100:.0f}")
        if yr == 10:
            c, z, x = an(o["現金"], 10), an(o["金+トレンド"], 10), an(o["NASDAQ100"], 10); lo = c <= np.percentile(c, 10); hi = c >= np.percentile(c, 75); print("  現金版の悪い1割の期間だけ: 現金", c[lo].mean().round(1), "候補", z[lo].mean().round(1), "NDX", x[lo].mean().round(1), "| 良い25%: 現金", c[hi].mean().round(1), "候補", z[hi].mean().round(1), "NDX", x[hi].mean().round(1))
            y = m.days[np.array(s)] // 10000
            for a, b in ((1987, 1991), (1992, 1996), (1997, 2001), (2002, 2006), (2007, 2011), (2012, 2016)): w = (y >= a) & (y <= b); print(f"   開始{a}-{b} n{w.sum()} 中央 " + " ".join(f"{k}{np.median(an(v[w], 10)):.1f}" for k, v in o.items()) + f" 候補が現金版に勝つ{np.mean(z[w]>c[w])*100:.0f}%")
    print("\n■トレンドのどこが効いたか（10年 平均/中央/悪い1割, トレンドだけ=待機部分全部）"); M = D.M; mi = np.searchsorted(M.ym, m.days // 100); cnt = np.bincount(mi, minlength=len(M.ym)); ex = M.R[:, 4] - M.rf; i0 = M.i0; rng = np.random.default_rng(1); s = [int(x) for x in D.st if x + 2520 <= E]
    def put(e): return np.expm1(np.log1p(np.maximum(M.rf + e, -.9))[mi] / cnt[mi])
    def t(e, W=(.5, 0, .5), dl=8): D.R[:, 2] = put(e); q = an(np.array([D.run(a, a + 2520, W=W, rule=3, delay=dl, phase=i * 21 % 252)[0] for i, a in enumerate(s)]), 10); D.R[:] = base; return np.array([q.mean(), np.median(q), np.percentile(q, 10)])
    f = lambda v: "/".join(f"{x:.1f}" for x in v)
    print("  現金(金利だけ・翌々日買える)", f(t(ex * 0, dl=1)), " 同・8日待ち", f(t(ex * 0))); print("  毎月一定で+3.5%/年(値動きなし)", f(t(ex * 0 + ex[i0:].mean()))); print("  本物の並び", f(t(ex)))
    def sh(): e = ex.copy(); e[i0:] = rng.permutation(e[i0:]); return e
    S_ = np.array([t(sh()) for _ in range(60)]); print("  月の順番をでたらめに(60回平均)", f(S_.mean(0)), "本物が上回る割合", (t(ex) > S_).mean(0).round(2)); print("  利益ゼロ(平均0・並びは本物)", f(t(ex - ex[i0:].mean())), " 年-2%", f(t(ex - ex[i0:].mean() - .02 / 12)))
    print("\n■NASDAQとの相関（月次, 1987-; 実在ファンド平均 2010/9-; AHLT実物）"); x = M.R[i0:, 0] - M.rf[i0:]; e = ex[i0:]; gg = M.R[i0:, 5] - M.rf[i0:]; r12 = np.array([np.prod(1 + M.R[i0 + i - 12:i0 + i, 0]) - 1 if i >= 12 else np.nan for i in range(len(x))]); co = lambda a, b: round(np.corrcoef(a, b)[0, 1], 2)
    print("  全体 トレ×株", co(x, e), "金×株", co(x, gg), "金×トレ", co(e, gg)); u = r12 > 0; dn = r12 < 0; print("  直前12か月が上昇中", co(x[u], e[u]), u.sum(), "か月 / 下落中", co(x[dn], e[dn]), dn.sum(), "か月"); 
    F = [mon_of(n) for n in ("AQMIX", "AHLPX", "ABYIX", "PQTIX", "ASFYX", "DBMF", "KMLM", "CTA", "RYMFX")]; q = mon_of("QQQ"); ks = [k for k in sorted(q) if sum(k in z for z in F) >= 3]; fa = np.array([np.mean([z[k] for z in F if k in z]) for k in ks]); qa = np.array([q[k] for k in ks]); print("  実在ファンド平均", co(fa, qa), "株が-5%以下の月", (qa < -.05).sum(), "回 平均", (fa[qa < -.05].mean() * 100).round(2), "%、プラスの割合", (fa[qa < -.05] > 0).mean().round(2))
    import statistics; A = {s_: {int(a): float(b) for a, b in list(csv.reader(open(H.parent / f"store/px_{s_}.csv")))[1:]} for s_ in ("AHLT", "QQQ", "GLDM")}; k = sorted(set(A["AHLT"]) & set(A["QQQ"]) & set(A["GLDM"])); w = k[::5]; rr = {s_: np.diff([math.log(A[s_][d]) for d in w]) for s_ in A}; print("  AHLT実物(週次, 2023/9-) ×QQQ", co(rr["AHLT"], rr["QQQ"]), "×金", co(rr["AHLT"], rr["GLDM"]))
    print("  株の12か月成績で5分割した、同じ12か月のトレンド超過リターン(%)"); rol = lambda z: np.array([np.sum(z[i - 12:i]) for i in range(12, len(z) + 1)]) * 100; X, Y, Z_ = rol(x), rol(e), rol(gg); b = np.quantile(X, np.linspace(0, 1, 6))
    for i in range(5): w = (X >= b[i]) & (X <= b[i + 1]); print(f"    株 {X[w].mean():6.1f} → トレンド {Y[w].mean():5.1f}  金 {Z_[w].mean():5.1f}")
