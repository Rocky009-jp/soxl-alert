# V2 S4-E E-4 実送信の試験 記録

日付：2026-12-13（UTC）。対象：手順書 `docs/ops/V2_PRIVATE_RUN_GUIDE.md`（2c7320f）の「E-4」と §12、E-3 の合否記録（docs/reviews/V2_RUN_S4E_E3_RECORD_20261124.md、4b69377）の条件。非公開リポジトリ `Rocky009-jp/soxl-alert-v2-run`。

## 1. 承認と経過

- 着手の承認：Rockyさん「E-4に進めてください」（2026-11-24T00:31:47Z）。
- E-3 の条件（比率の強調を E-4 の前に）：受領版 090dfcee60472f75acd4eb3f253e1d34e3b0cf04（受領記録 894694a）。
- 秘密の登録：Rockyさん「登録した」（2026-12-13T10:11:18Z）。値は Claude に見せていない。
- 受信の確認：Rockyさん「完了です。問題ないです」（2026-12-13T10:14:19Z）。

## 2. workflow の変更（非公開 main 5a32eb4、2026-11-24）

- `V2_CODE_SHA` を 2c7320f から 090dfce へ。
- モードを決めるステップ `mode` を分け（case の 1 行は同じ）、`$GITHUB_OUTPUT` の値が `live` のときだけ実行のステップへ `V2_DISCORD_WEBHOOK_URL` を渡す（E-0 確認 TP-01）。`V2_MODE: dry` のまま（定時の実行は送信しない）。
- 新しい版の dry 確認：run 45298159050（2026-11-24T00:33:45Z）、code_version 090dfce、`SKIPPED_CLAIMED`、終了 0。以後 12-12 まで毎朝の定時（dry）はこの版で動いた。

## 3. 実送信

| 段 | run | 結果 |
|---|---|---|
| `init --mode live`（start_after 2026-11-05、§12 の「試運転と同じ日」） | 49096843575（2026-12-13T10:11:47Z） | state・outbox とも INITIALIZED、`v2-state` 3a50f6d・`v2-outbox` 8cefdc3、秘密は伏字で渡った |
| `morning --mode live` | 49096901829（10:12:24Z） | DONE、鍵 `2026-12-11-morning`、delivery・send_status とも **SENT**、取得 4、境界の後の 25 セッション（11-06〜12-11）を追いつき、morning_job 39.63 秒、outbox_files 3、終了 0 |

- 対象 D=2026-12-11（日曜の実行のため閉じた最後のセッション）、F&G 24、合図なし。
- 状態の照合：本番の `v2-state` と試運転の `v2-dry-state` の `current_state`（armed FALSE、streak 0、prev_normal_raw FALSE、fixed_decision fg-2026-12-11）が一致。
- 文面：試運転の同じ D の文面と、入力の SHA256 先頭 12 桁（取り直した市場データ）の 1 行だけが違い、ほかは同じ。outbox には「ローカルプレビュー（実送信なし）」の元の文面を保存、送る直前だけ「【詳細】」に置き換える設計。

## 4. 確かめたこと（手順書の E-4）

| 項目 | 結果 |
|---|---|
| 届いた文面の見出しが「【詳細】」 | Rockyさんが確認、問題なし |
| メンションが起きていない（@everyone 等） | Rockyさんが確認、問題なし |
| 1 通だけ届いた | Rockyさんが確認、問題なし |

## 5. 結論と次

- **E-4 合格**。
- 定時の実行は `V2_MODE: dry` のまま。本番の参照（`v2-state`・`v2-outbox`・`v2-market`）は、E-5 で `live` にするまで手動の live 以外では進まない。E-5 の最初の朝は 12-11 の後のセッションを台帳から追いつく。
- E-5（`V2_MODE: live` のコミット）は Rockyさんの別の承認で行う。その前に手順書 §1・§4（外部起動、トークンの更新、D-5）と受領記録の P-02（再送と 1900 字超の朝は 1 行目が比率にならない）の 1 行を足す。
- Actions：E-4 で使った run は 3 回（dry 確認 1、init 1、morning 1）。
