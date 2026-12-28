"""知らせを GitHub Issue のコメントで送る。@メンションするので、GitHubからメール（とアプリの通知）が届く。保有額は扱わない。

送るもの: MRIが80以上/8以下に入ったとき、1日1回のMRI報告、VIXイベントの発生/終了、月足MACDの停止/再開、データの取得失敗/復旧
  python -m engine.notify           変化があれば送る
  python -m engine.notify --report  今すぐMRI報告を送る（確認用）
  python -m engine.notify --failed  更新そのものが失敗したとき
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

R = Path(__file__).resolve().parent.parent
F = R / "store" / "notified.json"
ALERT, DAILY = "お知らせ", "毎日のMRI報告"
FAILS = 2          # 取得失敗は2回続いたら知らせる
day = lambda d: f"{d // 10000}/{d // 100 % 100}/{d % 100}"


def zone(m, old):
    """境目で行ったり来たりしても何度も鳴らないよう、2ポイント離れるまで状態を保つ。"""
    if m >= 80 or (old == "high" and m >= 78):
        return "high"
    if m <= 8 or (old == "low" and m <= 10):
        return "low"
    return "mid"


def summary(d):
    m, v = d["mri"], d["vix"]
    g = "、".join(f"{s} {'停止' if x['blocked'] else '可'}" for s, x in d["macd"].items())
    return (f"MRI {m['mri']:.1f}（{day(d['asOf'])}）\n\nVIX {d['raw']['vix']}（リスク{m['vix']:.0f}）、SKEW {d['raw']['skew']}（{m['skew']:.0f}）、CAPE {d['raw']['cape']}（{m['cape']:.0f}）\n\n"
            f"VIXイベント: {'発生中' if v['event'] else 'なし'}（基準 {v['s2']:.1f}）\n\n月足MACDの買い: {g}")


def decide(d, old, hour, force=False):
    """(新しい状態, [(件名, 本文)], 報告 or None)"""
    s, out = json.loads(json.dumps(old)), []
    first = "zone" not in old
    m = d["mri"]["mri"]
    z = zone(m, old.get("zone"))
    if z != old.get("zone") and z != "mid":
        out.append((f"MRIが{'80以上' if z == 'high' else '8以下'}になりました（{m:.1f}）", "警戒の水準です。" if z == "high" else "底に近い水準です。"))
    s["zone"] = z
    ev = d["vix"]["events"][-1][0] if d["vix"]["event"] else None
    if ev and ev != old.get("event"):
        out.append((f"VIXイベントが発生しました（{day(ev)}）", f"VIXの高値が基準の{d['vix']['s2']:.1f}を超えました（直近の高値 {d['vix']['high']:.1f}）。イベントの開始は底を意味しません。アプリの「今日」を確認してください。"))
    elif not ev and old.get("event"):
        out.append(("VIXイベントが終わりました", "高値が+1σを10営業日続けて下回りました。"))
    s["event"] = ev
    s["macd"] = dict(old.get("macd", {}))
    for sym, g in d["macd"].items():
        now = "停止" if g["blocked"] else "再開"
        if not first and s["macd"].get(sym) not in (None, now):
            out.append((f"{sym}の買いが{now}しました（月足MACD）", g["reason"] + "。前月までの確定値での判定です。"))
        s["macd"][sym] = now
    cnt, told, new = old.get("fail", {}), set(old.get("told", [])), {}
    for k, v in d["status"].items():
        if v.startswith("取得失敗"):
            new[k] = cnt.get(k, 0) + 1
    bad, ok = [k for k, n in new.items() if n >= FAILS and k not in told], [k for k in told if k not in new]
    if bad:
        out.append(("データを取得できていません: " + "、".join(bad), "前回の値を使って動いています。直るまで、その値を注文に使わないでください。"))
    if ok:
        out.append(("データの取得が戻りました: " + "、".join(ok), "対応は不要です。"))
    s["fail"], s["told"] = new, sorted((told | set(bad)) - set(ok))
    rep = None
    if force or (d["asOf"] > old.get("reported", 0) and hour < 22):     # 深夜を避け、翌朝(UTC6時台)の更新で送る
        rep, s["reported"] = summary(d), d["asOf"]
    return s, out, rep


def gh(*a):
    return subprocess.run(["gh", "api", *a], check=True, capture_output=True, text=True).stdout


def post(state, key, text):
    repo, who = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_REPOSITORY_OWNER"]
    body, ids = f"{text}\n\n@{who}", state.setdefault("issue", {})
    if ids.get(key):
        try:
            gh(f"repos/{repo}/issues/{ids[key]}/comments", "-f", f"body={body}")
            return
        except subprocess.CalledProcessError as e:       # Issueが消されていたら作り直す
            if "404" not in e.stderr and "410" not in e.stderr:
                raise
    ids[key] = json.loads(gh(f"repos/{repo}/issues", "-f", f"title={key}", "-f", f"body={body}"))["number"]


def main():
    s = json.loads(F.read_text()) if F.exists() else {}
    if "--failed" in sys.argv:
        return post(s, ALERT, "**データ更新そのものが失敗しました**\n\nアプリは前回の値のままです。続くようならClaudeに「更新が失敗している」と伝えてください。")
    d = json.loads((R / "docs/data/market.json").read_text())
    s, out, rep = decide(d, s, datetime.now(timezone.utc).hour, "--report" in sys.argv)
    if out:
        post(s, ALERT, "\n\n".join(f"**{a}**\n\n{b}" for a, b in out))
    if rep:
        post(s, DAILY, rep)
    F.write_text(json.dumps(s, ensure_ascii=False))
    print("送信", [a for a, _ in out], "報告" if rep else "")


if __name__ == "__main__":
    main()
