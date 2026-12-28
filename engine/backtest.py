"""待機金均衡法のバックテスト。判断は前日までの確定値、約定は当日終値、往復とも片道0.5%のコスト。税は含めない。"""
import math
from .indicators import macd_gate, vix_events
from .rules import kinko, DEFAULTS

# 実効FF金利の年平均（おおよその値）。MMF利回りと、合成3倍の借入コストに使う
FF = {1990: 8.1, 1991: 5.7, 1992: 3.5, 1993: 3.0, 1994: 4.2, 1995: 5.8, 1996: 5.3, 1997: 5.5, 1998: 5.4, 1999: 5.0, 2000: 6.2,
      2001: 3.9, 2002: 1.7, 2003: 1.1, 2004: 1.3, 2005: 3.2, 2006: 5.0, 2007: 5.0, 2008: 1.9, 2009: .2, 2010: .2, 2011: .1, 2012: .1,
      2013: .1, 2014: .1, 2015: .1, 2016: .4, 2017: 1.0, 2018: 1.8, 2019: 2.2, 2020: .4, 2021: .1, 2022: 1.7, 2023: 5.0, 2024: 5.1,
      2025: 4.2, 2026: 3.8}


def synth3x(ndx):
    ds, v, out = sorted(ndx), 1.0, {}
    out[ds[0]] = v
    for a, b in zip(ds, ds[1:]):
        r = ndx[b] / ndx[a] - 1
        v *= max(0.0, 1 + 3 * r - (0.0095 + 2 * FF[b // 10000] / 100) / 252)
        out[b] = v
    return out


def events_on(high):
    _, ev = vix_events(high)
    return lambda d: any(a <= d and (b is None or d <= b) for a, b in ev)


def run(px, high, mode="kinko", start=None, cost=0.005, cfg=DEFAULTS, use_event=True, once=True):
    days = [d for d in sorted(px) if not start or d >= start]
    on = events_on(high)
    closes = {}
    for d in sorted(px):
        closes[d // 100] = px[d]
    ms = sorted(closes)
    gate = {}
    for i, m in enumerate(ms):
        gate[m] = macd_gate([closes[k] for k in ms[:i]])
    p0 = px[days[0]]
    # 小数株で計算するため、価格を小さい単位に換算する
    k = 1e-6 / p0
    qty, cash, avg, bought, fired = 0, 1.0, 0.0, None, None
    curve, n, prev = [], {"take": 0, "dip": 0, "event": 0}, None
    for d in days:
        p = px[d] * k
        cash *= 1 + max(0, FF[d // 10000] - .3) / 100 / 252
        if mode == "hold":
            if not qty:
                qty, cash = cash / p, 0
        elif mode == "rebal":
            if prev is None or prev // 100 != d // 100:
                tot = qty * p + cash
                t = tot / 2 / p
                cash = tot - t * p - abs(t - qty) * p * cost
                qty = t
        else:
            ev = use_event and on(d)
            if not ev:
                fired = None
            g = gate[d // 100]
            r = kinko({"sym": "X", "qty": qty, "avg": avg, "cash": cash, "boughtMonth": bought},
                      {"price": p, "month": d // 100, "event": ev and not (once and fired), "macdBlocked": g["blocked"], "macdReason": g["reason"]}, cfg)
            o = r["order"]
            if o:
                q = min(o["qty"], int(cash / (p * (1 + cost)))) if o["side"] == "buy" else o["qty"]
                if o["side"] == "buy" and q > 0:
                    avg = (avg * qty + q * p) / (qty + q)
                    qty += q
                    cash -= q * p * (1 + cost)
                    if o["rule"] == "event":
                        fired = d
                    if o["rule"] == "dip":
                        bought = d // 100
                elif o["side"] == "sell":
                    qty -= q
                    cash += q * p * (1 - cost)
                    bought = None
                if o["rule"] in n:
                    n[o["rule"]] += 1
        curve.append((d, qty * p + cash))
        prev = d
    return curve, n


def stats(c):
    yrs = len(c) / 252
    peak, dd, trough, under, ulong, pk_i = 0, 0, None, 0, 0, 0
    for i, (d, v) in enumerate(c):
        if v > peak:
            peak, pk_i = v, i
        ulong = max(ulong, i - pk_i)
        if v / peak - 1 < dd:
            dd, trough = v / peak - 1, d
    end = c[-1][1] / c[0][1]
    return {"x": round(end, 2), "cagr": round((end ** (1 / yrs) - 1) * 100, 1), "dd": round(dd * 100, 1), "ddDay": trough, "underYears": round(ulong / 252, 1)}
