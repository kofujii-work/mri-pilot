"""解説ページに載せる数字。 python research/guide_facts.py"""
from stack import *
F = {n: mon_of(n) for n in ("AQMIX", "AHLPX", "ABYIX", "PQTIX", "ASFYX", "DBMF", "KMLM", "CTA", "RYMFX")}; q = mon_of("QQQ"); ks = [k for k in sorted(q) if sum(k in f for f in F.values()) >= 3 and k < 202613]
avg = {k: np.mean([f[k] for f in F.values() if k in f]) for k in ks}; g = mon_of("GLD"); print("ファンド平均", ks[0], ks[-1])
cum = lambda d, a, b: round((np.prod([1 + d[k] for k in ks if a <= k <= b]) - 1) * 100, 1)
for t, a, b in (("2018/10-12", 201810, 201812), ("2020/2-3", 202002, 202003), ("2022", 202201, 202212), ("2025/2-4", 202502, 202504), ("2011-2013", 201101, 201312), ("2014", 201401, 201412), ("2015-2019", 201501, 201912), ("2023", 202301, 202312), ("2024", 202401, 202412), ("2026", 202601, 202612)): print(t, "NDX", cum(q, a, b), "トレンド", cum(avg, a, b), "金", cum(g, a, b))
print("全期間年率 トレンド", round((np.prod([1 + avg[k] for k in ks]) ** (12 / len(ks)) - 1) * 100, 1), "相関 株", round(np.corrcoef([avg[k] for k in ks], [q[k] for k in ks])[0, 1], 2), "金", round(np.corrcoef([avg[k] for k in ks], [g[k] for k in ks])[0, 1], 2))
v = np.cumprod([1 + avg[k] for k in ks]); pk = np.maximum.accumulate(v); u = best = 0; at = None
for i, k in enumerate(ks):
    u = u + 1 if v[i] < pk[i] else 0
    if u > best: best, at = u, k
print("最長の水面下", best, "か月 終わり", at, "最大下落", round((v / pk - 1).min() * 100, 1))
