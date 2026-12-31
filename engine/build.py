"""データを更新して docs/data/market.json を書く。  python -m engine.build [--offline]"""
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import paper
from . import sources as S
from .indicators import lognorm_z, macd_gate, mri, phi, vix_events

ROOT = Path(__file__).resolve().parent.parent
ST, OUT = ROOT / "store", ROOT / "docs" / "data" / "market.json"
ETFS = ["TQQQ", "SOXL", "GLDM", "EDV"]
START = 20261201            # 損益グラフ用の価格を残し始める日
status = {}


def rd(name, n=1):
    p = ST / name
    if not p.exists():
        return {}
    rows = list(csv.reader(p.open()))[1:]
    f = lambda x: float(x) if x != "" else None
    return {int(r[0]): (f(r[1]) if n == 1 else tuple(f(x) for x in r[1:1 + n])) for r in rows}


def wr(name, head, d):
    with (ST / name).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        for k in sorted(d):
            v = d[k]
            w.writerow([k, *("" if x is None else x for x in (v if isinstance(v, tuple) else (v,)))])


def step(key, fn):
    if "--offline" in sys.argv:
        status[key] = "保存済みの値"
        return None
    try:
        r = fn()
        status[key] = "ok"
        return r
    except Exception as e:  # noqa: BLE001
        status[key] = f"取得失敗: {str(e)[:120]}"
        return None


def merge(old, new, jump):
    """新しい値を重ねる。直近の値から jump 倍を超えて飛ぶ新しい日は、誤データとみなして捨てる。"""
    out = dict(old)
    first = lambda v: v[-1] if isinstance(v, tuple) else v
    ref = first(old[max(old)]) if old else None
    for k in sorted(new):
        v = first(new[k])
        if v is None or v <= 0:
            continue
        if ref and k > max(old) and not (ref / jump <= v <= ref * jump):
            print(f"skip {k}: {v} (前 {ref})", file=sys.stderr)
            continue
        out[k] = new[k]
        if k > (max(old) if old else 0):
            ref = v
    return out


def freeze(old, new):
    """損益グラフ用の実際の終値。過去の日は後の株式分割で書き換えられないように固定し、最後の日だけ更新する。"""
    out, last = dict(old), max(old) if old else START
    for k, v in new.items():
        if k > last or (k == last and (k not in out or 0.7 < v / out[k] < 1.4)):
            out[k] = v
    return out


