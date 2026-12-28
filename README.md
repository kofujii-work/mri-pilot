# 黒鳥の備え（mri-pilot）

恐怖指数研究所（@Gold_Locks_X）の公開ルールを、データ更新 → 判定 → 注文票 → 発注の順に動かす個人用ツール。非公式。投資助言ではない。

| 場所 | 役割 |
|---|---|
| `engine/` | データ取得、MRI・VIXイベント・月足MACD・買い強度の計算、バックテスト |
| `docs/` | スマホ用アプリ（GitHub Pagesで公開する部分） |
| `broker/` | moomoo証券の公式OpenAPIへの発注。自分のPCで動かす |
| `store/` | 取得済みの市場データ |
| `.github/workflows/update.yml` | 平日の自動更新と通知 |

## 1. アプリを自動更新にする（約15分）

1. GitHubで空のリポジトリ `mri-pilot` を作り、この中身を全部入れる（`.github` を忘れない）。
2. Settings → Actions → General → Workflow permissions を「Read and write」にする。
3. Settings → Pages → Deploy from a branch → `main` の `/docs` を選ぶ。
4. Actions →「データ更新」→ Run workflow。緑になったら `https://<ユーザー名>.github.io/mri-pilot/` をスマホで開き、ホーム画面に追加。
5. 知らせはIssue「お知らせ」「毎日のMRI報告」のコメントで@メンションとして届く（MRI 80以上/8以下、VIXイベントの発生と終了、MACDの停止と再開、2回続いた取得失敗、1日1回のMRI報告）。Watchは不要。止めたいときはそのIssueのUnsubscribe。

無料プランのPagesは公開リポジトリが必要。株数や残高は端末のブラウザにだけ保存され、リポジトリには入らない。端末間の同期はないので、アプリの「バックアップ」を使う。

最初の実行で必ず見ること: アプリの「ルール」→「データの状態」が全部「取得済み」か。Yahooの価格は非公式の配信で、止まることがある。失敗時は前回の値を使い、画面上部に赤い警告が出る。

## 2. デモ取引で自動発注する

1. moomoo証券の口座でOpenAPIを申し込み、OpenDを自分のPCに入れてログインする。
2. `pip install -r broker/requirements.txt`、`cp broker/config.example.json broker/config.json`、`YOUR_NAME` を直す。
3. `python -m broker.runner check` → `propose`。`auto_paper: true` ならデモ口座に自動で発注する。
4. 平日の米国取引時間に `propose` を1日1回、タスクスケジューラやcronで動かす。

米国株のデモ取引を日本の口座のAPIで使えるかは、口座を作ってから `check` で確かめること。まだ実機では試していない。

### 安全装置
- データが4日より古い、価格が前回から25%以上離れた、未約定の注文がある → 発注しない
- 1回1,000ドル、1日2,000ドルの上限（`config.json`）
- 同じ提案は1回だけ。通信が切れて結果が不明なときも再送しない
- `python -m broker.runner stop` で即停止
- 本番は毎回 `approve <ID>` と環境変数 `MRI_PILOT_LIVE=1` が必要。取引ロックの解除はOpenDの画面で自分で行う。パスワードは扱わない

## 3. 段階と、次へ進む条件

| 段階 | 内容 | 次へ進む条件 |
|---|---|---|
| 1 | アプリの自動更新 | 2週間、取得失敗が続かず、MRIが参考アプリと0.1以内で一致 |
| 2 | SBIで手動発注。注文票どおりに入れて約定を記録 | 1か月、記録とSBIの残高が一致 |
| 3 | moomooのデモで自動発注 | 3か月、二重発注なし、提案と約定の差が説明できる |
| 4 | moomooの本番を少額、1件ずつ承認 | 自分で判断 |

SBI証券は自動化しない。規程第17条が、認めていないプログラムでの利用を禁じているため（約款: https://search.sbisec.co.jp/v2/popwin/info/home/yakkan.pdf）。

## 4. 検算

- MRI: 参考アプリの公表値246日分と比べ、最大差0.002ポイント
- VIXイベント: 1997年以降の12回すべて、開始日と終了日が一致
- `pip install pytest && python -m pytest tests`（JS版とPython版の判断の一致、発注の拒否条件など）

## 5. 原典にない部分

- 入金は「入金後に50%へ届く分だけ買い、残りは待機金。月足MACDが停止中は全額待機金」（原典は半分ずつ。比較は `research/deposit.py`）
- 50:50からのずれは15ポイントまで許す（`engine/rules.py` と `docs/rules.js` の `kinko_band`）
- MACDは前月までの確定値で判定
- 買い強度の3乗と係数は、確認できていない投稿に基づく
- 長期の目標比率は待機金を含む全体に対する割合
- VIXイベントの底の判定は未実装。発注ランナーはイベント1回につき1度だけ買いを提案する

初期データは恐怖指数研究所の公開リポジトリ、Cboe、Shiller教授、Yahoo Financeの値から作った。以後は各配信元から直接取る。

## 6. 検証の再現

`research/` に全コードがある。データは Actions の「検証用データの取得」で更新する。gcc が必要。

`python research/run.py`（開始月ごと）→ `research/robust.py`（他市場、並べ替え、金額、費用）→ `research/extra.py`（損益分岐、比率、分割）→ `research/laws.py`（税・頻度・比率・積立の切り分け）。`lab.py` はシラー教授のデータを `/tmp/sp.csv`（datasets/s-and-p-500 の data.csv）から読む。結果のページは `docs/research.html`。
