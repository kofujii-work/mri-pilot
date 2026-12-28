"""待機金均衡法の発注ランナー。自分のPCで動かす。moomoo証券の公式OpenAPI(OpenD)だけを使う。

  python -m broker.runner check              口座とデータを読み、提案を出す（発注しない）
  python -m broker.runner propose            提案を承認待ちに積む
  python -m broker.runner approve <ID>       その1件だけ発注する
  python -m broker.runner stop / resume      緊急停止 / 解除

初期設定はデモ取引(paper)。paper だけ auto_paper=true で承認なしの自動発注ができる。
本番(live)は毎回の承認が必須で、環境変数 MRI_PILOT_LIVE=1 も要る。取引ロックの解除は OpenD の画面で自分で行う。
このプログラムはパスワードを扱わない。
"""
import json
import os
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path

from engine.rules import DEFAULTS, kinko

HERE = Path(__file__).resolve().parent
CFG = {"mode": "paper", "auto_paper": False, "symbol": "TQQQ", "market_json": str(HERE.parent / "docs/data/market.json"),
       "host": "127.0.0.1", "port": 11111, "acc_id": 0,
       "max_order_usd": 1000, "max_day_usd": 2000, "limit_slip": 0.003, "max_data_age_days": 4, "max_price_gap": 0.25}


class Refuse(Exception):
    """安全条件に当たったので何もしない。"""


