"""ゴルナスの公表値と日次合成を照合し、ずれを費用として加えた場合を見る。 python research/tracers_check.py"""
from stack import *
import stack
ndx, gd, irx = rd("QQQ", 2), rd("GOLD"), rd("IRX"); fx = rd("USDJPY"); ds = sorted(k for k in ndx if k in gd and k >= 20250101); ks = np.array(sorted(fx))
F = lambda d: fx[ks[np.searchsorted(ks, d, side="right") - 1]]
def nav(d0, d1, gapfx=1):                               # 日本の基準価額d = 前の米国終値 × 当日朝の為替(≒前日終値)
    v, h = 1., []; p = [x for x in ds if x < d0][-1]
    for d in [x for x in ds if x > p and x < d1]:
        rf = irx.get(d, 3.7) / 100 / 252; v *= (ndx[d] / ndx[p] * (1 + .002 / 252)) * F(d) / F(p) - .0027 / 252 + (gd[d] / gd[p] - 1) - 0 * rf; p = d
    return v
pts = [(20250124, 1.0, "設定"), (20251230, 1.736, "目論見書"), (20260430, 1.736 * 1.111, "目論見書"), (20261020, 1.82, "松井証券")]
print("金先物(GC=F)は乗換の段差を含むので、別途金利分を引いた値も出す")
for d, v, s in pts[1:]:
    y = len([x for x in ds if 20250124 <= x < d]) / 252; z = nav(20250124, d); print(d, s, "実物", v, "合成(つなぎ足)", round(z, 3), "合成(金利・乗換費4.4%/年を控除)", round(z * math.exp(-.044 * y), 3), "年あたりの差", round((v / (z * math.exp(-.044 * y))) ** (1 / y) * 100 - 100, 1), "%")
print("\nゴルナスに追加で年1%/2%/3%かかる場合（全期間 手取り年率/SR/下落, 10年中央/悪い1割）"); B = Mon(); a = B.i0; E = len(B.ym); base = B.R.copy(); s = np.arange(a, E - 120 + 1)
for x in (0, .01, .02, .03):
    B.R = base.copy(); B.R[:, 3] -= x / 12
    for k in ("ゴル50 3倍20 トレ30", "ゴル70 トレ30", "ゴル100"): z = full(B, C[k], a, E); m, _ = port(B, C[k], s, 120, phase=np.arange(len(s)) % 12); q = (m ** .1 - 1) * 100; print(f"  +{x*100:.0f}% {k:20s} {np.median(z[0]):.1f}/{np.median(z[1]):.2f}/{np.median(z[2]):.0f}  {np.median(q):.1f}/{np.percentile(q,10):.1f}")
J = Mon(jpy=True); U = np.array(sorted(fx)); d = J.m.days; r = ret_on(d, fx); i0 = int(J.e[int(np.searchsorted(J.ym, 199612))]); i1 = int(J.e[int(np.searchsorted(J.ym, 200512))])
print("\nアプリを円換算（ドルの手取り曲線×為替の近似, 現金もドル）")
for t, i in (("1997-", i0), ("2006-", i1)):
    v, c, _ = king(J.m, 0, np.zeros(len(d)), i, len(d)); c = c * np.cumprod(1 + r[i:]); mm = J.m.mon[i:]; e = np.r_[np.where(mm[1:] != mm[:-1])[0], len(c) - 1]; x = np.diff(c[e]) / c[e][:-1]; j = J.rf * 0 + J.cash; x = x - j[-len(x):]; print("  ", t, "年率", round((c[-1] / c[0]) ** (252 / len(c)) * 100 - 100, 1), "SR", round(x.mean() / x.std() * 12 ** .5, 2), "下落", round((c / np.maximum.accumulate(c) - 1).min() * 100))
R_ = Mon(real=True); i = int(np.searchsorted(R_.ym, 200705)); z = np.arange(i, len(R_.ym) - 60 + 1); print("\n実在ファンド版 5年 全開始月 n", len(z)); O = {k: (port(R_, C[k], z, 60, phase=np.arange(len(z)) % 12)[0] ** .2 - 1) * 100 for k in ("指数だけ", "3倍50 現金50", "3倍50 トレ50", "3倍50 トレ25 金25", "ゴル50 3倍20 トレ30", "ゴル70 トレ30")}; O["アプリ"] = np.array([(king(R_.m, 0, np.zeros(len(d)), int(R_.e[q - 1]), int(R_.e[q + 59]) + 1)[0] ** .2 - 1) * 100 for q in z])
for k, v in O.items(): print(f"  {k:20s} 中央{np.median(v):.1f} 悪い1割{np.percentile(v,10):.1f} 最悪{v.min():.1f} アプリに勝つ{np.mean(v>O['アプリ'])*100:.0f}%")
