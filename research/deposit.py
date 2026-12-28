"""入金の配り方の比較。 python research/deposit.py"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from laws import *
V = {"半分ずつ(原典)": 0, "届く分だけ": 1, "少ない側へ全額": 2, "届く分・MACD停止中は待機金": 3, "届く分・停止中は半分まで": 4}
for b in (.05, .15):
    for y in (1, 3, 5, 10, 20):
        st = N.month_starts(); st = st[st + y * Q <= len(N.days)]; print(f"\n±{b*100:g} {y}年 n={len(st)}")
        ref = None
        for k, d in V.items():
            o = N.run(st, y * Q, 3, mode=3, band=b, dir=d, cash0=615, contrib=615); x = o["net"] / o["paid"]; ref = x if ref is None else ref
            print(f"{k:22s} 中央 {np.median(x):.3f} 悪い1割 {np.percentile(x,10):.3f} 最悪 {x.min():.2f} 割れ {np.mean(x<1)*100:.1f}% 原典に勝つ {np.mean(x>ref)*100:.0f}% 下落中央 {np.median(o['maxdd'])*100:.0f}% 売買 {o['trades'].mean()/y:.1f} 税 {np.median(o['tax']/o['paid'])*100:.1f}%")
print("\n他の市場 ±15 20年")
for n in ("SPX", "N225"):
    m = MK[n]; st = m.month_starts(); st = st[st + 5040 <= len(m.days)]
    for k, d in V.items(): o = m.run(st, 5040, 3, mode=3, band=.15, dir=d, cash0=615, contrib=615); x = o["net"] / o["paid"]; print(n, f"{k:22s} 中央 {np.median(x):.3f} 悪い1割 {np.percentile(x,10):.3f} 割れ {np.mean(x<1)*100:.1f}%")
CNT = (C.c_long * 3 * 40).in_dll(L, "CNT")
for b in (.05, .15):
    C.memset(C.byref(CNT), 0, C.sizeof(CNT)); st = N.month_starts(); st = st[st + 5040 <= len(N.days)]; N.run(st, 5040, 3, mode=3, band=b, dir=1, cash0=615, contrib=615)
    a = np.array(CNT[:]); print(f"\n入金の行き先 ±{b*100:g}（全額待機金/分ける/全額ETF %）"); [print(y + 1, "年目", (a[y] / a[y].sum() * 100).round(0)) for y in (0, 1, 2, 4, 9, 14, 19)]
