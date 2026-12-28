"""市場の状態(MRI 80/8、VIXイベント、MACDの停止/再開、データ取得の失敗)が変わったときだけ GitHub Issue を立てる。保有額は扱わない。"""
import json
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parent.parent
F = R / "store" / "notified.json"


def state(d):
    m = d["mri"]["mri"]
    return {"MRI": "80以上（警戒）" if m >= 80 else "8以下（底に近い）" if m <= 8 else "通常", "VIXイベント": "発生中" if d["vix"]["event"] else "なし",
            **{f"{s}の買い": "停止" if g["blocked"] else "可" for s, g in d["macd"].items()},
            "データ": "一部取得失敗: " + "、".join(k for k, v in d["status"].items() if v.startswith("取得失敗")) if any(v.startswith("取得失敗") for v in d["status"].values()) else "正常"}


if __name__ == "__main__":
    d = json.loads((R / "docs/data/market.json").read_text())
    new, old = state(d), json.loads(F.read_text()) if F.exists() else None
    ch = [f"{k}: {(old or {}).get(k, '—')} → {v}" for k, v in new.items() if (old or {}).get(k) != v]
    if old is not None and ch:
        body = "\n".join(ch) + f"\n\nMRI {d['mri']['mri']} / VIX {d['raw']['vix']}（{d['asOf']}）"
        subprocess.run(["gh", "issue", "create", "--title", ch[0], "--body", body], check=True)
    F.write_text(json.dumps(new, ensure_ascii=False))
