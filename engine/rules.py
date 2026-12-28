"""売買ルール。docs/rules.js と同じ判断をする（tests/test_parity.py で突き合わせる）。

どの関数も「提案」を返すだけで、注文はしない。金額はUSD、数量は整数株。
"""
import math

DEFAULTS = {
    "kinko_target": 0.5,      # 原典: 50:50
    "kinko_band": 0.15,       # 原典に数字なし。検証で±15に決めた（research/）
    "core_targets": {"TQQQ": 0.60, "GLDM": 0.30, "EDV": 0.10},   # 原典: 2026年4月時点
    "coef": {"TQQQ": 0.075, "GLDM": 0.018, "EDV": 0.004},        # 投稿例の中ほど(添付資料による)
}


def _o(side, sym, qty, price, why, rule):
    return {"side": side, "sym": sym, "qty": int(qty), "price": price, "amount": round(int(qty) * price, 2),
            "why": why, "rule": rule}


def kinko(acc, mkt, cfg=DEFAULTS):
    """待機金均衡法。
    acc: {sym, qty, avg, cash, boughtMonth}   mkt: {price, month, event, macdBlocked, macdReason}
    """
    p, q, avg, cash = mkt["price"], acc["qty"], acc["avg"], acc["cash"]
    pos, total = p * q, p * q + cash
    if total <= 0:
        return {"action": "none", "why": "資産が未入力", "weight": 0, "order": None}
    w, t, band = pos / total, cfg["kinko_target"], cfg["kinko_band"]
    gap = t * total - pos
    r = {"weight": w, "order": None}
    if q == 0:
        n = math.floor(gap / p)
        return {**r, "action": "buy", "why": "初回。半分を対象資産に入れる",
                "order": _o("buy", acc["sym"], n, p, "50:50で開始", "start") if n else None}
    if mkt["event"] and gap > 0:
        n = math.floor(gap / p)
        return {**r, "action": "event", "why": "VIXイベント中。平均取得単価を無視して50:50へ",
                "order": _o("buy", acc["sym"], n, p, "VIXイベント", "event") if n else None}
    if w > t + band:
        if p <= avg:
            return {**r, "action": "wait", "why": "比率は上だが平均取得単価以下。上回るまで売らない"}
        n = math.floor(-gap / p)
        return {**r, "action": "sell", "why": "上昇で比率が崩れた。50:50へ利確",
                "order": _o("sell", acc["sym"], n, p, "利確リバランス", "take") if n else None}
    if w < t - band:
        if p >= avg:
            return {**r, "action": "wait", "why": "比率は下だが平均取得単価以上。買わない"}
        if acc.get("boughtMonth") == mkt["month"]:
            return {**r, "action": "wait", "why": "今月は買いリバランス済み"}
        if mkt["macdBlocked"]:
            return {**r, "action": "wait", "why": "月足MACDで停止中（" + mkt["macdReason"] + "）"}
        n = math.floor(gap / p)
        return {**r, "action": "buy", "why": "下落で比率が崩れ、買いの条件がそろった",
                "order": _o("buy", acc["sym"], n, p, "買いリバランス", "dip") if n else None}
    return {**r, "action": "none", "why": "許容範囲（35〜65%）の中。何もしない"}


def deposit(acc, price, dep, blocked, cfg=DEFAULTS):
    """入金の配り方。acc["cash"] は入金を足した後の額。

    入金後の全体で目標比率に届く分だけETFを買い、残りは待機金に置く。売らないので、比率が目標を飛び越えることはない。
    月足MACDが買い停止(blocked)の間は、全額を待機金に置く。
    """
    if blocked:
        return None
    pos = price * acc["qty"]
    need = cfg["kinko_target"] * (pos + acc["cash"]) - pos
    n = math.floor(max(0.0, min(need, dep, acc["cash"])) / price)
    return _o("buy", acc["sym"], n, price, "入金で比率をそろえる", "deposit") if n else None


def strength(p_cheap):
    """割安側の累積確率(0〜1) → 買い強度(0〜1)。50%を引いて2倍し、正のときだけ3乗。"""
    return max(0.0, 2 * (p_cheap - 0.5)) ** 3


def core(acc, mkt, cfg=DEFAULTS):
    """長期ポートフォリオ。月1回。
    acc: {cash, pos:{sym:{qty}}, doneMonth}   mkt: {month, event, price:{sym}, cheapZ:{sym}, cheapP:{sym}}
    """
    val = {s: acc["pos"].get(s, {"qty": 0})["qty"] * mkt["price"][s] for s in cfg["core_targets"] if mkt["price"].get(s)}
    total = sum(val.values()) + acc["cash"]
    if total <= 0:
        return {"action": "none", "why": "資産が未入力", "orders": []}
    if mkt["event"]:
        n = math.floor(acc["cash"] / mkt["price"]["TQQQ"])
        o = [_o("buy", "TQQQ", n, mkt["price"]["TQQQ"], "VIXイベント。待機金を一括投入", "event")] if n else []
        return {"action": "event", "why": "VIXイベント中。待機金でTQQQを一括買い", "orders": o}
    if acc.get("doneMonth") == mkt["month"]:
        return {"action": "none", "why": "今月分は実行済み", "orders": []}
    out = []
    for s, t in cfg["core_targets"].items():
        p, z = mkt["price"].get(s), mkt["cheapZ"].get(s)
        if not p or z is None:
            continue
        room = t * total - val[s]
        if z <= -1 and room < 0:
            f = 1 if z <= -3 else 0.5 if z <= -2 else 0.25
            n = math.floor(-room * f / p)
            if n:
                out.append(_o("sell", s, n, p, f"割高。超過分の{f:g}を売却", "trim"))
        elif room > 0:
            k = strength(mkt["cheapP"][s])
            n = math.floor(min(k * cfg["coef"][s] * acc["cash"], room) / p)
            if n:
                out.append(_o("buy", s, n, p, f"買い強度{k * 100:.0f}%", "monthly"))
    return {"action": "orders" if out else "none", "why": "" if out else "今月は買い強度が足りず、動きなし", "orders": out}
