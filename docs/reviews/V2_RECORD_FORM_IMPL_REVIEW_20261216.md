# V2 判定と指数の記録（Googleフォーム）限定実装のレビュー

日付：2026-12-16（UTC）。レビュー：Claude Fable 5.2（セッションのモデル。effort はスレッド起動時の指定が high、実際に適用された値は確認できていない）。
Rocky さん（2026-12-16T02:18:27Z）：「推奨通り進めてください。実装はOpus5.5High、その後FableHighにレビューを回してください。記録は可能なら試運転から取ってください。」
実装とは別のスレッドで行った。コードは直していない。PR は作っていない。非公開リポジトリ soxl-alert-v2-run・workflow・秘密・`V2_CODE_SHA`・Actions・実際の Google（docs.google.com）・Discord には触れていない（読んでもいない）。

## 1. 対象・参照

| 項目 | 値 |
|---|---|
| 設計 | `docs/tasks/V2_RECORD_FORM_DESIGN.md` 第2版（資料ブランチ `docs/v2-record-form-20261216`、`a695ce2`）。設計レビュー `docs/reviews/V2_RECORD_FORM_DESIGN_REVIEW_20261216.md`（同、§9 が第2版の再確認 `e36199f`、RP-01〜RP-03） |
| 基準（コード開始） | `d706083391261e9ffd18afa64732bbc8c545ca15`（通知の文面の受領版、いまの `V2_CODE_SHA`） |
| 試験対象 | `2749db253ecb2453b42d5f33fddf1fc4509fc41c`（`feat/v2-record-form-20261216`） |
| 最終（結果文書） | `7f0a50969b6db396e2d7e3d7b54f0375c863c14a`（`docs/tasks/V2_RECORD_FORM_RESULT.md` の1ファイルだけ。2749db2 とコード・試験の差なし） |
| 読んだもの | `CLAUDE.md`、設計第2版の全文、設計レビュー §9、結果文書、`git diff d706083 2749db2` の全体（`v2_record/` 6ファイル 794 行、`tests/v2_record/` 9ファイル、`docs/ops/V2_RECORD_STEP_TEMPLATE.yml`、前段の範囲試験の1行）。呼び出し先の既存コード：`v2_git_store/git.py`・`outbox.py`、`v2_notify/outbox.py`、`v2_inputs/market.py`・`ledger.py`、`v2_history/validate.py`・`values.py`、`v2_history_publish/read.py`、`v2_persistence/events.py`・`codec.py`（保存の形）、`v2_core/transition.py`・`state.py`・`display.py`（`bstar`・通知の詳細）、`tests/v2_run/test_s4e_13_static.py`（J-01 の根拠） |
| 実装者の資料 | 共有フォルダ `implementation/record_form_20261216/`（`mutate.py`、`mutation_results.json`、`mutation_r12.json`、`full_<版>.log`、`next_stage_sim_out.txt`） |
| 未取得・読んでいないもの | 非公開リポジトリの workflow・本番の history.json・outbox（触れない指示のため）。実際の Google フォームの応答 |
| リモート参照 | 開始時 147 行（`git ls-remote`）。push の後は §7 |

## 2. 結論

**受領を推奨。重大 0・通常 0・提案 6。** 受領版は最終 `7f0a509`（コードは試験対象 `2749db2` と同じ）、次段階の範囲試験の END も `7f0a509`。

- 設計第2版の §8 の範囲どおり。既存のコード・試験で変わったのは、前段の範囲試験の END を d706083 に固定した1行だけ（`git diff --name-status` と範囲試験 REC-08 の両方で確認）。判定・状態・outbox・Discord 送信には触れていない。`v2_record` が書くのは `v2-record` への push だけ。
- 行は `validate_history` が通った履歴の `effective_seqs` にある APPLY からだけ作る（N-03）。「送る→印」、1行ごとに1コミット＋1 push、90 秒の予算、最大 40 行（N-02）。専用の opener は 3xx を1つも追わず、本物の opener を 127.0.0.1 で試している（N-04）。通知の列は3値（N-05）。秘密・フォーム ID・`entry` 番号・URL・応答の本文・例外の文は、出力・要約・印・コミットの文のどこにも出ない。
- 17 列の値は設計 §4・§4.1 の表と一致する。本物のコアの遷移 7,776 通りを保存の形にして行を作り、結論・合図の種類・比率が通知の選び方（`ratio_emphasis`）と全部一致し、`record_row_invalid` になるものは無かった（§5 の 3）。
- 2749db2 で既存と新規の全 3,112 件が Py3.10〜3.13 で合格（私の実行）。独立の欠陥注入 36 件：検出 22、等価 4、試験の穴 10。**見逃した 10 件はどれも試験が弱い所で、コードは正しい**（P-04）。
- 提案 6 件はどれも受領を止めるものではない。**P-01（失敗の原因の語を出す）だけは、本番の §7.8 の最初の手動実行より前に入れると、秘密の形が違ったときに原因がすぐ分かる**（Claude は秘密の値を見ないため）。入れなくても動作は正しい。