def month_last(d):
    out = {}
    for k in sorted(d):
        v = d[k][-1] if isinstance(d[k], tuple) else d[k]
        if v is not None:
            out[k // 100] = v
    return out


def main():
    vix = merge(rd("vix.csv", 2), step("VIX", lambda: S.cboe("VIX")) or {}, 4)
    skew = merge(rd("skew.csv"), step("SKEW", lambda: S.cboe("SKEW")) or {}, 1.6)
    spx = merge(rd("spx.csv"), {k: v for k, v in (step("S&P500", lambda: S.cboe("SPX")) or {}).items() if k >= 20091102}, 1.3)
    cape = rd("cape.csv", 2)
    now_m = max(spx) // 100
    for k, v in (step("CAPE", S.shiller) or {}).items():
        if k < now_m:                       # 進行中の月は使わない
            cape[k] = v
    dxy, tnx = rd("dxy.csv"), rd("tnx.csv")
    for key, sym, d in (("DXY", "DX-Y.NYB", dxy), ("米10年金利", "%5ETNX", tnx)):
        r = step(key, lambda s=sym: S.yahoo(s, "1d", "2y"))
        if r:
            d.update(merge(d, month_last(r[0]), 1.6))
    wr("vix.csv", ["date", "high", "close"], vix)
    wr("skew.csv", ["date", "close"], skew)
    wr("spx.csv", ["date", "close"], spx)
    wr("cape.csv", ["month", "cape", "e10"], cape)
    wr("dxy.csv", ["month", "value"], dxy)
    wr("tnx.csv", ["month", "value"], tnx)

    base = rd("monthly_base.csv", 2)
    vm = {**{k: v[0] for k, v in base.items()}, **month_last(vix)}
    sm = {**{k: v[1] for k, v in base.items()}, **month_last(skew)}
    cm = {k: v[0] for k, v in cape.items()}

    def cape_day(d):
        k = max(m for m in cape if m < d // 100)     # 最後に確定した月のE10
        return spx[d] / cape[k][1]

    hist = rd("mri.csv", 4)
    both = [d for d in sorted(spx) if d in skew and d in vix and vix[d][1]]
    for d in both:
        if d not in hist:
            r = mri(vm, sm, cm, d // 100, vix[d][1], skew[d], cape_day(d))
            if r:
                hist[d] = tuple(round(r[k], 2) for k in ("mri", "vix", "skew", "cape"))
    wr("mri.csv", ["date", "mri", "vix", "skew", "cape"], hist)
    last = max(hist)

    high = {d: v[0] for d, v in vix.items() if v[0]}
    live = step("VIX速報", S.vix_today)
    if live and live[0] > max(high) and high[max(high)] / 4 < live[1] < high[max(high)] * 4:
        high[live[0]] = live[1]              # 取引中の高値。store/ には書かない
    lim, ev = vix_events(high)
    vd = max(high)
    mu, sd = lim[vd // 100]
    event = bool(ev and ev[-1][1] is None)

    px, gate, raw, splits = {}, {}, {}, []
    for s in ETFS:
        old = rd(f"px_{s}.csv")
        r = step(s, lambda s=s: S.etf(s))
        quote = None
        if r:
            old, quote = r[0], r[1]          # 分配で過去の調整値が変わるため丸ごと入れ替える
            wr(f"raw_{s}.csv", ["date", "close"], freeze(rd(f"raw_{s}.csv"), r[2]))
            splits += [[s, a, b] for a, b in r[3] if a >= START]
            wr(f"px_{s}.csv", ["date", "close"], old)
        raw[s] = sorted(rd(f"raw_{s}.csv").items())
        if not old:
            px[s] = None
            continue
        d = max(old)
        px[s] = {"price": round(quote or old[d], 4), "date": d}
        m = month_last(old)
        if s in ("TQQQ", "SOXL"):            # 待機金均衡法の対象になる銘柄だけ
            gate[s] = macd_gate([m[k] for k in sorted(m) if k < last // 100])

    cz = {}
    c_now = cape_day(last)
    for s, series, value, sign, nm in (("TQQQ", cm, c_now, -1, "シラーPER"), ("GLDM", dxy, dxy[max(dxy)], 1, "ドル指数"), ("EDV", tnx, tnx[max(tnx)], 1, "米10年金利")):
        mth = last // 100 if s == "TQQQ" else max(series)
        z = lognorm_z(series, mth, value)
        cz[s] = {"z": round(sign * z, 4), "p": round(phi(sign * z), 6), "name": nm, "value": round(value, 2), "month": mth}

    ds = sorted(hist)
    keep = [d for i, d in enumerate(ds) if i >= len(ds) - 260 or i % 5 == 0]
    data = {
        "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "asOf": last, "month": last // 100, "status": status,
        "mri": dict(zip(("mri", "vix", "skew", "cape"), hist[last])),
        "raw": {"vix": vix[last][1], "skew": skew[last], "cape": round(c_now, 2), "spx": spx[last]},
        "vix": {"date": vd, "high": high[vd], "s1": round(10 ** (mu + sd), 2), "s2": round(10 ** (mu + 2 * sd), 2), "event": event,
                "events": [list(e) for e in ev]},
        "vixNow": {"date": live[0], "price": live[2]} if live else None, "splits": splits, "px": px, "macd": gate, "cheap": cz, "hist": [[d, hist[d][0]] for d in keep],
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    (OUT.parent / "prices.json").write_text(json.dumps(raw, separators=(",", ":")))
    try:                                     # 仮想の比較。ここが失敗しても、本体の判断と知らせには影響させない
        pp = {}
        for s in paper.SYMS:
            f = f"px_{s}.csv"
            if s not in ETFS and "--offline" not in sys.argv:
                try:
                    wr(f, ["date", "close"], S.yahoo(s)[0])
                except Exception as e:  # noqa: BLE001
                    print("比較用", s, "取得失敗", e, file=sys.stderr)
            pp[s] = rd(f)
        r = paper.write(OUT.parent / "paper.json", pp, {d: v[0] for d, v in vix.items() if v[0]})
        print("比較", r and {k: (v["start"], v["curve"][-1], v["dd"], v["now"], v["log"]) for k, v in r["sets"].items()})
    except Exception as e:  # noqa: BLE001
        print("比較の計算に失敗", repr(e), file=sys.stderr)
    print(json.dumps({k: data[k] for k in ("asOf", "mri", "px", "macd", "cheap", "status")}, ensure_ascii=False, indent=1))
    print("VIX", {k: v for k, v in data["vix"].items() if k != "events"})


if __name__ == "__main__":
    main()
