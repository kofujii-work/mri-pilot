"""リスクあたりの成績と、期待外れになる場面。 python research/risk.py"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from laws import *
CF2 = {"今の設定": (3, dict(mode=3, band=.15)), "年1回": (3, cal(252)), "毎月": (3, cal(21)), "TQQQ33年1回": (3, cal(252, w=1/3)), "指数": (1, dict(mode=0, w=1)), "2倍型": (2, dict(mode=0, w=1)), "TQQQ100%": (3, dict(mode=0, w=1))}
def mrets(v, cash, mon):
    e = np.r_[[i for i in range(1, len(mon)) if mon[i] != mon[i-1]], len(mon)] - 1; c = np.cumprod(1 + cash); return v[e][1:] / v[e][:-1] - 1, c[e][1:] / c[e][:-1] - 1
def stat(v, cash, mon):
    r, f = mrets(v, cash, mon); x = r - f; dd = v / np.maximum.accumulate(v) - 1; y = len(v) / 252; cg = (v[-1] / v[0]) ** (1 / y) - 1
    q = np.sort(r)[:max(1, len(r) // 20)]
    return dict(cagr=cg*100, vol=r.std(ddof=1)*12**.5*100, sharpe=x.mean()/x.std(ddof=1)*12**.5, sortino=x.mean()*12/(np.sqrt(np.mean(np.minimum(x,0)**2))*12**.5), calmar=cg/-dd.min(), ulcer=np.sqrt(np.mean(dd**2))*100, cvar=q.mean()*100, skew=((r-r.mean())**3).mean()/r.std()**3)
def full(m, a, b, k):
    lev, c = CF2[k]; o, v = m.curve(a, b - a, lev, **c); return v
print("## 全期間の指標（税・手数料は途中分を含む）")
for n, m in MK.items():
    print("\n" + n, int(m.days[1]))
    for k in CF2: s = stat(full(m, 1, len(m.days), k), m.cash[1:], m.mon[1:]); print(f"  {k:12s}", {a: round(float(b), 2) for a, b in s.items()})
print("\n## NDX 2010-02以降（実物）"); a = int(np.searchsorted(N.days, 20100212))
for k in CF2: s = stat(full(N, a, len(N.days), k), N.cash[a:], N.mon[a:]); print(f"  {k:12s}", {x: round(float(b), 2) for x, b in s.items()})
print("\n## シャープレシオ 20年窓の中央値・最低、指数を上回る割合"); st = [s for s in N.month_starts() if s + 5040 <= len(N.days)][::3]; SH = {k: np.array([stat(full(N, s, s + 5040, k), N.cash[s:s+5040], N.mon[s:s+5040])["sharpe"] for s in st]) for k in CF2}
for k, v in SH.items(): print(f"  {k:12s} 中央 {np.median(v):.2f} 最低 {v.min():.2f} 最高 {v.max():.2f} 指数超え {np.mean(v > SH['指数'])*100:.0f}%")
print("\n## 差は偶然か: 月次を12か月の塊で5000回抽選")
g = default_rng(1); M = {k: mrets(full(N, 1, len(N.days), k), N.cash[1:], N.mon[1:]) for k in CF2}; T = len(M["指数"][0]); X_ = {k: r - f for k, (r, f) in M.items()}; B = {k: [] for k in CF2}
for _ in range(5000):
    i = (g.integers(0, T, T // 12 + 1)[:, None] + np.arange(12)).ravel()[:T] % T
    for k in CF2: x = X_[k][i]; B[k].append(x.mean() / x.std() * 12 ** .5)
for k in CF2: d = np.array(B[k]) - np.array(B["指数"]); print(f"  {k:12s} SR95% {np.percentile(B[k],2.5):.2f}〜{np.percentile(B[k],97.5):.2f}  指数との差 {np.percentile(d,2.5):+.2f}〜{np.percentile(d,97.5):+.2f}  上回る {np.mean(d>0)*100:.0f}%")
print("\n## 試した設定の数の補正(デフレーテッドSR)"); from statistics import NormalDist as ND
tr = [stat(N.curve(1, len(N.days)-1, lev, **c)[1], N.cash[1:], N.mon[1:])["sharpe"] / 12**.5 for k, (lev, c) in ALL.items() if lev == 3 and not k.startswith("w") and k != "x3"]
x = X_["今の設定"]; sr = x.mean()/x.std(ddof=1); n = len(tr); e = 0.5772; s0 = np.std(tr) * ((1-e)*ND().inv_cdf(1-1/n) + e*ND().inv_cdf(1-1/(n*math.e))); sk = ((x-x.mean())**3).mean()/x.std()**3; ku = ((x-x.mean())**4).mean()/x.std()**4
print("設定数", n, "偶然の最高SR(年)", round(s0*12**.5, 2), "DSR", round(ND().cdf((sr-s0)*math.sqrt(T-1)/math.sqrt(1-sk*sr+(ku-1)/4*sr**2)), 3), "指数のSRを基準にした場合", round(ND().cdf((sr-X_['指数'].mean()/X_['指数'].std(ddof=1))*math.sqrt(T-1)/math.sqrt(1-sk*sr+(ku-1)/4*sr**2)), 3))
print("\n## 実際の期間（税込み手取り倍率 / 最大下落）")
def per(m, a, b, t):
    i, j = int(np.searchsorted(m.days, a)), int(np.searchsorted(m.days, b)); y = (j-i)/252; out = []
    for k in ("今の設定", "年1回", "指数", "TQQQ100%"): o, v = m.curve(i, j - i, CF2[k][0], **CF2[k][1]); out.append(f"{k} {o['net']/1e4:.2f}倍/{o['maxdd']*100:.0f}%")
    sm = m.lev[1][i:j]; print(f"{t} {y:.1f}年 荒さ{sm.std()*252**.5*100:.0f}% 金利{m.rf[i:j].mean()*100:.1f}% |", " ".join(out))
per(N, 20000327, 20021009, "ITバブル崩壊"); per(N, 20000327, 20100327, "失われた10年"); per(N, 20000327, 20150327, "その15年"); per(N, 20071031, 20090309, "リーマン"); per(N, 20211119, 20221228, "2022利上げ"); per(N, 20211119, 20231215, "2022→指数が高値回復"); per(N, 20211119, 20261228, "2021年末から今"); per(N, 20180829, 20181224, "2018年末"); per(N, 20200219, 20200608, "コロナV字"); per(N, 20250219, 20250627, "2025関税"); per(MK["SPX"], 19660209, 19820812, "S&P 1966-82"); per(MK["N225"], 19891229, 20030428, "日経89-03"); per(MK["N225"], 19891229, 20240222, "日経 高値回復まで"); per(MK["SOX"], 20000310, 20140630, "半導体2000-14")
i = int(np.where(N.days == max(d for d in N.days if d <= 20260630))[0][0]); per(N, 20260601, 20261229, "今年6月から")
print("\n## 10年の指数の伸び×荒さ → 今の設定の年率（NDX,SPX,日経の10年窓, 税込み）"); rows = []
for n in ("NDX", "SPX", "N225"):
    m = MK[n]; s_ = m.month_starts(); s_ = s_[s_ + 2520 <= len(m.days)]; A = m.run(s_, 2520, 3, mode=3, band=.15)["net"]/1e4; I = m.run(s_, 2520, 1, mode=0, w=1)["net"]/1e4
    for s, a_, b_ in zip(s_, A, I): rows.append((np.prod(1+m.lev[1][s:s+2520])**.1-1, m.lev[1][s:s+2520].std()*252**.5, m.rf[s:s+2520].mean(), a_**.1-1, b_**.1-1))
Z = np.array(rows)
for lo, hi in ((-.2,0),(0,.05),(.05,.08),(.08,.11),(.11,.14),(.14,.3)):
    for vn, c in (("荒さ18%未満", Z[:,1]<.18), ("18%以上", Z[:,1]>=.18)):
        q = Z[(Z[:,0]>=lo)&(Z[:,0]<hi)&c]; 
        if len(q) > 5: print(f"指数{lo*100:.0f}〜{hi*100:.0f}% {vn} n={len(q)} 戦略 中央{np.median(q[:,3])*100:.1f}% 最低{q[:,3].min()*100:.1f}% 指数に勝つ{np.mean(q[:,3]>q[:,4])*100:.0f}%")
X1 = np.c_[np.ones(len(Z)), Z[:,0], Z[:,1]**2, Z[:,2]]; be, *_ = np.linalg.lstsq(X1, Z[:,3], rcond=None); pr = X1@be; print("回帰: 切片,指数の伸び,荒さ^2,金利", be.round(2), "R2", round(1-((Z[:,3]-pr)**2).sum()/((Z[:,3]-Z[:,3].mean())**2).sum(), 2))
print("\n## 円建て（1996年以降の開始月）"); fx = rd("USDJPY"); fk = np.array(sorted(fx)); fv = np.array([fx[k] for k in fk]); F_ = fv[np.maximum(np.searchsorted(fk, N.days, side='right')-1, 0)]
print("為替", fk[0], fv[0], fv[-1])
for y in (5, 10, 20):
    s_ = N.month_starts(19961101); s_ = s_[s_ + y*Q <= len(N.days)]; x = N.run(s_, y*Q, 3, mode=3, band=.15)["net"]/1e4; j = x*F_[s_+y*Q-1]/F_[s_]; print(f"{y}年 n={len(s_)} ドル 中央{np.median(x):.2f} 割れ{np.mean(x<1)*100:.0f}% / 円 中央{np.median(j):.2f} 割れ{np.mean(j<1)*100:.0f}% 円の最悪{j.min():.2f} 為替だけの幅{(F_[s_+y*Q-1]/F_[s_]).min():.2f}〜{(F_[s_+y*Q-1]/F_[s_]).max():.2f}")
i, j = int(np.searchsorted(N.days, 20070622)), int(np.searchsorted(N.days, 20120131)); o = N.run([i], j-i, 3, mode=3, band=.15)[0]["net"]/1e4; print("2007-06→2012-01 ドル", round(o,2), "円", round(o*F_[j]/F_[i],2), F_[i], F_[j])
print("\n## 積立20年: 最後の5年の指数の年率で分ける"); s_ = N.month_starts(); s_ = s_[s_+5040<=len(N.days)]; o = N.run(s_, 5040, 3, mode=3, band=.15, dir=3, cash0=615, contrib=615); x = o["net"]/o["paid"]; e = np.array([np.prod(1+N.lev[1][s+3780:s+5040])**.2-1 for s in s_]); b = np.array([np.prod(1+N.lev[1][s:s+1260])**.2-1 for s in s_]); print("倍率との相関 最後5年", np.corrcoef(e,x)[0,1].round(2), "最初5年", np.corrcoef(b,x)[0,1].round(2)); w = np.argsort(x)[:5]; print("悪い例", [(int(N.days[s_[q]]), int(N.days[s_[q]+5039]), round(float(x[q]),2)) for q in w])
