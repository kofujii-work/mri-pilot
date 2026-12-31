"""残った候補の弱点を突く。 python research/stress.py"""
from search import *
UU = {n: U(MK[n]) for n in ("NDX", "SPX")}; u = UU["NDX"]
b20 = bond(u.m.days, 20, "TYX"); t3 = np.maximum(-1, 3 * b20 - (2 * (u.m.rf + .005) + .0095) / 252); i = int(np.searchsorted(u.m.days, 20090417)); tm = ret_on(u.m.days, rd("TMF", 2)); print("3倍債券 合成(10年)", round(np.prod(1 + u.b3[i:]), 3), "(20年)", round(np.prod(1 + t3[i:]), 3), "TMF実物", round(np.prod(1 + tm[i:]), 3), "相関", np.corrcoef(tm[i:], u.b3[i:])[0, 1].round(2))
NM = {"指数": None, "3倍50 現金50": (0, .5, 0, 0), "3倍40 債30 金30": (0, .4, .3, .3), "3倍50 債25 金25": (0, .5, .25, .25), "3倍50 金50": (0, .5, .5, 0), "3倍50 債50": (0, .5, 0, .5), "3倍30 債35 金35": (0, .3, .35, .35), "3倍株50 3倍債30 金20": (0, .5, .2, .3)}
def go(u, w, a, b, R_=None, k3=False):
    yr = np.arange(u.n) % 252 == 0; T = T4(u, 1) if w is None else T4(u, *w); v, c, t = simw(u.m, (u.R3 if k3 else u.R) if R_ is None else R_, T, yr & (w is not None), a, b, 9); s, _ = stats(c, u.m, a); return f"{(v**(252/(b-a))-1)*100:5.1f}% SR{s['sr']:.2f} 下落{s['dd']:.0f}"
ix = lambda u, d: int(np.searchsorted(u.m.days, d))
for t, m, a, b in (("NDX 1987-", "NDX", 19870101, 20261231), ("2006-", "NDX", 20060101, 20261231), ("2020/8-2023/10 金利急上昇", "NDX", 20200804, 20231019), ("2022年", "NDX", 20220101, 20221231), ("今年7月-", "NDX", 20260701, 20261231), ("S&P 1966-81 金利上昇", "SPX", 19660201, 19811001), ("S&P 1972-81", "SPX", 19720103, 19811001), ("S&P 1981-2000 金利低下", "SPX", 19811001, 20000901)):
    w = UU[m]; print("\n" + t); [print(f"   {k:20s} {go(w, c, ix(w, a), min(ix(w, b), w.n), k3='3倍債' in k)}") for k, c in NM.items()]; q, c, _ = king(w.m, 0, w.gold, ix(w, a), min(ix(w, b), w.n)); s, _ = stats(c, w.m, ix(w, a)); n = min(ix(w, b), w.n) - ix(w, a); print(f"   {'今のアプリ':20s} {(q**(252/n)-1)*100:5.1f}% SR{s['sr']:.2f} 下落{s['dd']:.0f}")
print("\n追い風を消す: 債券=現金と同じ平均、金=年2.5%"); R_ = u.R.copy(); n = u.n - W0; mb = np.log1p(u.bd[W0:]).mean() - np.log1p(u.m.cash[W0:]).mean(); mg = np.log1p(u.gold[W0:]).mean() - math.log(1.025) / 252; print("債券の年率超過", round(mb * 25200, 2), "金の年率", round((np.exp(np.log1p(u.gold[W0:]).mean() * 252) - 1) * 100, 2)); R_[:, 3] -= mb; R_[:, 2] -= mg
for k, c in NM.items():
    if "3倍債" not in k: print(f"   {k:20s} 実績 {go(u, c, W0, u.n)} | 追い風なし {go(u, c, W0, u.n, R_)}")
print("\nさらに指数の伸びも年10%に落とす"); mu = np.log1p(u.m.lev[1][W0:]).mean() - math.log(1.10) / 252; R2 = R_.copy(); R2[:, 0] -= mu; R2[:, 1] -= 3 * mu
for k, c in NM.items():
    if "3倍債" not in k: print(f"   {k:20s} {go(u, c, W0, u.n, R2)}")
print("\n10年窓(NDX全開始月)"); E = u.n
for k, c in NM.items():
    if "3倍債" in k: continue
    yr = np.arange(u.n) % 252 == 0; T = T4(u, 1) if c is None else T4(u, *c); st = [s for s in u.m.month_starts() if s + 2520 <= E]; r = [simw(u.m, u.R, T, yr & (c is not None), s, s + 2520, 9) for s in st]; x = (np.array([z[0] for z in r]) ** .1 - 1) * 100; d = [(z[1] / np.maximum.accumulate(z[1]) - 1).min() * 100 for z in r]; print(f"   {k:20s} 中央{np.median(x):.1f} 悪い1割{np.percentile(x,10):.1f} 最悪{x.min():.1f} 下落中央{np.median(d):.0f} 最悪{min(d):.0f}")
print("\n荒さ一定20%(20日) 税あり"); c = cands(u)["荒さ一定20%(20日)"]; cut = ix(u, 20060101); print({t: tuple(round(float(ev(u, c, a, b, **k)[0][z]), 2) for z in ("net", "sr", "dd", "tr")) for t, a, b, k in (("税あり前", W0, cut, {}), ("税あり後", cut, E, {}), ("税なし後", cut, E, dict(tax=0., cost=0.)), ("手数料のみ後", cut, E, dict(tax=0.)))})
