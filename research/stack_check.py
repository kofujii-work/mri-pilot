"""残った組み合わせを疑い直す。 python research/stack_check.py"""
from stack import *
S = ["指数だけ", "3倍50 現金50", "3倍50 トレ50", "3倍40 トレ60", "3倍50 トレ25 金25", "ゴル50 3倍20 トレ30", "ゴル70 トレ30", "ゴル100", "2倍60 トレ20 金20"]
g = lambda z: f"{np.median(z[0]):5.1f}/{np.median(z[1]):.2f}/{np.median(z[2]):.0f}"
B = Mon(); E = len(B.ym); cut = int(np.searchsorted(B.ym, 200601)); a = B.i0
print("手取り年率/SR/最大下落（調整月12通りの中央値）")
gm = (np.log1p(B.g[a:]).mean() * 12 - math.log(1.025)); em = np.log1p(B.R[a:, 0]).mean() * 12
print("金の年率", round((np.exp(np.log1p(B.g[a:]).mean() * 12) - 1) * 100, 1), "後半", round((np.exp(np.log1p(B.g[cut:]).mean() * 12) - 1) * 100, 1))
print("\n■仮定を変える（全期間）"); V = {"基本 トレ+3.5%": {}, "トレ+5%": dict(prem=.05), "トレ+2%": dict(prem=.02), "トレ+0%": dict(prem=0.), "金を年2.5%": dict(goldadj=-gm), "金2.5%・トレ+2%": dict(goldadj=-gm, prem=.02), "金2.5%・トレ+2%・株年10%": dict(goldadj=-gm, prem=.02, eqadj=-(em - math.log(1.10))), "同・株年7%": dict(goldadj=-gm, prem=.02, eqadj=-(em - math.log(1.07)))}
for t, k in V.items(): M = Mon(**k); print(f" {t:26s}", " ".join(f"[{s}] {g(full(M, C[s], a, E))}" for s in S))
print("\n■実在ファンド平均を使う(荒さ14%に拡大) 2007/4-"); M = Mon(real=True); i = int(np.searchsorted(M.ym, 200705)); x = M.t[i:]; print(" トレ超過年率", round(x.mean() * 1200, 1), "SR", round(x.mean() / x.std() * 12 ** .5, 2), "株との相関", round(np.corrcoef(x, M.R[i:, 0])[0, 1], 2)); [print(f"  {s:20s} 07- {g(full(M, C[s], i, E))} | 10- {g(full(M, C[s], int(np.searchsorted(M.ym, 201001)), E))} | 15- {g(full(M, C[s], int(np.searchsorted(M.ym, 201501)), E))}") for s in S]; print("  アプリ 07-", g(app(M, i, E)), "| 10-", g(app(M, int(np.searchsorted(M.ym, 201001)), E)), "| 15-", g(app(M, int(np.searchsorted(M.ym, 201501)), E)))
print("\n■円で計算 1997-"); M = Mon(jpy=True); i = int(np.searchsorted(M.ym, 199701)); [print(f"  {s:20s} {g(full(M, C[s], i, E))} | 06- {g(full(M, C[s], cut, E))}") for s in S]
print("\n■他市場 全期間"); [print(f"  {n}", " ".join(f"[{s}] {g(full(m, C[s], m.i0 if n == 'SPX' else int(np.searchsorted(m.ym, 199509)), len(m.ym)))}" for s in S if "ゴル" not in s or n == "SPX")) for n in ("SPX", "SOX") for m in [Mon(n)]]
def rolls(M, yr, contrib=0.):
    n = yr * 12; s = np.arange(a, E - n + 1); O = {}
    for k in S: m, W = port(M, C[k], s, n, phase=np.arange(len(s)) % 12, contrib=contrib); sr, dd, _, _ = st(M, W, s) if not contrib else (0, 0, 0, 0); O[k] = (m if contrib else (m ** (1 / yr) - 1) * 100, sr, dd)
    d = B.m; A = []; 
    for q in s:
        x0 = int(d.month_starts()[0]) if False else int(B.e[q - 1]); x1 = int(B.e[q + n - 1]) + 1; v, c, _ = king(d, 0, np.zeros(len(d.days)), x0, x1, contrib=contrib); z, _ = stats(c, d, x0); A.append((v if contrib else (v ** (1 / yr) - 1) * 100, z["sr"], z["dd"]))
    O["今のアプリ"] = tuple(np.array(z) for z in zip(*A)); return O