## 3. 指摘

重大：なし。通常：なし。

| ID | 重大度 | 根拠 | 影響 | 修正案 | 確認方法 |
|---|---|---|---|---|---|
| P-01 | 提案 | `v2_record/entry.py` `_go` の `raise Stop("config", error.code)`、`_row` の `raise Stop("row", error.code)`。`RecordError` が持つ field（`form.py`：missing・characters・url・scheme・host・path・query・entry・entry_repeated・key_unknown・key_repeated・key_missing、`rows.py`：run_class・rules・ratio・observed_at・row・armed・streak・soxl など）を捨てている | 秘密の事前入力リンクの形が違うと `record.failed: record_config_invalid` としか出ない。Claude は秘密の値を見ないので、どこが違うか（編集用 URL を貼った／キーが足りない／同じキーが2つ／http）を Rocky さんに1つずつ聞くことになる。§7.8 の最初の手動実行で起きやすい。`record_row_invalid` も、本番の履歴を読まないとどの欄かが分からない | `record.failed: record_config_invalid（key_missing）` のように field を足す（または `record.failed_field` の行）。field はコードに書いた決まった語だけで、値・URL・番号を含まない（`parse_prefill` と `rows.py` の raise を全部確認した） | 各 field の語が出ること。REC-06 の漏れの検査がそのまま通ること |
| P-02 | 提案 | `v2_record/form.py` `post`：HTTP 200 と URL の一致を確かめた後の `response.read(MAX_BODY)` が try の中にある | 200 を受けた後で応答の本文が 15 秒止まると `timeout` になり、印が付かず、次の朝に同じ行をもう1回送る。Google は行を受け取って 200 を返しているので、確実に2行になる。127.0.0.1 のサーバーで再現（§5 の 5）。起きるのはまれで、二重は1行だけ | 200 かつ URL 一致なら、本文は読まずに閉じる（または読み取りの失敗を成功のままにする）。本文は使っていない | 200 の後で本文が止まるサーバーで `post` が None を返す試験 |
| P-03 | 提案 | `v2_record/marks.py` `Marks.read`（印のファイル1つにつき `git cat-file` を1回）、`entry.py` `outbox_snapshot`（outbox のファイル1つにつき1回） | 毎朝の読み取りが日数に比例して増える。この作業環境での実測：印 250 個（1年）で 7.1 秒・outbox 501 ファイルで 14.2 秒、750 日（3年）で 22.4 秒・43.4 秒（§5 の 6。Actions のランナーでは未計測。git の起動はここより速いはず）。読み取りは 90 秒の予算に入るので、長く続けて予算を過ぎると、毎朝 `stopped_by: budget`・`sent: 0`・終了 0 で1行も入らなくなる。当面（1〜2年）は問題にならない | outbox は送る D の名前（`<D>-morning.`）で始まるファイルだけ blob を読む。印は名前の一覧だけ先に見て、blob は `git cat-file --batch` の1回で読む（`Git.run` に標準入力を渡せる）。あわせて、1行も送らずに budget で止まった回は終了 1 にする | 印 750 個・outbox 1,500 ファイルで読み取りが数秒に収まること |
| P-04 | 提案 | 独立の欠陥注入で見逃した 10 件（§5 の 4 の表）。主なもの：X23 SOXL の終値を配当込みの調整後終値（`v[1]`）に変えても落ちない（合成データの SOXL が終値＝調整後終値のため）、X26 `--code-version` の形の検査を外しても落ちない（形の違う値が印に入ると、次の朝から `record_marks_invalid` で止まり続ける）、X18〜X20 印のファイルの検査（ファイルでない項目・名前と中の日付の不一致・event_hash の形）、X32 301・308 を追うようにしても落ちない（127.0.0.1 の試験は 302・303・307 だけ）、X17 `replace=False`（J-12 の `mark_exists`）の試験が無い | いまのコードは正しい。あとの変更でこれらを壊しても試験が知らせない。X23 は、SOXL の分配落ちがあると過去の日の SOXL 終値・b* が全部ずれる変更なので、優先して足すとよい | 合成の market.json の SOXL を 終値≠調整後終値 にする。`--code-version` に SHA でない値・空を渡して印が `unknown` になる試験。印の参照に 木・名前と中身の日付が違うファイル・event_hash が 64 桁でないファイルを置く試験。127.0.0.1 に 301・308 を足す。同じ名前の印がすでにある head で `mark_exists` | §5 の 4 の変異がそれぞれ落ちること |
| P-05 | 提案 | `v2_record/entry.py` `_go`：dry でも `batch = pending[:MAX_ROWS]`。dry は印を読まないので pending は開始の境界より後の全部 | dry（手で確かめるとき用、J-09）は古い方から 40 行だけを検査する。有効な APPLY が 40 件を超える 2027 年1月上旬からは、最新の行を dry で確かめられない（`--start-after` を渡せば見られる） | dry は全部の行を検査する（送らないので上限は要らない）。または手順書に `--start-after` を書く | dry で 41 件以上の履歴の `record.rows_checked` |
| P-06 | 提案 | `v2_record/rows.py` `whole`（J-05）：F&G に小数があるときは小数2桁に四捨五入 | 24.996 は「25.00」になり、理由に書かれた「帯の境を越えて見えない」が小数3桁以下では成り立たない。通知は `%g`（丸めない）。本番の台帳は整数だけなので実害は無い | 小数があるときは通知と同じ `%g` で出す（次に触るとき） | `whole(24.996)` が 25 台にならないこと |