class Ledger:
    def __init__(self, path):
        self.path = Path(path)

    def rows(self):
        return [json.loads(x) for x in self.path.read_text().splitlines()] if self.path.exists() else []

    def add(self, **row):
        row = {"at": datetime.now().isoformat(timespec="seconds"), **row}
        with self.path.open("a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    def pending(self):
        done = {r["id"] for r in self.rows() if r["type"] in ("sent", "expired", "unknown")}
        return {r["id"]: r for r in self.rows() if r["type"] == "proposal" and r["id"] not in done}

    def sent(self):
        return [r for r in self.rows() if r["type"] in ("sent", "unknown")]

    def bought_month(self):
        """直近の買いリバランス月。利確が後にあればリセット。"""
        m = None
        for r in self.sent():
            m = r["month"] if r["order"]["rule"] == "dip" else None if r["order"]["rule"] == "take" else m
        return m


class MoomooBroker:
    def __init__(self, cfg):
        import moomoo as mm
        self.mm, self.cfg = mm, cfg
        self.env = mm.TrdEnv.REAL if cfg["mode"] == "live" else mm.TrdEnv.SIMULATE
        self.t = mm.OpenSecTradeContext(filter_trdmarket=mm.TrdMarket.US, host=cfg["host"], port=cfg["port"], security_firm=mm.SecurityFirm.FUTUJP)
        self.q = mm.OpenQuoteContext(host=cfg["host"], port=cfg["port"])

    def _ok(self, ret, data):
        if ret != self.mm.RET_OK:
            raise Refuse(f"moomoo: {data}")
        return data

    def account(self, sym):
        kw = {"trd_env": self.env, "acc_id": self.cfg["acc_id"], "refresh_cache": True}
        a = self._ok(*self.t.accinfo_query(currency=self.mm.Currency.USD, **kw)).iloc[0]
        cash = a.get("us_cash")
        cash = float(cash if cash not in (None, "N/A") else a["cash"])
        p = self._ok(*self.t.position_list_query(code=f"US.{sym}", **kw))
        if not len(p):
            return {"sym": sym, "qty": 0, "avg": 0.0, "cash": cash}
        r = p.iloc[0]
        avg = r["average_cost"] if r.get("average_cost") not in (None, "N/A") else r["cost_price"]
        if float(r["qty"]) != int(float(r["qty"])):
            raise Refuse("端株があるため自動計算できない")
        return {"sym": sym, "qty": int(float(r["qty"])), "avg": float(avg), "cash": cash}

    def price(self, sym):
        return float(self._ok(*self.q.get_market_snapshot([f"US.{sym}"])).iloc[0]["last_price"])

    def open_orders(self, sym):
        s = self.mm.OrderStatus
        live = [s.WAITING_SUBMIT, s.SUBMITTING, s.SUBMITTED, s.FILLED_PART]
        return len(self._ok(*self.t.order_list_query(status_filter_list=live, code=f"US.{sym}", trd_env=self.env, acc_id=self.cfg["acc_id"], refresh_cache=True)))

    def place(self, o, limit, tag):
        side = self.mm.TrdSide.BUY if o["side"] == "buy" else self.mm.TrdSide.SELL
        d = self._ok(*self.t.place_order(price=limit, qty=o["qty"], code=f"US.{o['sym']}", trd_side=side, order_type=self.mm.OrderType.NORMAL,
                                         trd_env=self.env, acc_id=self.cfg["acc_id"], remark=tag, time_in_force=self.mm.TimeInForce.DAY))
        return str(d.iloc[0]["order_id"])

    def close(self):
        self.t.close()
        self.q.close()


class Runner:
    def __init__(self, cfg, broker, ledger, stop_file, market=None, today=None):
        self.cfg, self.b, self.l, self.stop = cfg, broker, ledger, Path(stop_file)
        self._m, self.today = market, today or date.today()

    def market(self):
        if self._m:
            return self._m
        s = self.cfg["market_json"]
        return json.loads(urllib.request.urlopen(s, timeout=30).read() if s.startswith("https://") else Path(s).read_text())

    def decide(self):
        if self.stop.exists():
            raise Refuse("緊急停止中")
        m, s = self.market(), self.cfg["symbol"]
        for k in (m["asOf"], m["vix"]["date"]):
            age = (self.today - date(k // 10000, k // 100 % 100, k % 100)).days
            if age > self.cfg["max_data_age_days"] or age < 0:
                raise Refuse(f"市場データが古い（{k}）")
        if not m["px"].get(s) or not m["macd"].get(s):
            raise Refuse(f"{s} の価格データがない")
        if self.b.open_orders(s):
            raise Refuse("未約定の注文が残っている")
        price = self.b.price(s)
        if abs(price / m["px"][s]["price"] - 1) > self.cfg["max_price_gap"]:
            raise Refuse(f"価格が前回と離れすぎ（{price} / {m['px'][s]['price']}）。分割の可能性もあるので確認が必要")
        month = self.today.year * 100 + self.today.month
        acc = {**self.b.account(s), "boughtMonth": self.l.bought_month()}
        r = kinko(acc, {"price": price, "month": month, "event": m["vix"]["event"], "macdBlocked": m["macd"][s]["blocked"], "macdReason": m["macd"][s]["reason"]}, DEFAULTS)
        o = r["order"]
        if o and o["rule"] == "event":
            start = m["vix"]["events"][-1][0]
            if any(x["order"]["rule"] == "event" and x.get("event") == start for x in self.l.sent()):
                return {**r, "order": None, "why": "今回のVIXイベントの買いは発注済み"}, month, None
            return r, month, start
        return r, month, None

    def limits(self, o):
        cap = self.cfg["max_order_usd"]
        if o["amount"] > cap:                     # 上限を超えたら黙って分割せず、株数を上限まで減らす
            q = int(cap // o["price"])
            if q < 1:
                raise Refuse("1株が1回の上限額を超える")
            o = {**o, "qty": q, "amount": round(q * o["price"], 2), "why": o["why"] + "（上限額で減らした）"}
        day = sum(r["order"]["amount"] for r in self.l.sent() if r["at"][:10] == datetime.now().isoformat()[:10])
        if day + o["amount"] > self.cfg["max_day_usd"]:
            raise Refuse("1日の上限額を超える")
        return o

    def propose(self):
        r, month, ev = self.decide()
        for i in self.l.pending():                # 古い提案は無効にし、常に最新の1件だけにする
            self.l.add(type="expired", id=i)
        if not r["order"]:
            return r, None
        o = self.limits(r["order"])
        i = f"{self.today:%Y%m%d}-{len(self.l.rows())}"
        self.l.add(type="proposal", id=i, month=month, event=ev, order=o)
        return {**r, "order": o}, i

    def approve(self, i):
        row = self.l.pending().get(i)
        if not row:
            raise Refuse("そのIDの承認待ちはない（発注済みか、期限切れ）")
        if self.cfg["mode"] == "live" and os.environ.get("MRI_PILOT_LIVE") != "1":
            raise Refuse("本番の発注には環境変数 MRI_PILOT_LIVE=1 が必要")
        r, _, _ = self.decide()                   # 承認した時点で条件を計算し直す
        o = row["order"]
        if not r["order"] or (r["order"]["side"], r["order"]["rule"]) != (o["side"], o["rule"]):
            self.l.add(type="expired", id=i)
            raise Refuse("条件が変わったので取り消した。もう一度 propose を")
        o = self.limits({**o, "qty": min(o["qty"], r["order"]["qty"]), "price": r["order"]["price"],
                         "amount": round(min(o["qty"], r["order"]["qty"]) * r["order"]["price"], 2)})
        slip = 1 + self.cfg["limit_slip"] * (1 if o["side"] == "buy" else -1)
        limit = round(o["price"] * slip, 2)
        try:
            oid = self.b.place(o, limit, i)
        except Refuse:
            self.l.add(type="expired", id=i)
            raise
        except Exception:                         # 通信断など。届いたか不明なので再送しない
            self.l.add(type="unknown", id=i, month=row["month"], event=row["event"], order=o, limit=limit)
            raise
        self.l.add(type="sent", id=i, month=row["month"], event=row["event"], order=o, limit=limit, order_id=oid)
        return oid, limit


def main():
    f = HERE / "config.json"
    cfg = {**CFG, **(json.loads(f.read_text()) if f.exists() else {})}
    stop, cmd = HERE / "STOP", sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "stop":
        stop.touch()
        return print("停止した")
    if cmd == "resume":
        stop.unlink(missing_ok=True)
        return print("解除した")
    b = None
    try:
        b = MoomooBroker(cfg)
        r = Runner(cfg, b, Ledger(HERE / f"ledger-{cfg['mode']}.jsonl"), stop)
        if cmd == "check":
            print(json.dumps(r.decide()[0], ensure_ascii=False, indent=1))
        elif cmd == "propose":
            res, i = r.propose()
            print(json.dumps({"id": i, **res}, ensure_ascii=False, indent=1))
            if i and cfg["mode"] == "paper" and cfg["auto_paper"]:
                print("デモ発注:", r.approve(i))
        elif cmd == "approve":
            print("発注:", r.approve(sys.argv[2]))
        else:
            print(__doc__)
    except Refuse as e:
        print("見送り:", e)
    finally:
        if b:
            b.close()


if __name__ == "__main__":
    main()
