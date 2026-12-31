import json, random, subprocess, copy
from datetime import date, timedelta
from pathlib import Path
import pytest
from engine import rules
from engine.build import merge
from engine.indicators import macd_gate
from broker.runner import CFG, Ledger, Refuse, Runner

ROOT = Path(__file__).resolve().parent.parent


def test_parity():
    """Python版とスマホ版(JS)の判断が2,000通りで一致する。"""
    R, cases = random.Random(7), []
    for _ in range(1000):
        p = round(R.uniform(5, 200), 2)
        cases.append(["kinko", {"sym": "TQQQ", "qty": R.choice([0, R.randint(1, 300)]), "avg": round(p * R.uniform(.5, 1.6), 2), "cash": round(R.uniform(0, 30000), 2), "boughtMonth": R.choice([None, 202612])},
                      {"price": p, "month": 202612, "event": R.random() < .2, "macdBlocked": R.random() < .4, "macdReason": "x"}])
        z = {s: R.uniform(-4, 4) for s in ("TQQQ", "GLDM", "EDV")}
        cases.append(["core", {"cash": round(R.uniform(0, 1e5), 2), "pos": {s: {"qty": R.randint(0, 500)} for s in z}, "doneMonth": R.choice([None, None, 202612])},
                      {"month": 202612, "event": R.random() < .1, "price": {s: round(R.uniform(20, 100), 2) for s in z}, "cheapZ": z, "cheapP": {s: R.random() for s in z}}])
    js = "const R=require('./docs/rules.js');let s='';process.stdin.on('data',d=>s+=d).on('end',()=>console.log(JSON.stringify(JSON.parse(s).map(([f,a,m])=>R[f](a,m)))))"
    out = json.loads(subprocess.run(["node", "-e", js], input=json.dumps(cases), capture_output=True, text=True, cwd=ROOT, check=True).stdout)
    seen = set()
    for (f, a, m), j in zip(cases, out):
        p = getattr(rules, f)(a, m)
        seen.add(p["action"])
        for x, y in zip(p.get("orders") or [p.get("order")], j.get("orders") or [j.get("order")]):
            assert (x is None) == (y is None)
            if x:
                assert abs(x.pop("amount") - y.pop("amount")) < .011
                x.pop("why"), y.pop("why")
                assert x == y
        assert p["action"] == j["action"] and p["why"] == j["why"]
    assert seen == {"none", "wait", "buy", "sell", "event", "orders"}


BASE = {"sym": "TQQQ", "qty": 100, "avg": 50, "cash": 5000, "boughtMonth": None}
MK = {"price": 50, "month": 202612, "event": False, "macdBlocked": False, "macdReason": ""}


@pytest.mark.parametrize("acc,mkt,act", [
    ({}, {}, "none"), ({}, {"price": 80}, "none"), ({}, {"price": 100}, "sell"), ({"avg": 110}, {"price": 100}, "wait"), ({}, {"price": 35}, "none"),
    ({}, {"price": 25}, "buy"), ({}, {"price": 25, "macdBlocked": True}, "wait"), ({"boughtMonth": 202612}, {"price": 25}, "wait"),
    ({"avg": 20}, {"price": 25}, "wait"), ({"avg": 20, "boughtMonth": 202612}, {"price": 25, "macdBlocked": True, "event": True}, "event")])
def test_kinko(acc, mkt, act):
    a, m = {**BASE, **acc}, {**MK, **mkt}
    r = rules.kinko(a, m)
    assert r["action"] == act
    if r["order"]:                       # 約定後はほぼ50:50に戻る
        q = a["qty"] + r["order"]["qty"] * (1 if r["order"]["side"] == "buy" else -1)
        tot = a["qty"] * m["price"] + a["cash"]
        assert abs(q * m["price"] / tot - .5) < m["price"] / tot


def test_strength_and_merge():
    assert rules.strength(.5) == rules.strength(.2) == 0 and rules.strength(1) == 1 and abs(rules.strength(.75) - .125) < 1e-12
    assert merge({20260101: 20.0}, {20260102: 2000.0, 20260105: 21.0}, 4) == {20260101: 20.0, 20260105: 21.0}
    assert macd_gate([100 * 1.02 ** i for i in range(60)])["blocked"] is False
    assert macd_gate([100 * 1.02 ** i for i in range(60)] + [200, 150, 100])["blocked"] is True


class Fake:
    def __init__(self, price=25.0, **a):
        self.p, self.a, self.placed, self.open, self.boom = price, {"sym": "TQQQ", "qty": 100, "avg": 50.0, "cash": 5000.0, **a}, [], 0, False
    def account(self, s): return dict(self.a)
    def price(self, s): return self.p
    def open_orders(self, s): return self.open
    def place(self, o, limit, tag):
        self.placed.append((o, limit))
        if self.boom: raise ConnectionError
        return "1"


def mk(tmp_path, b=None, age=0, today=date.today(), **c):
    d = int(f"{today - timedelta(days=age):%Y%m%d}")
    m = {"asOf": d, "vix": {"date": d, "event": c.pop("event", False), "events": [[20250407, None]]}, "px": {"TQQQ": {"price": 25.0}}, "macd": {"TQQQ": {"blocked": False, "reason": ""}}}
    return Runner({**CFG, **c}, b or Fake(), Ledger(tmp_path / "l"), tmp_path / "STOP", m, today)


