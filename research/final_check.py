"""最終候補の独立検算と、費用の円換算。 python research/final_check.py"""
from stack import *
B = Mon(); a = B.i0; E = len(B.ym)
def ref(w, ph, tax):                                      # 別の書き方: 口数と取得単価で1本ずつ
    P = np.vstack([np.ones(7), np.cumprod(1 + B.R[a:], 0)]); u = [x for x in w]; av = [1.] * 7; g = 0; paid = 0; car = []; y = B.ym[a:] // 100
    for i in range(1, len(P)):
        p = P[i]; v = sum(q * z for q, z in zip(u, p))
        if (i - 1 + 1) % 12 == (ph + 1) % 12 and i < len(P) - 1:
            pr = 0
            for k in range(7):
                if u[k] * p[k] > v * w[k]: s = u[k] - v * w[k] / p[k]; g += s * (p[k] - av[k]); pr += s * p[k]; u[k] -= s
            t = max(0, max(g, 0) - sum(car)) * tax; pr -= t - paid; paid = t; nd = [max(0, v * w[k] - u[k] * p[k]) for k in range(7)]; f = pr / sum(nd)
            for k in range(7):
                if nd[k] > 0: b = nd[k] * f / p[k]; av[k] = (av[k] * u[k] + b * p[k]) / (u[k] + b); u[k] += b
        if i < len(P) - 1 and y[i] != y[i - 1]:
            if g < 0: car = (car + [-g])[-3:]
            else:
                r = g; car = [c for c in car]
                for j in range(len(car)): z = min(car[j], r); car[j] -= z; r -= z
                car = (car + [0])[-3:]
            g = paid = 0
    p = P[-1]; g += sum(u[k] * (p[k] - av[k]) for k in range(7)); return sum(q * z for q, z in zip(u, p)) - (max(0, max(g, 0) - sum(car)) * tax - paid)
for k in ("3倍50 トレ50", "3倍50 トレ25 金25"):
    for tax in (0., .20315): m, _ = port(B, C[k], np.full(12, a), E - a, phase=np.arange(12), tax=tax, cost=np.zeros(7)); r = [ref(C[k], p, tax) for p in range(12)]; print(k, "税", tax, "本体", m.round(1)[:5], "別計算", np.round(r, 1)[:5], "最大のずれ%", np.abs(np.array(r) / m - 1).max().round(5) * 100)
print("比率を5ポイントずつ動かした平らさ（年率/SR/下落）")
for e in (40, 45, 50, 55, 60):
    print("  TQQQ", e, " ".join(f"[金{int(g*100)}:ト{100-int(g*100)}] " + "/".join(f"{np.median(z):.{d}f}" for z, d in zip(full(B, (0, 0, e / 100, 0, (1 - e / 100) * (1 - g), (1 - e / 100) * g, 0), a, E), (1, 2, 0))) for g in (0, .25, .5, .75, 1)))
fx = rd("USDJPY"); d = max(fx); q = rd("TQQQ"); t = max(q); print("TQQQ1株", round(q[t] * fx[d]), "円", t, q[t], fx[d])
