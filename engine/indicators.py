"""指標の計算。ネットワークに触れない純粋な関数だけを置く。

MRI        : 月次120か月。x の10年平均からの乖離率を出し、その乖離率をさらに10年の平均・標準偏差で標準化して正規分布の累積確率にする。
VIXイベント : 月中高値の常用対数を360か月で標準化。前月時点の +2σ を日中高値が超えた日に開始。
             前月時点の +1σ を日中高値が10営業日続けて下回ったら終了。
"""
import math
import statistics as st

W = 120
VW = 360


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def score(monthly, month, value, log):
    """month の行に value を置いたときの (累積確率, z)。履歴が足りなければ None。"""
    keys = sorted(k for k in monthly if k < month)
    tr = math.log10 if log else float
    x = [tr(monthly[k]) for k in keys[-(2 * W - 2):]] + [tr(value)]
    if len(x) < 2 * W - 1:
        return None
    dev = []
    for i in range(W - 1, len(x)):
        mu = sum(x[i - W + 1:i + 1]) / W
        dev.append((x[i] - mu) / mu)
    z = (dev[-1] - st.mean(dev)) / st.stdev(dev)
    return phi(z), z


def mri(vix_m, skew_m, cape_m, month, vix, skew, cape):
    v, s, c = (score(vix_m, month, vix, True), score(skew_m, month, skew, True), score(cape_m, month, cape, False))
    if None in (v, s, c):
        return None
    vr, sr, cr = 1 - v[0], s[0], c[0]
    return {"mri": (vr + sr + cr) / 3 * 100, "vix": vr * 100, "skew": sr * 100, "cape": cr * 100}


def lognorm_z(monthly, month, value):
    """買い強度用: 直近120か月(当月含む)の対数値に対する z。"""
    keys = sorted(k for k in monthly if k < month)[-(W - 1):]
    if len(keys) < W - 1:
        return None
    x = [math.log(monthly[k]) for k in keys] + [math.log(value)]
    return (x[-1] - st.mean(x)) / st.stdev(x)


def ema(xs, n):
    a, out = 2 / (n + 1), []
    for x in xs:
        out.append(x if not out else out[-1] + a * (x - out[-1]))
    return out


def macd(closes, fast=12, slow=26, sig=9):
    line = [a - b for a, b in zip(ema(closes, fast), ema(closes, slow))]
    s = ema(line, sig)
    return line, s, [a - b for a, b in zip(line, s)]


def macd_gate(closes):
    """確定した月足だけを渡す。買いリバランスを止めるべきなら blocked=True。

    原典「月足MACDが下向きの場合は停止。陰ヒストグラムが拡大中は停止継続、縮小に転じて初めて再開」の読み方:
      ヒストグラムが陰 → 拡大中なら停止、縮小していれば再開
      ヒストグラムが陽 → MACD線が前月より下がっていれば停止
    """
    if len(closes) < 35:
        return {"blocked": True, "reason": "月足が35本に満たない", "hist": None, "prev": None}
    line, _, h = macd(closes)
    if h[-1] < 0:
        b = h[-1] <= h[-2]
        why = "陰ヒストグラムが拡大中" if b else "陰ヒストグラムが縮小に転じた"
    else:
        b = line[-1] < line[-2]
        why = "MACDが下向き" if b else "MACDが上向き"
    return {"blocked": b, "reason": why, "hist": h[-1], "prev": h[-2]}


def vix_events(daily_high):
    """daily_high: {yyyymmdd: 日中高値}。戻り値 (各月の統計, イベント[(開始, 終了 or None)])"""
    days = sorted(daily_high)
    hi = {}
    for d in days:
        hi[d // 100] = max(hi.get(d // 100, 0), daily_high[d])
    keys = sorted(hi)
    lx = [math.log10(hi[k]) for k in keys]
    stat = {}
    for i, k in enumerate(keys):
        j = max(i, VW - 1)          # 360か月たまるまでは最初の360か月の統計で固定
        w = lx[j - VW + 1:j + 1]
        stat[k] = (st.mean(w), st.stdev(w))
    prev = {k: stat[keys[i - 1] if i else k] for i, k in enumerate(keys)}
    lim = lambda d, n: 10 ** (prev[d // 100][0] + n * prev[d // 100][1])
    ev, i = [], 0
    while i < len(days):
        d = days[i]
        if daily_high[d] > lim(d, 2):
            low, run, end = lim(d, 1), 0, None
            for q in range(i + 1, len(days)):
                run = run + 1 if daily_high[days[q]] < low else 0
                if run == 10:
                    end = q
                    break
            ev.append((d, days[end] if end is not None else None))
            if end is None:
                break
            i = end
        i += 1
    return prev, ev