for yr in (5, 10, 20):
    O = rolls(B, yr); print(f"\n■{yr}年 全開始月 n={len(O['指数だけ'][0])} 中央/悪い1割/最悪 | 指数に勝つ アプリに勝つ | SR中央 SRで指数/アプリに勝つ | 下落中央")
    for k, (m, sr, dd) in O.items(): I, A = O["指数だけ"], O["今のアプリ"]; print(f"  {k:20s} {np.median(m):5.1f}/{np.percentile(m,10):5.1f}/{m.min():5.1f} | {np.mean(m>I[0])*100:3.0f}% {np.mean(m>A[0])*100:3.0f}% | {np.median(sr):.2f} {np.mean(sr>I[1])*100:3.0f}% {np.mean(sr>A[1])*100:3.0f}% | {np.median(dd):.0f}")
for yr in (10, 20):
    O = rolls(B, yr, 615.); print(f"\n■毎月10万円 {yr}年 手取り/元本 中央・悪い1割・最悪"); [print(f"  {k:20s} {np.median(m):.2f} {np.percentile(m,10):.2f} {m.min():.2f} | 指数に勝つ{np.mean(m>O['指数だけ'][0])*100:.0f}% アプリに勝つ{np.mean(m>O['今のアプリ'][0])*100:.0f}%") for k, (m, _, _) in O.items()]
print("\n■SR差の誤差(12か月塊2000回 全期間)"); r = np.random.default_rng(3); X = {}
for k in S: _, W = port(B, C[k], np.full(12, a), E - a, phase=np.arange(12)); X[k] = st(B, W, np.full(12, a))[2].mean(0)
av, ac, _ = king(B.m, 0, np.zeros(len(B.m.days)), int(B.e[a]), len(B.m.days)); X["今のアプリ"] = np.r_[stats(ac, B.m, int(B.e[a]))[1]]; T = min(len(x) for x in X.values()); X = {k: x[-T:] for k, x in X.items()}; D_ = {k: [] for k in X}
for _ in range(2000):
    i = (r.integers(0, T, T // 12 + 1)[:, None] + np.arange(12)).ravel()[:T] % T; [D_[k].append(X[k][i].mean() / X[k][i].std() * 12 ** .5) for k in X]
for k in X: q = np.array(D_[k]); u, v = q - np.array(D_["指数だけ"]), q - np.array(D_["今のアプリ"]); print(f"  {k:20s} 指数との差 {np.percentile(u,2.5):+.2f}〜{np.percentile(u,97.5):+.2f} 上{np.mean(u>0)*100:.0f}% | アプリとの差 {np.percentile(v,2.5):+.2f}〜{np.percentile(v,97.5):+.2f} 上{np.mean(v>0)*100:.0f}%")
print("\n■時期別 手取り(年率換算せず期間合計%)")
for t, x, y in (("87/8-87/12", 198708, 198712), ("2000/4-02/9", 200004, 200209), ("07/11-09/2", 200711, 200902), ("2022", 202201, 202212), ("18/10-12", 201810, 201812), ("20/2-3", 202002, 202003), ("25/2-4", 202502, 202504), ("今年7-12", 202607, 202612)):
    i, j = int(np.searchsorted(B.ym, x)), int(np.searchsorted(B.ym, y)) + 1; print(f"  {t:12s}", " ".join(f"[{k}] {(np.prod(1 + B.R[i:j] @ np.array(C[k])) - 1) * 100:.0f}" for k in S), "トレ単独", round((np.prod(1 + B.R[i:j, 4]) - 1) * 100))
print("\n■検算: ゴルナス実物(円) 目論見書 2025年(1/24-) +73.6%? 2026年1-4月 +11.1%"); M = Mon(jpy=True)
for t, x, y in (("25/2-12", 202502, 202512), ("26/1-4", 202601, 202604)): i, j = int(np.searchsorted(M.ym, x)), int(np.searchsorted(M.ym, y)) + 1; print("  ", t, "合成", round((np.prod(1 + M.R[i:j, 3]) - 1) * 100, 1))
G = mon_of("GDE"); k = [i for i in range(E) if int(M.ym[i]) in G]; s5 = Mon("SPX"); print("   GDE実物(S&P90+金90) 年率", round((np.prod([1 + G[int(M.ym[i])] for i in k]) ** (12 / len(k)) - 1) * 100, 1), "合成", round((np.prod([1 + s5.R[np.where(s5.ym == M.ym[i])[0][0], 0] * .9 + .1 * M.rf[i] * 1 + .9 * (B.g[i] - B.rf[i] - .004 / 12) - .002 / 12 for i in k]) ** (12 / len(k)) - 1) * 100, 1))