## 4. 見てほしい点（開始プロンプトの 1〜8）と判断 J-01〜J-12

| # | 点 | 結果 |
|---|---|---|
| 1 | 判定・状態・outbox・Discord に触れない | 確認。`git diff --name-status d706083 7f0a509`：変更（M）は `tests/v2_notice/test_notice_02_scope.py` の1行だけ、ほかは全部追加（A）で、`v2_record/`・`tests/v2_record/`・ステップのひな形・結果文書。`v2_record` は `v2_run` を import せず、git は `v2_git_store.Git` だけ（fetch は `refs/v2remote/` へ、push は `v2-record` だけ）。REC-04 が実行の前後で `v2-state`・`v2-outbox`・`v2-market`・`v2-ledger` の head が同じことを確かめている |
| 2 | 行の元は `effective_seqs` の APPLY だけ（N-03） | 確認。`read_history_bytes`（＝`decode_history`＋`validate_history`）が通らなければ何も送らない。seq は配列の位置と同じ（`validate._audit_chain`）。置き換えられた APPLY は行にならない（REC-05、v2_history の例 R1）。印のある D の event_hash が違う・APPLY が無くなった → 送らず `record.changed`（J-07） |
| 3 | 二重送信・取りこぼし（N-02） | 確認。順は POST → 印のコミット → push。push が OK のときだけ次の行へ。予算は POST の前に毎回確かめる（最初の POST の前も）。`Marks.read` は git の失敗を `record_marks_unreadable` で止め、空として読まない（`Git.fetch` が None を返すのは ls-remote が空のときだけ）。私の実行：3行送った後、4行目の POST と印の間でプロセスを止めた形にすると、次の回に二重になるのはその1行だけ。push が届いたのに UNCERTAIN と読めた回は、次の回にその行を送らない（§5 の 5） |
| 4 | リダイレクトを追わない opener（N-04） | 確認。`NoRedirect.redirect_request` は常に None なので 301・302・303・307・308 のどれも追わない。REC-03 は `make_opener({})`（本番と同じクラス、プロキシだけ外す）を 127.0.0.1 の本物のサーバーへ向けている。200 以外・3xx・別の URL の 200（J-08）は失敗。試験に無い 301・308 は P-04 |
| 5 | 通知の列の3値（N-05）と J-02 | 確認。`LocalOutbox.status`・`resend_ids` は、`GitOutbox.load`・`resend_ids` が取得の後で呼ぶ基底クラスの関数そのもの。写しの作り方（木の全ファイルを `xb` で書く、`file_sync_only`）も `GitOutbox._rebuild` と同じ。違うのは git の失敗の扱いだけ（DAMAGED として「不明」に残さず、その回を止める＝RP-01）。状態の決め方は変わっていない |
| 6 | 秘密などが出ない | 確認。出力は決まった語・日付・数・秒だけ。`FormConfig` は repr 固定・`__slots__`。例外は型の名前と（文字列の）code だけ。印は d・event_hash・sent_at・code_version、コミットの文は `v2 record <D>`。ステップを本物のプロセスとして動かして標準エラーが空であることも確認（§5 の 5）。時間切れで止められたときの Python のトレースバックは、ソースの行だけで値を含まない |
| 7 | J-01（別ファイルのひな形） | 妥当。`tests/v2_run/test_s4e_13_static.py` 264 行が、ひな形の全文に `secrets.` が無いことを確かめている。§2.1 の YAML をひな形に足すと受領済みの E-0 の試験が落ち、「既存の試験は変えない」とぶつかる。別ファイルの中身は設計の YAML と1字ずつ同じ（REC-07）。公開のひな形が本番の workflow（E-4 のモードのステップ）より古いままなのは、今回の範囲の外 |
| 8 | 17 列（設計 §4・§4.1） | 確認。設計の例（D=2026-12-15）の 17 列が固定値で一致（REC-01）。保存の形は `v2_persistence/events.py` と照合：F&G は float（22.0 → 「22」）、時刻は `utc_text` の形（秒の小数あり・なしの両方を読める）、比率は int、`state_after` の armed は TRUE／FALSE／UNKNOWN、streak は 0 以上の int。SOXL 終値は market.json の close（`series_of` の `soxl_close` と同じ `v[0]`）、b* は `display.bstar` そのもの、丸めは通知の `_cents` と同じ四捨五入 |

