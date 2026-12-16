# V2 判定と指数の記録（Googleフォーム）限定実装の結果

実施：Claude Opus 5.5（セッション設定のモデル。effort はスレッド起動時の指定が high とされているが、セッション側で実際に適用された値は確認できていない）。
日付：2026-12-16。ブランチ `feat/v2-record-form-20261216`（PRなし）。範囲は設計 `docs/tasks/V2_RECORD_FORM_DESIGN.md` 第2版（資料ブランチ `docs/v2-record-form-20261216`、a695ce2、再確認 e36199f で採用推奨）の §8 だけ。Rocky さん（2026-12-16T02:18:27Z）「推奨通り進めてください。実装はOpus5.5High、その後FableHighにレビューを回してください。記録は可能なら試運転から取ってください。」
公開 main・非公開リポジトリ `soxl-alert-v2-run`・workflow・秘密・`V2_CODE_SHA`・Actions・実際の Google（docs.google.com）への送信には触れていない。本番の history.json は読んでいない・写していない（固定データは合成）。

## 1. 版

| 項目 | 値 |
|---|---|
| 開始（コード） | `d706083391261e9ffd18afa64732bbc8c545ca15`（通知の文面の受領版、いまの本番の `V2_CODE_SHA`） |
| 実装コミット | `19e94ec`（`v2_record/` の6ファイル、`docs/ops/V2_RECORD_STEP_TEMPLATE.yml`） |
| 試験と範囲試験の固定 | `e31f6b7`（`tests/v2_record/`、前段の範囲試験 `tests/v2_notice/test_notice_02_scope.py` の END を d706083 に固定する1行）、`2749db2`（欠陥注入 R12 を受けた試験の補強1件） |
| 試験対象（コード・試験の最終） | `2749db253ecb2453b42d5f33fddf1fc4509fc41c` |
| 最終（この結果文書のコミット） | 試験対象の次の1コミット（差分はこの1ファイルだけ） |
| Python | 3.10.20、3.11.18、3.12.3、3.13.18（§6） |
| 試験の取り方 | 開始点までの履歴を持つクローン（浅すぎると範囲試験が落ちる）、`core.autocrlf` 未設定、バイトコードは書かない、ResourceWarning はエラー |

## 2. 作り

新しいパッケージ `v2_record`（既存のコードは1行も変えていない。範囲試験 REC-08 で確認）。

| ファイル | 中身 |
|---|---|
| `rows.py` | 17 列のキー（設計 §4 の順）、1行の値 `row_values(APPLY, SOXL終値, 通知の語)`、`effective_applies`（`validate_history` の `effective_seqs` の APPLY だけ、N-03）、通知の列の3値 `notice_word`（N-05）。時計・ファイル・ネットワーク・git なし |
| `form.py` | 事前入力リンクの検査 `parse_prefill`（P-04）、専用の opener `make_opener`（`NoRedirect` が 3xx を追わない、N-04）、1行の POST `post`（失敗は決まった語だけ） |
| `marks.py` | 送った印 `v2-record` の `<D>.json`（d・event_hash・sent_at・code_version）。読む（git の失敗を「印なし」と読まない）・1行ごとに1コミット＋1 push（N-02） |
| `entry.py` | `python -m v2_record --mode dry|live --workdir … [--code-version …] [--start-after D]`。時計・環境変数を読むのはここだけ |
| `__init__.py`・`__main__.py` | 公開名と1行の入口 |

流れ（live）：`v2-state` の history.json を `Git.fetch` で読み `read_history_bytes`（＝`validate_history`）→ 有効な APPLY（`--start-after` 既定 2026-11-05 より後）→ `v2-record` の印を読む → 印の無い D を古い順に最大 40 行。送る D が無ければここで終わり（market・outbox・フォームに触れない）。ある場合だけ `v2-market` の market.json（SOXL 終値）と `v2-outbox` を1回ずつ読み、秘密を検査し、1行ずつ「90 秒の予算を確かめる → POST（時間切れ 15 秒）→ 印のコミット → push」、行の間に 1 秒。最初の失敗で止まる（残りは次の朝）。Git は `Git(workdir, timeout=20)`。

記録（標準出力と Actions の要約、`### v2_record`）：`mode`、`now_utc`、`code_version`、`start_after`、`record.pending`、`record.changed`、（dry だけ `record.rows_checked`）、`record.sent`、`record.sent_through`、`record.failed`、`record.stopped_by`、`record.seconds`、`exit_code`。終了コードは 0（全部送った、または budget・limit で次へ回した）、1（失敗）、2（引数の誤り、何も読まない）。

`record.stopped_by` と `record.failed` の語：