def test_runner_flow(tmp_path, monkeypatch):
    r = mk(tmp_path)
    res, i = r.propose()
    assert res["order"]["amount"] <= 1000 and not r.b.placed          # 提案だけでは発注しない
    r.approve(i)
    assert len(r.b.placed) == 1 and r.b.placed[0][1] == round(25 * 1.003, 2)
    with pytest.raises(Refuse): r.approve(i)                          # 二重発注なし
    assert r.propose()[1] is None                                      # 同じ月の2回目は出ない


def test_runner_refuses(tmp_path):
    with pytest.raises(Refuse, match="古い"): mk(tmp_path, age=6).propose()
    b = Fake(); b.open = 1
    with pytest.raises(Refuse, match="未約定"): mk(tmp_path, b).propose()
    with pytest.raises(Refuse, match="離れすぎ"): mk(tmp_path, Fake(price=17.0)).propose()
    r = mk(tmp_path, mode="live"); _, i = r.propose()
    with pytest.raises(Refuse, match="MRI_PILOT_LIVE"): r.approve(i)
    r.stop.touch()
    with pytest.raises(Refuse, match="停止"): r.propose()


def test_unknown_is_not_resent(tmp_path):
    b = Fake(); b.boom = True; r = mk(tmp_path, b); _, i = r.propose()
    with pytest.raises(ConnectionError): r.approve(i)
    with pytest.raises(Refuse): r.approve(i)
    assert r.propose()[1] is None


def test_event_once(tmp_path):
    r = mk(tmp_path, event=True); _, i = r.propose(); r.approve(i)
    assert r.propose()[0]["why"].startswith("今回のVIXイベント")


def test_deposit_never_overshoots():
    R, cases = random.Random(3), []
    for _ in range(2000):
        p, dep = round(R.uniform(5, 200), 2), round(R.uniform(50, 5000), 2)
        cases.append([{"sym": "TQQQ", "qty": R.randint(1, 400), "cash": round(R.uniform(0, 30000) + dep, 2)}, p, dep, False])
    js = "const R=require('./docs/rules.js');let s='';process.stdin.on('data',d=>s+=d).on('end',()=>console.log(JSON.stringify(JSON.parse(s).map(c=>R.deposit(...c)))))"
    out = json.loads(subprocess.run(["node", "-e", js], input=json.dumps(cases), capture_output=True, text=True, cwd=ROOT, check=True).stdout)
    kinds = set()
    for (a, p, dep, _), j in zip(cases, out):
        o = rules.deposit(a, p, dep, False)
        assert (o or {}).get("qty") == (j or {}).get("qty")
        n, tot = (o["qty"] if o else 0), a["qty"] * p + a["cash"]
        w0, w1 = a["qty"] * p / (tot - dep), (a["qty"] + n) * p / tot
        assert n * p <= dep + 1e-6 and n * p <= a["cash"] + 1e-6
        if w0 < .5:
            assert w1 <= .5 + 1e-9                       # 下にいたら50%を飛び越えない
        assert n == 0 or w1 <= .5 + 1e-9
        kinds.add("cash" if n == 0 else "all" if dep - n * p < p else "split")
    assert kinds == {"cash", "all", "split"}
    f = lambda q, c: (rules.deposit({"sym": "T", "qty": q, "cash": c + 600}, 10, 600, False) or {"qty": 0})["qty"] * 10
    assert (f(490, 5000), f(400, 6000), f(600, 4000)) == (350, 600, 0)
    assert rules.deposit({"sym": "T", "qty": 400, "cash": 6600}, 10, 600, True) is None     # MACD停止中は待機金へ


def test_paper():
    """仮想の比較: 値動きがなければ減るのは手数料だけ。大きく上がれば利確し、比率が目標に戻る。"""
    from engine import paper
    ds = [int((date(2026, 1, 5) + timedelta(i)).strftime("%Y%m%d")) for i in range(200) if (date(2026, 1, 5) + timedelta(i)).weekday() < 5]
    flat = {s: {d: 50.0 for d in ds} for s in paper.SYMS}
    c, now, log = paper.sim(flat, ds, lambda m: False, [], {"GLDM": .5, "AHLT": .5}, 8)
    assert abs(c[-1][1] - (10000 - 22)) < 1 and not log and abs(now["GLDM"] - .25) < .01
    up = {**flat, "TQQQ": {d: 50.0 if i < 20 else 110.0 for i, d in enumerate(ds)}}
    c, now, log = paper.sim(up, ds, lambda m: False, [], {"GLDM": .5, "AHLT": .5}, 8)
    assert [k for _, k in log] == ["利確"] and abs(now["TQQQ"] - .5) < .01
    dn = {**flat, "TQQQ": {d: 50.0 if i < 20 else 20.0 for i, d in enumerate(ds)}}
    c, now, log = paper.sim(dn, ds, lambda m: False, [], {"GLDM": .5, "AHLT": .5}, 8)
    assert [k for _, k in log] == ["買い戻し"] and ds.index(log[0][0]) == 20 + 1 + 8 and abs(now["TQQQ"] - .5) < .01
    assert not paper.sim(dn, ds, lambda m: True, [], {"BIL": 1.0}, 0)[2]          # MACDが停止中なら買わない
    assert [k for _, k in paper.sim(dn, ds, lambda m: True, [(ds[30], None)], {"BIL": 1.0}, 0)[2]] == ["VIXイベント"]