| 判断 | 当否 |
|---|---|
| J-01 | 妥当（上の 7） |
| J-02 | 妥当（上の 5）。取得が1回になり、D ごとの fetch が予算を食わない |
| J-03 | 妥当。§7.8 の手順に「1回目で全部入らなければもう1回手動で起動するか次の朝を待つ。`stopped_by: budget` は正常」を足す（§6） |
| J-04 | 妥当。本番と試験の opener の違いはプロキシだけ（REC-03 `Handlers`） |
| J-05 | 妥当（P-06 の小さな点） |
| J-06 | 妥当。行は直せないので、market.json の一時的な失敗で空欄の行を残さない |
| J-07 | 妥当。置き換えで D の APPLY が無くなった場合も「変わった」に数える |
| J-08 | 妥当（2つ目の守り） |
| J-09 | 妥当（P-05） |
| J-10 | 妥当。秘密の誤りは、最初に送る行がある朝に `record_config_invalid` で出る |
| J-11 | 妥当。検査に通った履歴では同じ D の有効な APPLY は1つなので起きない（試験なし、変異 X08 は等価） |
| J-12 | 妥当。`mark_exists` の試験は無い（P-04 の X17） |

## 5. 実際に行った確認と結果

資料は同じブランチの `docs/reviews/v2_record_form_impl_review_20261216/`。

1. **差分**：`git diff --name-status d706083 7f0a509`（M 1・A 17）、`git diff 2749db2 7f0a509`（結果文書だけ）、設計は a695ce2 と e36199f で同じ（差は設計レビューの §9 だけ）。
2. **全件試験**（開始点までの履歴を持つクローンの作業木、版ごとに別の作業木、実装者の `runall.sh`、`-B -W error::ResourceWarning`）。2749db2 で：

   | Python | 件数 | 失敗 |
   |---|---|---|
   | 3.10.20 | 3,112 | 0 |
   | 3.11.18 | 3,112 | 0 |
   | 3.12.3 | 3,112 | 0 |
   | 3.13.18 | 3,112 | 0 |

   23 ディレクトリすべて合格、`v2_record` は 97 件、`v2_persistence_local` の skipped 4 は既存のまま。ログ `full_310.log`〜`full_313.log`。最終 7f0a509 の作業木でも `tests/v2_record`（97）・`tests/v2_scope_chain`（34）・`tests/v2_notice`（83）が Py3.12 で合格（範囲試験は HEAD を読むため）。
