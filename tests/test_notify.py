import copy
from engine.build import freeze
from engine.notify import decide

D = {"asOf": 20261228, "mri": {"mri": 60, "vix": 1, "skew": 1, "cape": 1}, "raw": {"vix": 15, "skew": 150, "cape": 38}, "status": {"VIX": "ok"},
     "vix": {"event": False, "events": [[20250407, 20250505]], "s2": 51, "high": 16}, "macd": {"TQQQ": {"blocked": True, "reason": "x"}}}


def go(old, hour=6, **k):
    d = copy.deepcopy(D)
    for a, b in k.items():
        d[a] = {**d[a], **b} if isinstance(b, dict) else b
    return decide(d, old, hour)


def test_quiet_then_changes():
    s, out, rep = go({})
    assert not out and rep                                     # 初回は報告だけ
    s2, out, rep = go(s)
    assert not out and rep is None                             # 同じ日の2回目は何も送らない
    assert go(s, 23, asOf=20261229)[2] is None and go(s, 6, asOf=20261229)[2]   # 深夜は送らず朝に送る
    a, out, _ = go(s, mri={"mri": 80.2}); assert len(out) == 1
    b, out, _ = go(a, mri={"mri": 79.0}); assert not out
    assert not go(b, mri={"mri": 80.5})[1]                     # 境目の往復では鳴らない
    c, _, _ = go(b, mri={"mri": 70.0}); assert len(go(c, mri={"mri": 81.0})[1]) == 1
    assert "8以下" in go(s, mri={"mri": 7.9})[1][0][0]
    e, out, _ = go(s, vix={"event": True, "events": [[20261229, None]]}); assert "発生" in out[0][0]
    assert not go(e, vix={"event": True, "events": [[20261229, None]]})[1]
    assert "終わり" in go(e)[1][0][0]
    assert "再開" in go(s, macd={"TQQQ": {"blocked": False, "reason": ""}})[1][0][0]


def test_failure_twice_then_recover():
    bad = {"VIX": "取得失敗: HTTP 403"}
    s, _, _ = go({})
    s, out, _ = go(s, status=bad); assert not out
    s, out, _ = go(s, status=bad); assert "取得できていません" in out[0][0]
    s, out, _ = go(s, status=bad); assert not out
    assert "戻りました" in go(s)[1][0][0]


def test_freeze_survives_split():
    old = {20261228: 50.0, 20261229: 52.0}
    assert freeze(old, {20261228: 25.0, 20261229: 26.0, 20261230: 27.0}) == {20261228: 50.0, 20261229: 52.0, 20261230: 27.0}
    assert freeze(old, {20261229: 53.0})[20261229] == 53.0
