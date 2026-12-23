# V2 売りのサイン（P20 利確）限定実装の結果

日付：2026-12-23（UTC）。実装：Claude Sonnet 5.6（スレッド「売りのサインの通知を実装する」）。
依頼：`docs/tasks/V2_SELL_SIGNAL_DESIGN.md` 第2版の追補 7a634fe の §9。採否：`docs/reviews/V2_SELL_SIGNAL_DECISION_20261223.md`（Rocky さん、D-1〜D-8 を推奨どおり、D-1 は A）。

## 1. ブランチとコミット

| 項目 | 値 |
|---|---|
| ブランチ | `feat/v2-sell-signal-20261223`（PR は作っていない） |
| 開始点 | 4ff16f51c637f375f0561dd313c3f38466361d0b（コードは受領版 7f0a50969b6db396e2d7e3d7b54f0375c863c14a） |
| 試験対象 | adc8c7d95f3184c6af5359767b9dc78046478967 |
| 最終 | この結果文書だけを足したコミット |

コミットは 3 つ：65020e4（実行コード）、6165e20（既存試験の更新）、adc8c7d（新しい試験と前段の範囲の固定）。

## 2. 作ったもの

- `v2_position/`（新規）：`read_position`（台帳と同じコミットの `position.csv` を読む）と `judge_sell`（P20 の価格条件）。比較は Decimal の掛け算だけ。
- `v2_notify/compose.py`：設計 §5.6 の表どおりに売りの部分を組む。`sell` を省くと §5.5 の固定の直しだけの今までの文面。
- `v2_notify/job.py`：DONE の朝だけ判定。判定か文面で例外が出たら「判定していません」で一度だけ組み直し、それも失敗したら売りの部分なしで送る。
- `v2_run/entry.py`：`ledger_commit` があれば読み、記録には `position.state`・`position.record_id`・`sell.status` だけを足す（単価は出さない）。
- `v2_daily_run`：DONE の報告に対象 D の SOXL 終値と定義を持たせるだけ。
- `v2_core/display.py`：詳細の言い回しを §5.5 のとおり直し、`PlainNotice` に値を足す。`_day_parts` の枝の選び方は変えていない。
- `/mnt/project-files/ops/ledger/add_position.py`（リポジトリ外の運用の道具）。

## 3. 試験

- 全件：Python 3.10.20／3.11.18／3.12.3／3.13.18 の各版で **3,170 件合格**（失敗 0。前段 3,112 件＋新規 58 件）。
- 新規 `tests/v2_sell/`：01 文面（§5.1〜5.4 と §5.6 の全マス、HALT・ERROR の詳細の行を一字一句）、02 判定の境界（丸め2通り×手数料2通り、N-02 の反例、market.json の形の終値、切り捨て）、03 台帳の読み取り、04 朝の一巡（history・outbox のキー・送信・終了コードが売りの有無で同じ、例外の差し替え）、05 入口（dry／live、記録に単価が出ない）、06 範囲。
- 欠陥注入：**51 件を入れて 51 件検出**（判定の不等号、u・f、最新行の選び方、未来の行、UNREADABLE と例外が買いへ漏れること、終了コード、記録への単価、文面）。`tests/v2_sell` の 01〜05 で数えた。
- 次段階の模擬：END だけを固定すると連鎖の試験が 2 件失敗し、次の開いた範囲を足すと全件通る（前段と同じ）。
- `add_position.py`：合成の作業リポジトリで、--push なし／あり、同じ時刻の拒否、古い時刻の拒否、全部売却（日付の既定）、複数、不正な単価を確認。

## 4. 既存の試験で変えたもの

| ファイル | 変更 |
|---|---|
| `tests/v2_notice/expected_texts.json`、`test_notice_01_texts.py` | §5.5 の固定の直し、HALT・ERROR の詳細の 1 行 |
| `tests/v2_notify/test_s4b_03_error.py`、`test_s4b_04_text.py` | ERROR の詳細の 1 行 |
| `tests/v2_notify/test_s4b_10_static.py` | `v2_position` と `BUY_*` の import を許可の表に追加 |
| `tests/v2_run/test_s4e_02_once.py` | 差し替えの `morning_job` が追加の引数を受けるように（`**kw`） |
| `tests/v2_run/test_s4e_04_dry_run.py` | 入口の文面と直接実行の文面の差は「報告が無い」の 2 行だけ、として比べる |
| `tests/v2_record/test_rec_08_scope.py` | END を 7f0a509 に固定（1 行） |

## 5. 設計から決めた細部（レビューで確かめてほしい点）

1. `morning_job` に `position=None` のほか `sell_log=None`（記録用の状態を受け取るリスト）を足した。`JobReport`（`v2_notify/values.py`）は変更対象外のため。
2. `PlainNotice` の追加値は `label`・`conclusion`・`today_text`・`today_tail`・`buy_kind`。名前が `today` だと既存の静的監査（時計の `today` 禁止）に当たるので `today_text` にした。
3. 詳細の 1 行は設計の例（到達）にならい、他の状態も書いた。幅の説明は、手数料・丸めとも未確認「手数料込み・丸め方は未確認のため幅を含めて判定」、片方だけ未確認ならその片方だけ、両方確認済み「手数料込み・四捨五入と確認済み、表示の丸めの幅を含めて判定」。
4. 読めないときの詳細には固定の理由の語（`header`・`columns`・`future_row`・`scale` など）だけを出す。値は出さない。
5. 全行を検査し、どこか 1 行でも不正なら UNREADABLE。`record_id` は英数と `._-` の 64 字まで、`observed_at` は `YYYY-MM-DDTHH:MM+09:00` だけ。
6. git の失敗と通常ファイルでない `position.csv` は UNREADABLE、ほかの想定外の例外は NOT_JUDGED。
7. 判定できなかった日（`ErrorResult`）・HALT・ERROR の `sell.status` は NOT_JUDGED。
8. 「保有なし」の日付は `sold_us_session_date`。
9. 境界の手元確認の式の終値は、表示と同じセント丸め。

## 6. 未実施

- 非公開リポジトリ soxl-alert-v2-run への push・workflow の変更・Actions の起動・Discord への送信（いずれもしていない）。`V2_CODE_SHA` は変えていない。
- `position.csv` はまだ作っていない（§8 の本番の手順、各段階の直前に承認）。
- 手順書 `V2_PRIVATE_RUN_GUIDE` への追記（§8-3 の段階）。
- 実 Windows、実送信。
- 楽天の平均取得価額が手数料込みか・丸め方・SOXL の行の数は未確認（分かるまで広い幅で判定）。
- 次は別スレッドの実装レビュー。