3. **本物のコアとの突き合わせ**（`prop_core.py`）：armed 3 × streak 4 × 前日 normal_raw 3 × F&G 9（0・10・24.99・25・27・29.99・30・55.5・100）× 市場側の条件 24 ＝ 7,776 通りを `apply_transition` → `serialize_transition` → `row_values`。拒否 0。結論・合図の種類・比率は `display.ratio_emphasis`（通知が強調する規則）と全部一致、合図の準備・連続は `next_state` と一致。同時に MET／UNCONFIRMED になる規則は常に1つ（規則の順は結果を変えない）。内訳：合図なし 5,640、極端恐怖 成立 864・未確認 864、通常買い 成立 48・未確認 144、トレンド参加 216。
4. **独立の欠陥注入**（`mutate_rev.py`、36 件、実装者の 52 件と重ならないもの。Py3.12、対象の試験モジュールだけ）：検出 22（うち X34 は台本の確認用）、見逃し 14。

   | 見逃し | 変えた所 | 分類 |
   |---|---|---|
   | X08 | 有効な鎖に同じ D が2つあるとき最初の方を使う（J-11） | 等価（検査に通った履歴では起きない） |
   | X10 | 事前入力リンクのクエリをゆるく読む | 等価に近い（`=` の無い断片を捨てるだけ。キーの検査は残る） |
   | X30 | 予算の比較を `>=` から `>` に | 等価に近い（ちょうど 90 秒の境だけ） |
   | X33 | 予算の確認を行の間の 1 秒の前に | 等価に近い（1 秒の差） |
   | X17 | 印を `replace=True` で足す（J-12） | 試験の穴 |
   | X18 | `v2-record` のファイルでない項目を黙って飛ばす | 試験の穴（コードは `record_marks_invalid` で止める。私の実行で確認） |
   | X19 | 印のファイル名と中の d の一致を見ない | 試験の穴 |
   | X20 | 印の event_hash の形を見ない | 試験の穴 |
   | X21 | `record.changed` が境界以前の印も数える | 試験の穴（数だけの違い） |
   | X23 | SOXL の終値を調整後終値に | 試験の穴（合成データで両者が同じ） |
   | X26 | `--code-version` の形を見ない | 試験の穴 |
   | X28 | outbox の読み取りの失敗（NotifyError）を「送信なし」と読む | 試験の穴（起こしにくい） |
   | X32 | 301・308 だけ追う | 試験の穴 |
   | X35 | 作業場所にローカルの枝を書く | 試験の穴（live の後の作業場所の refs を見る試験が無い） |

   検出した 22 件には、列の取り違え（RSI と前日 RSI、200日平均）、D の前の状態を出す、「印→送る」の順、新しい順に送る、未確認の日に購入の文を出す、UNKNOWN が再送の SENT に勝つ、印に input_hash、最新の SOXL 終値を全行に、POST 先が viewform、貼り付けの改行で秘密を拒否、を含む。結果 `rev_mut.json`・`rev_mut.log`。
5. **私の場面**（`exp1.py`、合成の世界＝実装者の rig：本物の `v2_run` で init＋live 7朝＋再送、偽の opener。外部へは接続しない）：
   - 4行目の POST の後・印の前で止める → 次の回は 4行目から送り、二重は 4行目だけ。
   - push は届いたが UNCERTAIN と読めた → その回は止まり、次の回はその行を送らない。
   - `v2-record` に木を置く → `record_marks_invalid`、POST 0。
   - ステップと同じ形（`python3 -E -B -m v2_record --mode live …`）をプロセスとして実行：秘密なしで `record_config_invalid`・終了 1・標準エラー空・要約のファイルは標準出力と同じ、送る行が無いときは秘密なしで終了 0、既定の境界（2026-11-05）で動く。
   - 7行の値を、同じ朝の通知の文面（outbox の claim）と見比べ：結論・SOXL 終値・b*・「Dの反映後」の準備と連続が一致。
   - `exp2.py`：200 の後で本文が止まるサーバー（127.0.0.1）→ `timeout`（P-02）。
