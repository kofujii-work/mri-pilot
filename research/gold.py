"""金を加える効果。月次、年1回調整、日本の税20.315%と手数料0.495%込み。 python research/gold.py"""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from sharpe import *
me = lambda n, c: {int(d) // 100: v for d, v in sorted(rd(n, c).items())}
rr = lambda d: {b: d[b] / d[a] - 1 for a, b in zip(sorted(d), sorted(d)[1:])}
avg, fut, gld = rr(gd), rr(me("GOLD", 1)), rr(me("GLD", 2)); k_ = sorted(avg)
uns = {b: (avg[b] - .21 * avg[a]) / .79 for a, b in zip(k_, k_[1:])}           # 月平均のならしを戻す
G_ = {k: uns[k] - .001 / 12 for k in uns if k < 200010}; G_.update({k: v - .001 / 12 for k, v in fut.items() if 200010 <= k < 200412}); G_.update({k: v + .003 / 12 for k, v in gld.items() if k >= 200412 and k <= 202612})
A["金"] = G_; ief = rr(me("IEF", 2)); kk = [k for k in ief if k in A["債券"]]; print("債券 合成とIEFの相関", np.corrcoef([ief[k] for k in kk], [A["債券"][k] for k in kk])[0, 1].round(3), "年率", *(round((np.prod([1 + d[k] for k in kk]) ** (12 / len(kk)) - 1) * 100, 2) for d in (ief, A["債券"])))
SX = dict(zip([int(m) for m in []], [])); A["S3"] = monthly(SP.lev[3], SP)
TAX, FEE_ = .20315, .00495
def simt(w, ks, dca=0, per=12, tax=TAX, gshift=0):
    """平均取得単価、年内の損益通算、損失の3年繰越。戻り値: 月末評価額, 売却後の手取り/元本"""
    n = [k for k in w if k != "現金"]; q = {k: 0. for k in n}; bas = {k: 0. for k in n}; cash = 1. if not dca else 0.; paid = cash; yg = wh = 0.; car = [0, 0, 0]; out = []
    def trade(tot, only=None):
        nonlocal cash, yg, wh
        for k in n:
            d = w[k] * tot - q[k]
            if only is not None: d = min(max(d, 0), only)
            if d < 0: f = -d / q[k]; yg += -d * (1 - FEE_) - bas[k] * f; bas[k] *= 1 - f; q[k] += d; cash += -d * (1 - FEE_)
        t = max(0, yg - sum(car)) * tax; cash -= t - wh; wh = t
        for k in n:
            d = w[k] * tot - q[k]
            if only is not None: d = min(max(d, 0), only)
            if d > 0: d = min(d, cash / (1 + FEE_)); q[k] += d; bas[k] += d * (1 + FEE_); cash -= d * (1 + FEE_)
    for i, m in enumerate(ks):
        if i and m // 100 != ks[i - 1] // 100:
            if yg < 0: car[:] = [car[1], car[2], -yg]
            else:
                u = min(yg, sum(car))
                for j in range(3): z = min(car[j], u); car[j] -= z; u -= z
                car[:] = [car[1], car[2], 0]
            yg = wh = 0.
        if dca: cash += dca; paid += dca
        if i % per == 0: trade(cash + sum(q.values()))
        elif dca: trade(cash + sum(q.values()), only=dca)
        for k in n: q[k] *= 1 + A[k][m] + (gshift if k == "金" else 0)
        cash *= 1 + A["現金"][m] * (1 - tax); out.append(cash + sum(q.values()))
    g = yg + sum(q[k] * (1 - FEE_) - bas[k] for k in n) - sum(car); net = cash + sum(q.values()) * (1 - FEE_) - (max(0, g) * tax - wh); return np.array(out), net / paid
B_ = {"TQQQ50 現金50(今)": {"TQQQ": .5, "現金": .5}, "T50 現金40 金10": {"TQQQ": .5, "現金": .4, "金": .1}, "T50 現金30 金20": {"TQQQ": .5, "現金": .3, "金": .2}, "T50 現金25 金25": {"TQQQ": .5, "現金": .25, "金": .25}, "T50 金50": {"TQQQ": .5, "金": .5},
      "T45 現金45 金10": {"TQQQ": .45, "現金": .45, "金": .1}, "T40 現金40 金20": {"TQQQ": .4, "現金": .4, "金": .2}, "T40 現金30 金30": {"TQQQ": .4, "現金": .3, "金": .3}, "T30 現金40 金30": {"TQQQ": .3, "現金": .4, "金": .3}, "T50 債券25 金25": {"TQQQ": .5, "債券": .25, "金": .25}, "T50 債券50": {"TQQQ": .5, "債券": .5}, "NDX100": {"NDX": 1}, "NDX80 金20": {"NDX": .8, "金": .2}}
allk = [k for k in sorted(A["NDX"]) if k >= 198511 and all(k in A[x] for x in ("TQQQ", "金", "現金", "NDX"))]; K1 = [k for k in allk if k in A["債券"]]; print(allk[0], allk[-1], K1[-1])
SR = {}
for t, lo, hi in (("全期間1985-", 0, 9e9), ("1985-2000年8月(金低迷)", 0, 200008), ("2000年9月-2010年", 200009, 201012), ("2011-2018(金停滞)", 201101, 201812), ("2010年3月-", 201003, 9e9), ("2019-", 201901, 9e9)):
    ks = [k for k in K1 if lo <= k <= hi]; print(f"\n{t} {ks[0]}-{ks[-1]} 金の年率 {(np.prod([1+A['金'][k] for k in ks])**(12/len(ks))-1)*100:.1f}%")
    for n, w in B_.items(): v, net = simt(w, ks); s = ms(v, ks); print(f"  {n:18s} SR {s[0]:.2f} 年率{s[1]:.1f} 荒さ{s[2]:.0f} 下落{s[3]:.0f} 手取{net:.2f}倍")
print("\n相関(月次) 金とTQQQ"); 
for t, lo, hi in (("全", 0, 9e9), ("85-99", 0, 199912), ("00-09", 200001, 200912), ("10-19", 201001, 201912), ("20-", 202001, 9e9)): ks = [k for k in allk if lo <= k <= hi]; print(t, np.corrcoef([A["金"][k] for k in ks], [A["TQQQ"][k] for k in ks])[0, 1].round(2), end=" ")
bad = sorted(allk, key=lambda k: A["NDX"][k])[:25]; print("\nNDXが最悪だった25か月の金 平均", round(np.mean([A["金"][k] for k in bad]) * 100, 1), "% 上がった割合", np.mean([A["金"][k] > 0 for k in bad]))
for a, b, t in ((200004, 200209, "ITバブル"), (200711, 200902, "リーマン"), (202112, 202212, "2022"), (202002, 202003, "コロナ"), (202607, 202612, "直近6か月")): ks = [k for k in allk if a <= k <= b]; f = lambda n: round((np.prod([1 + A[n][k] for k in ks]) - 1) * 100); print(t, {n: f(n) for n in ("金", "TQQQ", "NDX")}, "T50現金50", round((port(B_["TQQQ50 現金50(今)"], ks)[-1] - 1) * 100), "T50現30金20", round((port(B_["T50 現金30 金20"], ks)[-1] - 1) * 100), "T40現40金20", round((port(B_["T40 現金40 金20"], ks)[-1] - 1) * 100))
print("\nSRの差は偶然か（12か月塊、4000回、今との差）"); g = default_rng(4); R0 = {}
for n, w in B_.items(): v, _ = simt(w, K1); R0[n] = np.r_[v[0], v[1:] / v[:-1]] - 1 - np.array([A["現金"][k] for k in K1])
T = len(K1); D_ = {n: [] for n in R0}
for _ in range(4000):
    i = (g.integers(0, T, T // 12 + 1)[:, None] + np.arange(12)).ravel()[:T] % T; z = {n: R0[n][i].mean() / R0[n][i].std() * 12 ** .5 for n in R0}
    for n in R0: D_[n].append(z[n] - z["TQQQ50 現金50(今)"])
for n in R0: print(f"  {n:18s} {np.percentile(D_[n],2.5):+.2f}〜{np.percentile(D_[n],97.5):+.2f} 上回る{np.mean(np.array(D_[n])>0)*100:.0f}%")
for y in (10, 20):
    sts = range(0, len(K1) - y * 12 + 1, 1); print(f"\n{y}年 全開始月 n={len(sts)} 一括の手取り年率 / 積立(毎月同額)の倍率"); base = None
    for n in ("TQQQ50 現金50(今)", "T50 現金40 金10", "T50 現金30 金20", "T50 金50", "T40 現金40 金20", "T40 現金30 金30", "T30 現金40 金30", "NDX100", "NDX80 金20"):
        x = []; d = []; dd = []
        for s in sts: v, q = simt(B_[n], K1[s:s + y * 12]); x.append(q); dd.append((v / np.maximum.accumulate(v) - 1).min()); d.append(simt(B_[n], K1[s:s + y * 12], dca=1.)[1] if s % 3 == 0 else np.nan)
        x = np.array(x); d = np.array(d); a = (x ** (1 / y) - 1) * 100; base = x if base is None else base; bd = d if n.startswith("TQQQ50") else bd; e = ~np.isnan(d)
        print(f"  {n:18s} 中央{np.median(a):.1f}% 悪い1割{np.percentile(a,10):.1f}% 最悪{a.min():.1f}% 割れ{np.mean(x<1)*100:.0f}% 今に勝つ{np.mean(x>base+1e-12)*100:.0f}% 下落中央{np.median(dd)*100:.0f} 最悪{min(dd)*100:.0f} | 積立 中央{np.median(d[e]):.2f} 悪い1割{np.percentile(d[e],10):.2f} 最悪{d[e].min():.2f}")
print("\n金の今後の伸びを変えた場合（全期間、金の月次から一定額を引く）"); gm = np.prod([1 + A["金"][k] for k in K1]) ** (12 / T) - 1
for tg in (0, .025, .05, gm):
    sh_ = ((1 + tg) / (1 + gm)) ** (1 / 12) - 1; print(f"金 年{tg*100:.1f}%", {n: tuple(round(float(z), 2) for z in ms(simt(B_[n], K1, gshift=sh_)[0], K1)[:2]) for n in ("TQQQ50 現金50(今)", "T50 現金30 金20", "T50 金50", "T40 現金40 金20")})
print("\nS&P500の3倍で1975年から（別市場、税込み）"); ks = [k for k in sorted(A["S3"]) if k >= 197501 and k in A["金"] and k in A["現金"]]
for t, lo, hi in (("1975-", 0, 9e9), ("1980-2000(金の大不況)", 198002, 200008)):
    kz = [k for k in ks if lo <= k <= hi]; print(t, "金", round((np.prod([1 + A["金"][k] for k in kz]) ** (12 / len(kz)) - 1) * 100, 1), {n: tuple(round(float(z), 2) for z in ms(simt(w, kz)[0], kz)) for n, w in {"S50現50": {"S3": .5, "現金": .5}, "S50現30金20": {"S3": .5, "現金": .3, "金": .2}, "S40現40金20": {"S3": .4, "現金": .4, "金": .2}, "S50金50": {"S3": .5, "金": .5}}.items()})