| stopped_by | failed の語 | 意味 |
|---|---|---|
| history | record_history_unreadable / record_history_missing / record_history_invalid | 履歴を読めない・無い・検査に通らない。何も送らない |
| marks | record_marks_unreadable / record_marks_invalid | `v2-record` を読めない（「確かに無い」以外）・印でないファイル。何も送らない |
| market | record_market_unreadable / record_market_invalid | market.json を読めない・形が違う・無い。何も送らない |
| outbox | record_outbox_unreadable / record_outbox_missing | outbox を読めない・無い。何も送らない（RP-01） |
| config | record_config_invalid | 秘密の事前入力リンクが無い・形が違う。何も送らない |
| row | record_row_invalid | その D の APPLY が想定の形でない（未知の run_class など）。その D から後は送らない |
| post | redirect / http_NNN / timeout / url_error / other | POST の失敗。印は付けない |
| push | push_rejected / push_uncertain / git_failed / mark_exists | 印の push の失敗。その行は次の朝にもう1回送る（2行になりうる） |
| budget | - | 90 秒を過ぎたので新しい POST を始めない（正常、終了 0） |
| limit | - | 40 行を送った。残りは次の回（正常、終了 0） |

ステップの YAML は `docs/ops/V2_RECORD_STEP_TEMPLATE.yml`（設計 §2.1 の YAML そのもの。J-01）。

## 3. 受入（設計 §8）

| # | 受入 | 結果 | 試験 |
|---|---|---|---|
| 1 | 合成した履歴から 17 列。合図あり（EXFEAR・NORMAL・TREND）・参考・未確認・合図なしを固定値で照合。未知の run_class で `record_row_invalid` | 合格 | REC-01（手で書いた保存形の APPLY：設計の例 D=2026-12-15 の17列、TREND・NORMAL を含む）、REC-04（実際の v2_run で作った履歴：参考・未確認・極端恐怖 100%・合図なし、未知の run_class でその日に止まる） |
| 2 | b* が `display.bstar` と同じ。値が無い列は空欄 | 合格 | REC-01 `Values`、REC-04 |
| 3 | 置き換えられた APPLY を含む履歴で有効な方だけが行。印のある D の event_hash が変わったら送らず `record.changed`。検査に通らない履歴で何も送らない | 合格 | REC-05（v2_history の試験の例 R1：seq 4・6 が置き換えられ 8・10 が有効）、REC-04 `Changed`・`Failures` |
| 4 | 事前入力リンクの検査 | 合格 | REC-02 `Prefill`（17 キー、重なり、不足、知らないキー、別のホスト、http、ポート・ユーザー、編集用 URL、`forms.gle`、`usp=pp_url` 付きは通る、空） |
| 5 | 送信（偽の urlopen）：200 成功、3xx・4xx・5xx・時間切れで失敗、失敗した後ろは送らない | 合格 | REC-02 `Post`、REC-04 `Failures` |
| 6 | 本物の opener を 127.0.0.1 のサーバー（302・200・500）へ。302 を追わない | 合格 | REC-03（302・303・307 でサーバーが受けたのは1回だけ。比較として urllib の既定の opener は /ok まで追う） |
| 7 | 印：送った D だけ印、印の後は送らない、push の REJECTED・UNCERTAIN・失敗で止まる、次の回に同じ D を再送、最大 40 行、`v2-record` の取得の失敗で何も送らない | 合格 | REC-04 `FirstRun`・`Limits`・`Failures` |
| 8 | 時間の予算：偽の時計で 90 秒を過ぎたら新しい POST を始めず、送った数＝印の数 | 合格 | REC-04 `Limits`（1行 40 秒の偽の POST で3行送って止まり、印も3つ。最初の POST の前にも確かめる） |
| 9 | 通知の列：無し・SENT・NOT_SENT・UNKNOWN・DAMAGED・NOT_SENT＋再送 SENT | 合格 | REC-01 `NoticeWord`、REC-04（v2_run の実際の outbox：07-21 SENT、07-22 NOT_SENT、07-23 UNKNOWN、07-24 NOT_SENT＋再送 SENT、壊した claim、キー無し） |
| 10 | 記録に秘密・URL・フォーム ID・entry 番号・応答の本文・例外の文が出ない（出力・印のファイル・コミットの文） | 合格 | REC-06（成功、POST の失敗9種、設定の誤り、予期しない例外、git の出力にパスを入れた push の拒否） |
| 11 | dry では何も送らず、何も書かない | 合格 | REC-04 `Dry`（POST 0、リモートの参照は全部そのまま、`v2-record`・`v2-dry-record` を読まない・作らない、秘密を読まない） |
| 12 | 既存の全件が Py3.10〜3.13 で合格。欠陥注入 | §6・§7 | |

## 4. 設計からの判断（レビューで見てほしい点）