6. **読み取りの増え方**（`exp3.py`、手元の bare リモート）：30 日で 印 0.94 秒・outbox 1.83 秒、250 日で 7.11 秒・14.17 秒、750 日で 22.41 秒・43.44 秒（P-03）。
7. **実装者の資料**：`mutation_results.json` は 52 件中 51 検出・1 見逃し（R12）、`mutation_r12.json` で R12 は補強後に検出。結果文書 §7 の記述と一致。`next_stage_sim_out.txt` は過去の段階と同じ形。件数 97 ＝ 21＋9＋8＋24＋4＋7＋12＋12。

実施していない確認：実際の Google フォームへの POST、Actions のランナーでの実行と時間、本番の履歴（27 件）での行の値、非公開の workflow のモードのステップの id・出力名、Windows・電源断。

## 6. 未解決・申し送り・次の最小の作業

- **受領の判断**（Rocky さん）。受領なら、受領版＝次段階 END＝`7f0a509`。
- 提案 P-01〜P-06 は任意。採るなら P-01 と P-04 の X23・X26 を先に（どれも小さい）。採らずに §7 の本番の手順へ進んでもよい。
- 本番の手順（設計 §7、各段階で Rocky さんの承認）で確かめること。どれも今回は確かめていない：
  - 本番のモードのステップの id が `mode`、出力名が `mode` であること。`$V2_CODE_SHA` がこのステップから見えること。
  - ステップの時間切れ（3 分）でも `continue-on-error` でジョブが失敗にならないこと。status の手動実行で skipped になること。
  - 最初の手動実行で `record.sent` と `v2-record` の印の数、シートの 17 列。1回目で全部入らなければもう1回（J-03。`stopped_by: budget` は正常）。
  - 未公開・回答停止のフォームへ POST したときに Google が 200 を返すかは未確認のまま（返すなら、行が入らないのに印が付く。週1回のシートの確認で気づく）。
- 運用の手順書に足すとよいこと（本番の段階で）：`v2-record` の枝を消すと全部の行が送り直されるので消さない。`record_row_invalid` は同じ D で毎朝止まり続け、メールも通知も出ないので、週1回はシートの最新行と Actions の要約の `record.failed` を見る。
- 公開のひな形 `V2_MORNING_WORKFLOW_TEMPLATE.yml` は E-0 のまま（モードのステップ・記録のステップなし）。そろえるなら E-0 の静的試験の扱いと一緒に、別の作業として。

## 7. ファイル・設定・外部環境の変更

- 足したのは、資料ブランチ `docs/v2-record-form-impl-review-20261216`（`docs/v2-record-form-20261216` の e36199f から）のこの記録と、`docs/reviews/v2_record_form_impl_review_20261216/`（全件試験のログ4つ、`mutate_rev.py`・`rev_mut.json`・`rev_mut.log`、`prop_core.py`・`exp1.py`・`exp2.py`・`exp3.py`、開始時と push 後のリモート参照の数）。写しは共有フォルダ `reviews/`。
- コード・試験・実装ブランチ・main は変えていない。PR なし。非公開リポジトリ・Actions・秘密・Google・Discord には触れていない。
- リモート参照：開始時 147 行、記録のコミット `4a0b393` の push の後 148 行。増えたのはこの記録のブランチの1行だけで、ほかの行は同じ（`git ls-remote` の前後を比べた。数は `refs_start_count.txt`・`refs_after_count.txt`）。

## 8. 受領（2026-12-16）

- Rocky さん（2026-12-16T05:13:12Z、判断カード「Googleフォーム記録の実装を受領しますか」）：**「このまま受領する」**。
- 受領版＝次段階の範囲試験の END＝`7f0a50969b6db396e2d7e3d7b54f0375c863c14a`（`feat/v2-record-form-20261216`。コード・試験は試験対象 `2749db2` と同じ）。受領の時点で実装ブランチの head は 7f0a509 のまま（`git ls-remote` で確認）。
- 提案 P-01〜P-06 は今回は入れない。次に `v2_record` に触るときに回す。
- この受領は実装の受領で、本番への組み込みの承認ではない。本番（非公開リポジトリの `V2_CODE_SHA` の切替、ステップの追加、秘密の登録、最初の手動実行）は設計 §7 の手順で、各段階の直前に Rocky さんの承認を得てから。§6 の「本番の手順で確かめること」はそのとき確かめる。
- この追記で変えたのはこの節だけ。コード・実装ブランチ・非公開リポジトリには触れていない。
