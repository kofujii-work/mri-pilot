"""待機金の一部を金にした場合。今のアプリのルール。 python research/kingold.py"""
from multi import *
N = Mkt("NDX", .0055); G = gold(N.days); L_ = len(N.days); gs = (0, .1, .2, .4, .6, 1.)
o, v = N.curve(1, L_ - 1, 3, mode=3, band=.15); q, c, t = king(N, 0, G, 1, L_); print("照合 既存", round(o["net"] / 1e4, 1), round(o["maxdd"] * 100, 1), "新", round(q, 1), round((c / np.maximum.accumulate(c) - 1).min() * 100, 1))
for y in (10, 20):
    st = [s for s in N.month_starts() if s + y * 252 <= L_]; f = lambda x: [round(float(z), 2) for z in ((np.percentile(x, [10, 50, 90])) ** (1 / y) - 1) * 100]; old = N.run(st, y * 252, 3, mode=3, band=.15, integer=0)['net'] / 1e4; new = np.array([king(N, 0, G, s, s + y * 252)[0] for s in st]); print(y, '年 既存', f(old), '新', f(new), '相関', np.corrcoef(np.log(old), np.log(new))[0, 1].round(3))
for nm, a, b in (("全期間", 1, L_), ("1985-2000/8", 1, int(np.searchsorted(N.days, 20000901))), ("2000/9-2010", int(np.searchsorted(N.days, 20000901)), int(np.searchsorted(N.days, 20110101))), ("2010/3-", int(np.searchsorted(N.days, 20100301)), L_), ("2011-2018", int(np.searchsorted(N.days, 20110101)), int(np.searchsorted(N.days, 20190101)))):
    print("\n" + nm)
    for g_ in gs: q, c, t = king(N, g_, G, a, b); s, _ = stats(c, N, a); print(f"  待機の{g_*100:.0f}%が金: SR {s['sr']:.2f} 年率{s['cagr']:.1f} 荒さ{s['vol']:.0f} 下落{s['dd']:.0f} ulcer{s['ulcer']:.0f} 手取{q:.1f}倍 売買/年{t/((b-a)/252):.1f}")
for y in (10, 20):
    st = [s for s in N.month_starts() if s + y * 252 <= L_]; base = None; print(f"\n{y}年 n={len(st)}")
    for g_ in gs:
        r = [king(N, g_, G, s, s + y * 252) for s in st]; x = np.array([z[0] for z in r]); d = np.array([(z[1] / np.maximum.accumulate(z[1]) - 1).min() for z in r]) * 100; k = np.array([king(N, g_, G, s, s + y * 252, contrib=615)[0] for s in st]); a = (x ** (1 / y) - 1) * 100; base = (x, k) if base is None else base
        print(f"  金{g_*100:.0f}%: 一括 中央{np.median(a):.1f}% 悪い1割{np.percentile(a,10):.1f}% 最悪{a.min():.1f}% 割れ{np.mean(x<1)*100:.0f}% 今に勝つ{np.mean(x>base[0])*100:.0f}% 下落中央{np.median(d):.0f} | 積立 中央{np.median(k):.2f} 悪い1割{np.percentile(k,10):.2f} 最悪{k.min():.2f} 今に勝つ{np.mean(k>base[1])*100:.0f}%")
S_ = Mkt("SPX", .006); a = int(np.searchsorted(S_.days, 19750102)); Gs = gold(S_.days); print("\nS&P3倍 1975-"); 
for nm, a, b in (("1975-", a, len(S_.days)), ("1980/2-2000/8", int(np.searchsorted(S_.days, 19800201)), int(np.searchsorted(S_.days, 20000901)))):
    for g_ in (0, .4, 1.): q, c, t = king(S_, g_, Gs, a, b); s, _ = stats(c, S_, a); print(" ", nm, f"金{g_*100:.0f}% SR {s['sr']:.2f} 年率{s['cagr']:.1f} 下落{s['dd']:.0f}")