| ID | 内容 | 理由 |
|---|---|---|
| J-01 | ステップの YAML を、E-0 のひな形 `V2_MORNING_WORKFLOW_TEMPLATE.yml` に足さず、新しいファイル `docs/ops/V2_RECORD_STEP_TEMPLATE.yml` に置いた（設計 §8 は「ひな形に §2.1 のステップを足す」） | E-0 の受入試験 `tests/v2_run/test_s4e_13_static.py` が、ひな形に `secrets.` が無いこと・`${{ inputs.… }}` を env 以外に書かないことを確かめている（「E-0〜E-3 のこのひな形には秘密を読む行を含めない」）。§2.1 の YAML は両方を含むので、足すと既存の試験を変えることになり、開始プロンプトの「既存のコードと試験は変えない」とぶつかる。ひな形にはモードのステップ（`steps.mode`）もまだ無い。中身は設計の YAML と1字ずつ同じ（REC-07 で照合） |
| J-02 | 通知の列は、`GitOutbox.load` を D ごとに呼ばず、outbox の参照を1回だけ `Git` で読み、その木を写した一時ディレクトリの `LocalOutbox` の `status`・`resend_ids`（読むだけ）で決める | RP-01 を採った：`GitOutbox.load` は git の失敗を DAMAGED として返すので、一時的な失敗が「不明」として永久に残る。ここでは git の失敗はその回を止め（`record_outbox_unreadable`）、「不明」は outbox の中身が UNKNOWN・DAMAGED のときだけ。あわせて、D ごと・再送ごとに fetch しなくなるので 90 秒の予算を食わない。状態の決め方は `LocalOutbox` そのもの（`GitOutbox` の基底クラス） |
| J-03 | RP-02：1行あたりの時間 | 手元の bare リモートでは 7 行で 1.34 秒（行の間の 1 秒を除く）。GitHub への push・Google への POST はそれより遅いので、最初の 27 行は 90 秒で2回に分かれる見込みはそのまま。§7.8 に「1回目で全部入らなければもう1回手動で起動するか次の朝を待つ。`record.stopped_by: budget` は正常」と書くのを推奨（手順は本番の段階で） |
| J-04 | RP-03：`make_opener(proxies=None)`。本番は既定（環境のプロキシに従う）、127.0.0.1 の試験は `make_opener({})`（プロキシなし）。どちらも同じ `NoRedirect` を持ち、違いはプロキシだけ（REC-03） | 試験の環境に HTTPS_PROXY があるため |
| J-05 | F&G は整数なら整数（`22`）、小数があれば小数2桁（`29.57`） | 設計は「整数」。小数の値を四捨五入すると帯（25・30）の境を越えて見えるため。本番の台帳は整数なので本番の行は整数だけ |
| J-06 | market.json が読めない・形が違う・参照が無いときは止める（その回は何も送らない）。D の SOXL 終値だけが無いときは空欄 | 行は一度送ると直せないので、一時的な失敗で b* が空欄の行を残さない |
| J-07 | `record.changed` は「印のある D（開始の境界より後）で、有効な APPLY が無くなった、または event_hash が違う」の数 | 設計は event_hash が違う場合だけを書いている。置き換えで D の APPLY が無くなった場合も同じ扱いにした |
| J-08 | 200 でも `geturl()` が送った URL と違えば `redirect` | 2つ目の守り（リダイレクトを追う opener を誤って渡しても成功にしない。REC-03 で urllib の既定の opener がこれで止まることを確認） |
| J-09 | dry は dry の参照（`v2-dry-state`・`v2-dry-market`・`v2-dry-outbox`）を読んで行を作り検査し、`record.rows_checked` を出す。送らない・書かない・秘密を読まない・`v2-record` を読まない | 設計 §5「dry では何も送らず、v2-dry-record も作らない」。ステップは live だけで走るので、dry は手で確かめるとき用 |
| J-10 | 秘密の検査は送る行があるときだけ（8:40 の回など、送る行が無い朝は秘密が誤っていても失敗にならない） | 「送る D が無ければ Google へ接続しない」に合わせた。誤りは最初に送る行がある朝に `record_config_invalid` で出る |
| J-11 | 有効な鎖に同じ D の APPLY が2つあれば後の方 | 念のため（いまの検査の下では起きないはず） |
| J-12 | 印のコミットの時刻と `sent_at` は同じ時計（UTC）から。印は `replace=False` で足すだけ（同じ名前があれば `mark_exists` で止まる） | 別の実行と重なったときに既存の印を書き換えないため |

## 5. 試験の追加（`tests/v2_record/`、9 ファイル）

