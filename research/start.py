"""始め方の比較と、40年続けた場合。 python research/start.py"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from laws import *
APP = dict(mode=3, band=.15, dir=3)
V = {"すぐ半分": 0, "3か月に分割": 3, "6か月に分割": 6, "12か月に分割": 12, "MACDの再開待ち": -1}
g = N.gate[3]
w = []; 
for s in N.month_starts():
    if g[s]:
        k = s
        while k < len(g) and g[k] and not N.ev[k]: k += 1
        w.append((k - s) / 21)
print("MACD停止中の開始月", len(w), "/", len(N.month_starts()), "待つ月数 中央", np.median(w).round(1), "最長", max(w).__round__(1))
for ttl, cond in (("全部の開始月", lambda s: True), ("MACD停止中に始めた月だけ(今と同じ)", lambda s: g[s])):
    for con in (0, 615):
        print(f"\n## {ttl} 最初1万ドル＋毎月{con}ドル")
        for y in (1, 3, 5, 10, 20):
            st = np.array([s for s in N.month_starts() if s + y * Q <= len(N.days) and cond(s)]); ref = None; print(f"{y}年 n={len(st)}")
            for k, r in V.items():
                o = N.run(st, y * Q, 3, **APP, ramp=r, cash0=10000, contrib=con); x = o["net"] / o["paid"]; ref = x if ref is None else ref
                print(f"   {k:10s} 中央 {np.median(x):.3f} 平均 {x.mean():.2f} 悪い1割 {np.percentile(x,10):.3f} 最悪 {x.min():.2f} 割れ {np.mean(x<1)*100:.0f}% すぐに勝つ {np.mean(x>ref+1e-9)*100:.0f}% 下落中央 {np.median(o['maxdd'])*100:.0f}%")
print("\n## 他市場 MACD停止中に開始 5年/20年")
for n in ("SPX", "N225"):
    m = MK[n]
    for y in (5, 20):
        st = np.array([s for s in m.month_starts() if s + y * Q <= len(m.days) and m.gate[3][s]])
        print(n, y, len(st), {k: (r2(np.median(x := (o := m.run(st, y * Q, 3, **APP, ramp=r))["net"] / 1e4)), r2(np.percentile(x, 10))) for k, r in V.items()})
print("\n## 全期間"); 
for n, m in MK.items():
    a = 1; T = len(m.days) - 1; print(n, int(m.days[1]), {k: (r2(o["net"] / 1e4, 1), r2(o["maxdd"] * 100, 0)) for k, (lev, c) in {"今の設定": (3, dict(mode=3, band=.15)), "年1回": (3, cal(252)), "指数": (1, dict(mode=0, w=1)), "3倍": (3, dict(mode=0, w=1))}.items() for o in [m.curve(a, T, lev, **c)[0]]})
print("\n## 途中でやめた場合 1985-2026 (今の設定、-X%で全部売り、T年後に戻る)")
_, v = N.curve(1, len(N.days) - 1, 3, mode=3, band=.15); rr = v[1:] / v[:-1]; cash = N.cash[2:]; ix = np.cumprod(1 + N.lev[1][2:])
for X_ in (.5, .6, .7):
    for yr in (1, 3):
        z = pk = 1.; out = 0; c = 0
        for i in range(len(rr)):
            if out: z *= 1 + cash[i]; out -= 1; pk = z if not out else pk
            else:
                z *= rr[i]; pk = max(pk, z)
                if z / pk < 1 - X_: out = yr * 252; c += 1
        print(f"-{X_*100:.0f}%で売り{yr}年休む: {z:.0f}倍 ({c}回)  続けた場合 {v[-1]/v[0]:.0f}倍")
print("\n## 40年 並べ替え 年1回 vs 指数"); 
for gname, sh in (("過去並み", 0), ("伸び10%", (mu - math.log(1.10)) / 252), ("伸び8%", (mu - math.log(1.08)) / 252)):
    o = boot2(N, 126, {"戦略": (3, cal(252)), "指数": (1, dict(mode=0, w=1))}, n=2000, y=40, sh=sh); a, b = o["戦略"]["net"] / 1e4, o["指数"]["net"] / 1e4
    print(gname, "戦略 中央", r2(np.median(a), 0), "悪い1割", r2(np.percentile(a, 10), 1), "200倍以上", r2(np.mean(a >= 200) * 100, 0), "%  割れ", r2(np.mean(a < 1) * 100, 0), "% 指数 中央", r2(np.median(b), 0), "悪い1割", r2(np.percentile(b, 10), 1), " 指数に勝つ", r2(np.mean(a > b) * 100, 0), "% 最大下落中央", r2(np.median(o["戦略"]["maxdd"]) * 100, 0))
cp = {r["Date"][:7]: float(r["Consumer Price Index"]) for r in csv.DictReader(open("/tmp/sp.csv"))}; print("米物価 1985-10→2026-12", r2(cp["2026-12"] / cp["1985-10"]))
