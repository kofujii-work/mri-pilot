"""実際のお金を使わない比較。同じ売買ルールで「待機金=現金」と「待機金=金＋トレンド追随」を並べて記録する。

TQQQの売買は今のアプリと同じ(±15、平均取得単価、月足MACD、VIXイベント)。違いは待機金の中身だけ。
金=GLDM、トレンド=AHLT(リキッド・トレンドと同じ運用会社の米国ETF)、現金=BIL(米国短期国債)。
判断は終値、約定は翌営業日。投信の受渡しを待つため、候補がTQQQを買えるのは8営業日後とする。税は含めない。
"""
import json

from .indicators import macd_gate, vix_events

LIVE, BACK = 20261230, 20230901            # 記録を始めた日 / 実在の商品がそろう最初の日
SYMS = ("TQQQ", "GLDM", "AHLT", "BIL", "QQQ")
BAND, WAIT = .15, 8
fee = lambda v: min(v * .00495, 22)


def sim(px, days, gate, ev, res, wait):
    """res: 待機部分の {銘柄: 待機部分の中での割合}。戻り値 (資産の推移, 最後の状態, 売買の記録)"""
    q, cash, log = {"TQQQ": 0.0, **{s: 0.0 for s in res}}, 10000.0, []
    avg, pend, bought, fired = 0.0, None, None, None
    P = lambda s, d: px[s][d]

    def buy(s, v, d):
        nonlocal cash, avg
        v = min(v, cash)
        if v <= 0:
            return
        c = fee(v) if s == "TQQQ" else 0
        n = (v - c) / P(s, d)
        if s == "TQQQ":
            avg = (avg * q[s] + v) / (q[s] + n)
        q[s] += n
        cash -= v

    def sell(s, v, d):
        nonlocal cash
        v = min(v, q[s] * P(s, d))
        q[s] -= v / P(s, d)
        cash += v - (fee(v) if s == "TQQQ" else 0)

    def total(d):
        return cash + sum(n * P(s, d) for s, n in q.items())

    def fill(d, w):
        t = total(d)
        need = {s: max(0, x * t - q[s] * P(s, d)) for s, x in w.items()}
        k = cash / sum(need.values()) if sum(need.values()) > 0 else 0
        for s, v in need.items():
            buy(s, v * k, d)

    goal = {"TQQQ": .5, **{s: x / 2 for s, x in res.items()}}
    fill(days[0], goal)
    curve, prev = [], None
    for i, d in enumerate(days):
        if pend:
            w, kind, n = pend
            if n == 0:                                   # 翌営業日: 多すぎるものを売る
                t = total(d)
                for s in w:
                    if q[s] * P(s, d) > w[s] * t:
                        sell(s, q[s] * P(s, d) - w[s] * t, d)
            due = (wait if kind in ("買い戻し", "VIXイベント") else 0 if wait == 0 else 3)
            if n >= due:
                fill(d, w)
                if kind == "利確":
                    bought = None
                if kind == "買い戻し":
                    bought = d // 100
                log.append([d, kind])
                pend = None
            else:
                pend = (w, kind, n + 1)
        t = total(d)
        curve.append((d, t))
        x, p, on = q["TQQQ"] * P("TQQQ", d) / t, P("TQQQ", d), next((a for a, b in ev if a <= d and (b is None or d <= b)), None)
        if not pend and i:
            if on and on != fired and x < .5:
                pend, fired = (goal, "VIXイベント", 0), on
            elif x > .5 + BAND and p > avg:
                pend = (goal, "利確", 0)
            elif x < .5 - BAND and p < avg and bought != d // 100 and not gate(d // 100):
                pend = (goal, "買い戻し", 0)
            elif len(res) > 1 and d // 10000 != prev // 10000:       # 年の最初に、金とトレンドの割合だけそろえる
                r = {s: q[s] * P(s, d) for s in res}
                if any(abs(r[s] / sum(r.values()) - res[s]) > .05 for s in res):
                    pend = ({"TQQQ": x, **{s: (1 - x) * res[s] for s in res}}, "金とトレンドをそろえる", 0)
        prev = d
    d = days[-1]
    return curve, {s: round(n * P(s, d) / t, 4) for s, n in q.items()} | {"up": round(P("TQQQ", d) / avg - 1, 4), "pend": pend[1] if pend else None}, log


def build(px, high):
    """px: {銘柄: {日: 分配金込みの終値}}"""
    if any(not px.get(s) for s in SYMS):
        return None
    both = sorted(set.intersection(*(set(px[s]) for s in SYMS)))
    m = {}
    for d in sorted(px["TQQQ"]):
        m[d // 100] = px["TQQQ"][d]
    ks = sorted(m)
    memo = {}

    def gate(month):
        if month not in memo:
            memo[month] = macd_gate([m[k] for k in ks if k < month])["blocked"]
        return memo[month]

    ev = vix_events(high)[1]
    out = {"asOf": both[-1], "sets": {}}
    for key, start in (("live", LIVE), ("back", BACK)):
        days = [d for d in both if d >= start]
        if not days:
            continue
        A, sa, la = sim(px, days, gate, ev, {"BIL": 1.0}, 0)
        B, sb, lb = sim(px, days, gate, ev, {"GLDM": .5, "AHLT": .5}, WAIT)
        n0 = px["QQQ"][days[0]]
        N = [(d, (10000 - 22) * px["QQQ"][d] / n0) for d in days]
        dd = lambda c: round(min(v / max(x for _, x in c[:i + 1]) - 1 for i, (_, v) in enumerate(c)) * 100, 1)
        step = 1 if len(days) < 260 else 3
        keep = [i for i in range(len(days)) if i % step == 0 or i == len(days) - 1]
        out["sets"][key] = {"start": days[0], "curve": [[days[i], *(round(c[i][1] / 100 - 100, 2) for c in (A, B, N))] for i in keep],
                            "dd": [dd(A), dd(B), dd(N)], "now": [sa, sb], "log": [la[-8:], lb[-8:]]}
    return out


def write(path, px, high):
    r = build(px, high)
    if r:
        path.write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    return r