| ファイル | 件数 | 中身 |
|---|---|---|
| `rec_helpers.py` | - | 合成の世界：既存の S4-E の rig（`v2_run` の本物の main、偽の chart・Discord、bare リモート）で init と live の7朝（F&G を選んで参考・未確認、極端恐怖 100%、合図なし）＋再送1回。偽の opener、偽の monotonic、127.0.0.1 のサーバー（その間だけ本物の socket、接続先は 127.0.0.1 だけ） |
| `test_rec_01_rows.py` | 21 | 行の値（受入 1・2・9） |
| `test_rec_02_form.py` | 9 | 事前入力リンク・POST（受入 4・5） |
| `test_rec_03_loopback.py` | 8 | 127.0.0.1（受入 6） |
| `test_rec_04_run.py` | 24 | 実行全体（受入 1・3・7・8・9・11） |
| `test_rec_05_supersede.py` | 4 | 置き換えられた APPLY（受入 3） |
| `test_rec_06_secrets.py` | 7 | 秘密の漏れ（受入 10） |
| `test_rec_07_static.py` | 12 | パッケージの形・import・main の既定値・ステップの YAML |
| `test_rec_08_scope.py` | 12 | 範囲（開始 d706083、END None、既存は前段の END の1行だけ変わる） |

新規 計 97 件。

## 6. 全件試験

試験対象 2749db2 で、`tests/` の下の全ディレクトリ（22）を `python -B -W error::ResourceWarning -m unittest discover -p "test_*.py"` で1つずつ（台本 `runall.sh`）。開始点 d706083 の受領時の 3,015 件＋新規 97 件。

| Python | 件数 | 失敗 |
|---|---|---|
| 3.10.20 | 3,112 | 0 |
| 3.11.18 | 3,112 | 0 |
| 3.12.3 | 3,112 | 0 |
| 3.13.18 | 3,112 | 0 |

ディレクトリごとの件数とログは共有フォルダ `implementation/record_form_20261216/full_<版>.log`。`v2_persistence_local` の skipped 4 は既存のまま（Windows 用）。

## 7. 欠陥注入

台本 `implementation/record_form_20261216/mutate.py`（52 件。1件ごとに試験対象の木を写し、`v2_record` の1か所だけを変え、その分岐の試験のファイルだけを流す）。

| 対象 | 件数 | 検出 |
|---|---|---|
| `rows.py`（結論・規則の順・MET/UNCONFIRMED・今日すること・通知の3値・丸め・F&G の小数・JST・b*・空欄・有効な鎖・開始の境界・準備の言い方・未知の run_class・比率） | 16 | 16 |
| `form.py`（ホスト・https・キーの重なり・不足・リダイレクトを追う・専用 opener を外す・別 URL の 200・200 以外の 2xx・3xx の語・本文の順・時間切れの秒・編集用 URL・余分な引数） | 13 | 13 |
| `marks.py`（push 後に head を進めない・REJECTED の語・取得の失敗を空と読む・印の検査・コミットの文） | 5 | 5 |
| `entry.py`（予算・40 行・POST の失敗を無視・push の失敗を無視・dry が送る・dry で秘密を読む・changed・印のある D を再送・budget の終了コード・例外の文・outbox の取得の失敗・再送を見ない・行の間の 1 秒・Git の時間切れ・送る行が無い朝に他を読む・検査しない履歴・limit・market の誤り） | 18 | 18 |
| 計 | 52 | 52 |

最初の回（試験対象 e31f6b7）は 51/52。残った R12（`effective_seqs` ではなく全部の記録を回す）は、置き換えられた APPLY の D に有効な APPLY が後から必ずある例でしか試していなかったため、「置き換えられた APPLY だけがある D」と「有効な APPLY の後ろに置き換えられた同じ D」の試験を足し（2749db2）、検出した（`mutation_r12.json`）。

## 8. 次の段階の模擬

`next_stage_sim.sh`（2749db2 の写しで）：この範囲の END だけを固定すると範囲の鎖の試験が2件落ち（開いた範囲が無い）、次の段階の開いた範囲を足すと通る。過去の段階と同じ形（`next_stage_sim_out.txt`）。

## 9. 未実施・未確認

- 実際の Google フォームへの POST（未公開・回答停止・ログイン必須のときの応答の形、知らない `entry` を Google が黙って捨てるか）。設計 §7.8 の手動の1回で Rocky さんがシートを確かめる。
- 実際の GitHub への fetch・push の時間（1行あたり。J-03）と、Actions のランナー（ubuntu-24.04 の Python 3.12）での実行。
- 非公開リポジトリの本番の履歴（D=2026-11-06〜、27 件）での行の値。本番の history.json は読んでいない。
- Windows・実際の電源断。
- ステップの `if` の式は文字列を Python の式に直して評価しただけ（REC-07）。GitHub の式の評価そのものは本番の追加のときに確かめる（status で skipped、設計 §7.8）。
