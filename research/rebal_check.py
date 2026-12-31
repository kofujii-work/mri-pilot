"""分散型の成績が調整日・調整方法にどれだけ左右されるか。 python research/rebal_check.py"""
from search import *
u = U(MK["NDX"]); E = u.n; cut = int(np.searchsorted(u.m.days, 20060101))
W = {"3倍50現金50": (0, .5, 0, 0), "3倍50債25金25": (0, .5, .25, .25), "3倍40債30金30": (0, .4, .3, .3), "3倍50金50": (0, .5, .5, 0), "3倍株50 3倍債30金20": (0, .5, .2, .3)}
def one(w, tr, bd, a, b, R, **k):
    v, c, t = simw(u.m, R, T4(u, *w), tr, a, b, band=bd, **k); s, _ = stats(c, u.m, a); return (v ** (252 / (b - a)) - 1) * 100, s["sr"], s["dd"], t / ((b - a) / 252)
def pyref(w, tr, bd, a, b, R):                      # 税・手数料なしの独立計算
    w = np.array(w, float); h = w.copy(); c = 1 - w.sum(); pend = False; V = 1.
    for i in range(a + 1, b):
        h *= 1 + R[i]; c *= 1 + u.m.cash[i]; V = h.sum() + c
        if pend: h = w * V; c = V - h.sum(); pend = False
        elif False: pass
        if tr[i] or np.abs(h / V - w).max() > bd: pend = True
    return (V ** (252 / (b - a)) - 1) * 100
for k, w in W.items():
    R = u.R3 if "3倍債" in k else u.R; print("\n" + k)
    for t, a, b in (("前", W0, cut), ("後", cut, E), ("全", W0, E)):
        x = np.array([one(w, np.arange(u.n) % 252 == p, 9, a, b, R) for p in range(0, 252, 6)]); z = np.zeros(u.n, bool)
        print(f"  {t} 年1回・調整日42通り 年率 {x[:,0].min():.1f}〜{np.median(x[:,0]):.1f}〜{x[:,0].max():.1f}  SR {x[:,1].min():.2f}〜{np.median(x[:,1]):.2f}〜{x[:,1].max():.2f} | 幅だけ " + "  ".join(f"±{int(b_*100)} {q[0]:.1f}/{q[1]:.2f}/売買{q[3]:.1f}" for b_ in (.05, .1, .15, .2) for q in [one(w, z, b_, a, b, R)]) + f" | 年1+±15 {one(w, np.arange(u.n)%252==0, .15, a, b, R)[0]:.1f}")
    y = np.arange(u.n) % 252 == 0; z = np.zeros(u.n, bool); print("  検算(税なし全期間) 年1:", round(one(w, y, 9, W0, E, R, tax=0., cost=0.)[0], 2), round(pyref(w, y, 9, W0, E, R), 2), " ±15:", round(one(w, z, .15, W0, E, R, tax=0., cost=0.)[0], 2), round(pyref(w, z, .15, W0, E, R), 2))
i = [one((0, 1, 0, 0)[:0] or (1, 0, 0, 0), np.zeros(u.n, bool), 9, a, b, u.R) for a, b in ((W0, cut), (cut, E), (W0, E))]; print("\n指数", [(round(x[0], 1), round(x[1], 2)) for x in i])
