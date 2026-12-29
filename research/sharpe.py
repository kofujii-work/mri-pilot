"""幅ごとのシャープレシオ、分散の効果、未来が分からないときの比率。 python research/sharpe.py"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from risk import *
print("## 幅ごとのSR（今の方式, 1985〜 / 2010〜 / SPX / 日経） 年率 荒さ 最大下落 ulcer")
a10 = int(np.searchsorted(N.days, 20100212))
for b in (.01, .025, .05, .075, .10, .15, .20, .25, .30):
    f = lambda m, a: stat(m.curve(a, len(m.days) - a, 3, mode=3, band=b)[1], m.cash[a:], m.mon[a:]); s, t, u, w = f(N, 1), f(N, a10), f(MK["SPX"], 1), f(MK["N225"], 1)
    o, v = N.curve(1, len(N.days) - 1, 3, mode=3, band=b); print(f"±{b*100:g}: {s['sharpe']:.2f} / {t['sharpe']:.2f} / {u['sharpe']:.2f} / {w['sharpe']:.2f} | 年率{s['cagr']:.1f} 荒さ{s['vol']:.0f} 下落{o['maxdd']*100:.0f} ulcer{s['ulcer']:.0f} | 2010〜年率{t['cagr']:.1f}")
g5 = [mrets(N.curve(1, len(N.days) - 1, 3, mode=3, band=b)[1], N.cash[1:], N.mon[1:]) for b in (.05, .15)]; x5, x15 = (r - f for r, f in g5); g = default_rng(2); d = []
for _ in range(5000): i = (g.integers(0, len(x5), len(x5)//12+1)[:, None] + np.arange(12)).ravel()[:len(x5)] % len(x5); d.append(x5[i].mean()/x5[i].std()*12**.5 - x15[i].mean()/x15[i].std()*12**.5)
print("±5−±15 の差 95%", np.percentile(d, [2.5, 50, 97.5]).round(2))

# 月次の資産別リターン
gd = {int(r[0][:7].replace("-", "")): float(r[1]) for r in list(csv.reader(open("/tmp/gold.csv")))[1:]}
def monthly(r, m): e = np.r_[[i for i in range(1, len(m.mon)) if m.mon[i] != m.mon[i-1]], len(m.mon)] - 1; c = np.cumprod(1 + r); return {int(m.mon[e[i]]): c[e[i]] / c[e[i-1]] - 1 for i in range(1, len(e))}
bm = np.zeros(0)
def bond(dur=10):
    ks = sorted(y10); o = {}
    for a, b in zip(ks, ks[1:]): y0, y1 = y10[a], y10[b]; o[b] = y0 / 12 - (1 - (1 + y1) ** -dur) / max(y1, 1e-4) * (y1 - y0)
    return o
SP = MK["SPX"]; A = {"NDX": monthly(N.lev[1], N), "SPX": monthly(SP.lev[1], SP), "TQQQ": monthly(N.lev[3], N), "債券": bond(), "現金": monthly(SP.cash, SP)}
gk = sorted(gd); A["金"] = {b: gd[b] / gd[a] - 1 for a, b in zip(gk, gk[1:])}
print("金の最終月", gk[-1])
def port(w, ks, per=12):
    v = 1.; h = {k: x for k, x in w.items()}; out = []
    for i, m in enumerate(ks):
        if i % per == 0: s = sum(h.values()); h = {k: x * s for k, x in w.items()}
        h = {k: x * (1 + A[k][m]) for k, x in h.items()}; out.append(sum(h.values()))
    return np.array(out)
def ms(v, ks):
    r = np.r_[v[0], v[1:] / v[:-1]] - 1; x = r - np.array([A["現金"][k] for k in ks]); dd = v / np.maximum.accumulate(np.r_[1, v])[1:] - 1; return x.mean() / x.std(ddof=1) * 12 ** .5, (v[-1] ** (12 / len(v)) - 1) * 100, r.std(ddof=1) * 12 ** .5 * 100, dd.min() * 100
PF = {"NASDAQ100": {"NDX": 1}, "S&P500": {"SPX": 1}, "TQQQ50＋現金50": {"TQQQ": .5, "現金": .5}, "NASDAQ60＋債券40": {"NDX": .6, "債券": .4}, "NASDAQ50＋債券25＋金25": {"NDX": .5, "債券": .25, "金": .25}, "NASDAQ75＋金25": {"NDX": .75, "金": .25}, "TQQQ60金30債券10(長期の目標)": {"TQQQ": .6, "金": .3, "債券": .1}, "TQQQ30＋債券35＋金35": {"TQQQ": .3, "債券": .35, "金": .35}, "TQQQ30＋金20＋現金50": {"TQQQ": .3, "金": .2, "現金": .5}, "TQQQ20＋S&P80": {"TQQQ": .2, "SPX": .8}, "TQQQ10現金10＋S&P80": {"TQQQ": .1, "現金": .1, "SPX": .8}}
last = min(max(d) for d in A.values())
for t, lo, hi in (("1985-11〜", 198511, last), ("前半〜2005", 198511, 200512), ("後半2006〜", 200601, last), ("2010-03〜", 201003, last), ("2000-04〜2010-03", 200004, 201003), ("2022年", 202201, 202212)):
    ks = [k for k in sorted(A["NDX"]) if lo <= k <= hi and all(k in d for d in A.values())]; print(f"\n{t} {ks[0]}-{ks[-1]} 税なし・年1回調整")
    for k, w in PF.items(): s = ms(port(w, ks), ks); print(f"   {k:26s} SR {s[0]:.2f} 年率{s[1]:.1f} 荒さ{s[2]:.0f} 月末下落{s[3]:.0f}")
ks = [k for k in sorted(A["SPX"]) if k >= 197201 and all(k in A[x] for x in ("SPX", "債券", "金", "現金"))]; print("\n1972〜 S&P系", ks[0], ks[-1])
for k, w in {"S&P500": {"SPX": 1}, "S&P60債券40": {"SPX": .6, "債券": .4}, "S&P50債券25金25": {"SPX": .5, "債券": .25, "金": .25}}.items(): s = ms(port(w, ks), ks); print("  ", k, [round(float(z), 2) for z in s])
print("\n## 10年ごとのSR（NASDAQ100, S&P500 月次）")
for y in range(1966, 2026, 10):
    print(y, {n: round(ms(np.cumprod(1 + np.array([A[n][k] for k in q])), q)[0], 2) for n in ("NDX", "SPX") for q in [[k for k in sorted(A[n]) if y * 100 < k < (y + 10) * 100 + 1 and k in A["現金"]]] if len(q) > 60})
q_ = [k for k in sorted(A["SPX"]) if k in A["現金"]]; z = [ms(np.cumprod(1 + np.array([A["SPX"][k] for k in q_[i:i+240]])), q_[i:i+240])[0] for i in range(0, len(q_) - 240)]; print("S&P 20年SR 最低/中央/最高", np.percentile(z, [0, 50, 100]).round(2), "1超え", np.mean(np.array(z) > 1))
print("\n## 未来が分からない: 指数の伸びを同じ重みで仮定したときの、比率ごとの年率"); O_ = X["opt"]
for nm, gs in (("3,6,8,10,12,14%を同じ確率", (.03,.06,.08,.10,.12,.14)), ("悲観寄り 3,6,8,10%", (.03,.06,.08,.10)), ("過去どおりと信じる 14%", (.14,))):
    e = {w: np.mean([O_[g_]["med"][w] for g_ in gs]) for w in WS}; p = {w: np.mean([O_[g_]["p10"][w] for g_ in gs]) for w in WS}; mn = {w: min(O_[g_]["p10"][w] for g_ in gs) for w in WS}; ix = np.mean([O_[g_]["idx"] for g_ in gs]); print(nm, "最良", max(e, key=e.get), "指数", round(ix, 1)); print("   中央", {w: round(float(v), 1) for w, v in e.items()}); print("   悪い1割", {w: round(float(v), 1) for w, v in p.items()}); print("   最悪の未来の悪い1割", {w: round(float(v), 1) for w, v in mn.items()})
