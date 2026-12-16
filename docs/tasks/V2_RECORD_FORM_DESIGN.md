# V2 判定と指数の記録：Googleフォームへの自動送信 設計案と限定依頼（第2版）

日付：2026-12-16（UTC）。作成：Claude（Opus 5.5、スレッド「売買履歴と毎日の指数をGoogleフォームへ自動で記録する」）。
開始点：通知の文面の受領版 d706083391261e9ffd18afa64732bbc8c545ca15（いま非公開リポジトリの `V2_CODE_SHA`、E-5 本番運用中）。
経緯：初版 df9d644 → レビュー 139b7bb（`docs/reviews/V2_RECORD_FORM_DESIGN_REVIEW_20261216.md`、重大0・通常5・提案7、修正後採用を推奨）→ **この第2版**（N-01〜N-05、P-01〜P-04・P-06・P-07 を反映、P-05 は §5 で決め）。
Rocky さん（2026-12-16T02:18:27Z）：「推奨通り進めてください。実装はOpus5.5High、その後FableHighにレビューを回してください。記録は可能なら試運転から取ってください。」
次：レビュースレッドで直した部分だけ再確認 → Opus 5.5・high で限定実装 → Fable・high で実装レビュー → 受領 → §7 の本番の手順（各段階で Rocky さんの承認）。

各節の `［N-xx］` などは、その節で反映したレビューの指摘。

## 1. 依頼と読み方

- Rocky さん（2026-12-16T02:05:56Z）：「記録として残したいので、売買履歴および毎日の判断する指数をGoogleフォームに自動で転記する設定を作れますか。」
- 「売買履歴」：V2 は実際の約定を知らない（CLAUDE.md §7：通知しただけで保有・原価・売却済みを更新しない、実口座と研究台帳を混同しない）。自動で送るのは **その日の判定（買い合図の有無・種類・投入比率・今日すること）** で、名前も「判定の記録」とする。
- **約定は記録しない（決定）**：Rocky さん（2026-12-16T02:12:06Z、カード）「判定と指数だけ自動で残す」。約定の手入力フォームも作らない。［P-07］
- 「毎日の判断する指数」：判定に使った値（F&G、SOXX 終値・200日平均・RSI・前日RSI、SHD、合図の準備・連続日数）と、通知に出している SOXL 終値・P20 の原価目安 b*。

## 2. 一番大事な決め（壊さないこと）

**D-1 記録の送信は、朝の実行（`v2_run` のステップ）の後ろの別ステップ・別プロセスで行い、判定・状態・outbox・Discord 送信には一切触れない。**

- 既存の `v2_run`・`v2_notify`・`v2_core` などのコードは 1 行も変えない（新しいパッケージ `v2_record` を足すだけ。範囲試験で固定）。
- 記録のステップが書く参照は新しい `v2-record` だけ。読む参照は `v2-state`・`v2-market`・`v2-outbox` を **`Git.fetch` 経由のリモートの参照**で読む（`v2_run` の push が失敗して残ったローカルのコミットは読まない）。`v2_git_store.Git` は作業木・index・HEAD を変えないので、`state` の作業場所を `v2_run` と共有してよい。
- 記録のステップが走るのは **書く実行の morning（定時、または手動の command=morning）で、モードが live のときだけ**。status・check-source（別の同時実行グループ）、init・resend、取り消した実行では走らない。これで記録は必ず `v2-writer` のグループの中で1つずつ走る。［N-01］
- 記録の失敗はジョブの失敗にしない（`continue-on-error: true`、失敗のメールを出さない）。`v2_run` が失敗した朝でも、前の日までの未送信分は送る。
- 新しい workflow・schedule は足さない。Actions の追加は1朝あたり数秒（送る行が無い 8:40 の回は Google へ接続しない）。

### 2.1 足すステップ（非公開リポジトリの `v2-morning` の最後、`v2_run` のステップの後）［N-01］

```yaml
      # 判定の記録（Googleフォーム）。書く実行の morning・live だけ。失敗してもジョブは失敗にしない。
      - name: v2_record
        if: ${{ !cancelled() && steps.mode.outputs.mode == 'live' && (github.event_name == 'schedule' || inputs.command == 'morning') }}
        continue-on-error: true
        timeout-minutes: 3
        working-directory: code
        env:
          V2_RECORD_FORM_PREFILL: ${{ secrets.V2_RECORD_FORM_PREFILL }}
        run: python3 -E -B -m v2_record --mode live --workdir "$GITHUB_WORKSPACE/state" --code-version "$V2_CODE_SHA"
```

- 手動の起動で command を空のまま選べない（choice の既定は morning）ので、`inputs.command == 'morning'` で手動の朝の実行を拾う。外部起動（cron-job.org の workflow_dispatch）は command=morning・mode=auto で、live の朝として走る。
- 秘密は `steps.mode.outputs.mode == 'live'` のときだけこのステップが走るので、dry では渡らない。
- 公開リポジトリのひな形 `docs/ops/V2_MORNING_WORKFLOW_TEMPLATE.yml` にも同じ形を載せる（本番への追加は §7）。

## 3. 送り先：Googleフォーム

**D-2 Googleフォーム（ログイン不要）の回答の URL（`formResponse`）に POST する。回答はフォームにつないだスプレッドシートにたまる。**

| | A. Googleフォーム（採用） | B. スプレッドシート＋Apps Script | C. Sheets API（サービスアカウント） |
|---|---|---|---|
| Rocky さんの作業 | フォームを作る・公開・事前入力リンクを秘密に登録（§7） | シートにスクリプトを貼り、ウェブアプリとして公開・「未確認のアプリ」警告を越えて承認・URL を秘密に登録 | Google Cloud のプロジェクト・鍵 JSON の作成・共有設定 |
| 認証 | 不要（URL を知っている人は誰でも送れる。URL を秘密にする） | 不要（同上） | 鍵 JSON（漏れたときの影響が大きい） |
| 同じ日を2回送ったとき | 2行になる（上書きできない）→ §5 の送った印で防ぐ | スクリプトで日付ごとに上書きできる | 上書きできる |
| 依頼との一致 | そのまま（フォーム） | 違う | 違う |

公式の変更点（[API changes to Google Forms](https://developers.google.com/workspace/forms/api/guides/api-changes-to-google-forms)）：2026-06-30 より後に API で作ったフォームは既定で未公開で、公開しないと回答を受け付けない。画面で作るフォームも「公開」を押し、回答者を「リンクを知っている全員」にする（§7 の手順）。formResponse への POST の HTTP の応答（未公開・回答停止のときに 200 の案内画面か 302 か）は公式に書かれておらず**未確認**。［N-04 (d)］

## 4. 1行の中身（対象日 D ごとに1行）

フォームの質問（すべて「記述式」、必須にしない、入力の検証なし）。キーは事前入力リンクで質問とフォームの欄（`entry.NNN`）を結びつけるための英字。

| # | 質問名（フォームに入れる文字） | キー | 値（例：D=2026-12-15） | 出どころ |
|---|---|---|---|---|
| 1 | 対象日（米国の取引日） | `d` | 2026-12-15 | 有効な APPLY の `d`（§4.2） |
| 2 | 結論 | `result` | 買い合図なし | `run_class`：CONDITION_MET→買い合図あり、REFERENCE_UNCONFIRMED→参考・未確認、NO_SIGNAL→買い合図なし。**それ以外の値はその D を送らず `record_row_invalid` で止める**［P-01］ |
| 3 | 合図の種類 | `rule` | なし | 規則を **EXFEAR・NORMAL・TREND の順**に見て、CONDITION_MET なら最初の MET、REFERENCE_UNCONFIRMED なら最初の UNCONFIRMED（EXFEAR→極端恐怖、NORMAL→通常買い、TREND→トレンド参加）。NO_SIGNAL は「なし」［P-01］ |
| 4 | 投入比率（%） | `ratio` | 0 | その規則の `ratio`（NO_SIGNAL は 0） |
| 5 | 今日すること | `today` | 購入の合図なし | §4.1 の決まった短い文 |
| 6 | F&G | `fg` | 22 | `confirmed_inputs.decision.current_fg_value` |
| 7 | F&Gの記録時刻（日本時間） | `fg_at` | 2026-12-16 06:29 | `observed_at_iso8601` を JST に |
| 8 | SOXX終値（配当込み調整後） | `soxx` | 128.40 | `confirmed_inputs.row.soxx` |
| 9 | SOXX 200日平均 | `sma200` | 162.17 | `row.sma` |
| 10 | SOXX RSI(14) | `rsi` | 41.69 | `row.rsi` |
| 11 | 前日のRSI | `rsi_prev` | 42.24 | `row.prev_rsi` |
| 12 | SHD（SPYとIEFの20日差） | `shd` | -9.42 | `row.shd` |
| 13 | 合図の準備（Dの反映後） | `armed` | 消費済み | `state_after.armed`（TRUE→できている、FALSE→消費済み、UNKNOWN→不明。通知の詳細と同じ言い方） |
| 14 | F&G30以上の連続（Dの反映後） | `streak` | 0 | `state_after.streak` |
| 15 | SOXL終値 | `soxl` | 30.14 | `v2-market` の market.json の SOXL の D の `close`（通知の `soxl_close` と同じ定義） |
| 16 | P20の原価目安 b* | `bstar` | 25.11 | `v2_core.display.bstar`（D 終値÷1.2、セント未満切り捨て）をそのまま呼ぶ |
| 17 | 通知 | `notice` | 送信済み | §4.3 の3値 |

- 値はすべて確定した判定（有効な APPLY）から作る。判定をやり直さない・別の計算をしない。値が無いときは空欄（0 で埋めない）。数値は小数2桁（F&G・比率・連続は整数）、四捨五入は表示だけ。
- フォームが自分で付ける「タイムスタンプ」列が送った時刻になる。
- F&G が 7:40 に間に合わず表だけを送った朝も、記録は後で確定した判定になる（通知の文面とは違うことがある。「通知」列は送ったかどうかだけ）。
- 15・16 列：毎朝の送信は同じ実行の market.json なので通知と一致する。過去分の取り込みでは最新の market.json の SOXL 終値を使うため、価格の訂正・分割があれば当時の通知の b* と違いうる（注記で足りる。シートにも書かない）。［P-03］

### 4.1 今日すること（短い決まった文）

| 結論 | 文 |
|---|---|
| 買い合図あり（極端恐怖・通常買い） | 今夜の寄付きで購入する場合、利用可能資金のN%が目安 |
| 買い合図あり（トレンド参加） | 今夜の寄付きで購入する場合、利用可能資金のN%が目安（0株か再参加のときだけ） |
| 参考・未確認 | 前提が未確認。購入は手元で判断（目安N%） |
| 買い合図なし | 購入の合図なし |

通知の文面そのもの（`plain_notice`）は使わない（DayResult を作り直さないため）。言い方は通知と合わせる。

### 4.2 どの APPLY から行を作るか ［N-03］

- `v2-state` の history.json を読み、**`validate_history` が通った履歴の `effective_seqs` にある APPLY** だけを行の元にする。置き換えられた APPLY（`superseded_seqs`、REAPPLY・CONSUME の後の古い方）からは作らない。
- 検査に通らない・読めない履歴なら、何も送らず `record_history_invalid` で止める。
- 印には APPLY の `event_hash` を入れる（§5）。印のある D の有効な APPLY の `event_hash` が印と違っていたら、**送り直さず** `record.changed` の数だけ出す（訂正の行を送るかは今は決めない）。

### 4.3 通知の列（3値）［N-05］

- 読むのは `GitOutbox.load(D, morning)` と `resend_ids(D, morning)`・`load(D, morning, id)`（読むだけ）。
- 元か再送のどれかが SENT → 「送信済み」。どれも SENT でなく、UNKNOWN か DAMAGED（読めない）がある → 「不明」。それ以外（NOT_SENT・記録無し）→ 「送信なし」。
- 値は**記録した時点の状態**。後で再送しても行は直さない（フォームの説明にも書く）。
- 試運転の期間（D=11-06〜12-10）は live の outbox に記録が無いので「送信なし」になり、本番の通知と区別できる。

## 5. 二重送信・取りこぼし・過去分

**D-3 送った印を非公開リポジトリの新しい参照 `v2-record` に持ち、毎朝「有効な APPLY にあって印に無い D」を古い順に送る（送る→印）。** dry では何も送らず、`v2-dry-record` も作らない。

- 印のファイル：`<D>.json` に `{"d", "event_hash", "sent_at", "code_version"}`（秘密・フォーム ID・`entry` の番号は入れない。コミットの文にも入れない）。
- 順番は「送る→印」。逆（印→送る）は行が消えるので取らない。印の push に失敗すると、次の朝に同じ D をもう1回送る（2行になる。D の列で分かる）。
- **時間の予算［N-02］**：
  - ステップの `timeout-minutes: 3` の内側で、コード側の予算を **開始から 90 秒**にする。予算を過ぎたら新しい POST を始めない。
  - 印は **1行ごとに push** する（1行送る→印のコミット→push）。push が REJECTED・UNCERTAIN・失敗ならそこで止め、残りは次の朝へ。
  - `Git(workdir, timeout=20)`（既定の 120 秒より短く）。POST の時間切れは 15 秒。行の間に 1 秒あける。
  - これで、時間切れでステップが殺されても、二重になるのは最後の1行だけ。
- 1回に送るのは最大 40 行。
- **`v2-record` の取得に失敗したら（「確かに無い」以外）何も送らない**。`Git.fetch` は確かに無いときだけ None を返すので、取得の失敗を「印が無い」と読んで全部を送り直す道は無い。最初の1回だけ「確かに無い」で、空の印から始める（初期化のコミットは最初の行の印と一緒に作る）。
- 8:40 の回・休場日の手動実行：送る D が無ければ Google へ接続しない。
- **HALT・ERROR・欠測の日（有効な APPLY が無い D）は行を作らない［P-05 の決め］**。次の朝に追いついた D は、追いついた朝に送る。F&G の欠測を宣言した日（DECLARE_MISSING）は行が無いことを、フォームの説明（§7 の 1）に書く。
- **過去分（D-4、決定）**：Rocky さん「記録は可能なら試運転から取ってください」→ live の履歴の最初（GENESIS の境界 2026-11-05 の次、D=2026-11-06）から全部。live の history.json の有効な APPLY は 2026-12-15 までで **27 件**（取引日の数と一致。感謝祭 11-26 休場、GENESIS を除く。2026-12-16 に非公開の v2-state で数えた）。最初の朝に 27〜28 行ほどがまとめて入る。開始日は引数 `--start-after`（既定 2026-11-05）で変えられる。［P-02］

## 6. 送信の細部

- 秘密 `V2_RECORD_FORM_PREFILL`：Rocky さんが作る**事前入力リンク**（各質問にキーの英字を入れて作ったもの、§7）。コードはここから フォーム ID と `entry.NNN`→キー の対応を読み取り、`https://docs.google.com/forms/d/e/<ID>/formResponse` に `application/x-www-form-urlencoded` で POST する。
- 受け付ける形 ［P-04］：
  - `https://docs.google.com/forms/d/e/<英数字・_・->/viewform?...` だけ。
  - クエリの `entry.<数字>=<キー>` が §4 の 17 キーをちょうど1回ずつ持つ。`entry.` 以外の引数（`usp=pp_url` など）は無視する。
  - 足りない・重なる・知らないキー・別のホスト・http・編集用の URL（`/forms/d/<ID>/edit`）・短縮リンク（`forms.gle`）・秘密が空 → 送らずに `record_config_invalid`。
- 秘密の値・フォーム ID・`entry` の番号・応答の本文・例外の文や repr は、記録（標準出力・Actions の要約）に出さない（`v2_run` と同じ方針：型名と決まった語だけ）。GitHub は秘密の値そのものしか伏せないので、フォーム ID 単独も出さない。`urllib` の `HTTPError` は URL を持つので特に注意。
- **成功の判定 ［N-04］**：
  - `v2_record` に**専用の opener** を置く：`urllib.request.build_opener` に、3xx を追わずに例外（→ `record_redirect`）にする `HTTPRedirectHandler` の置き換えを入れる。既存の `v2_run.web.real_urlopen`（リダイレクトを追う）は使わない。
  - `docs.google.com` からの HTTP 200（リダイレクト無し）だけを成功にする。ログイン必須の設定では Google はログイン画面へ 302 を返すので、追うと 200 に見えてしまう。
  - 4xx・5xx → `http_<数字>`、時間切れ（15 秒）→ `timeout`、接続できない → `url_error`、ほか → `other`。失敗したらその回はそこで止める（後ろの D も次の朝へ）。
  - 200 でも記録されたとは限らない（知らない `entry.NNN` は Google が黙って捨てると一般に知られている）。§7 の最初の手動送信で、シートの行に 17 列が全部入ったことを Rocky さんが確かめる。
- 記録の出力（Actions の要約に足す、`### v2_record` の見出しで）：`record.pending`（送る前の未送信の数）、`record.sent`、`record.changed`、`record.failed`（決まった語）、`record.stopped_by`（budget・push・post・config・history など）、`record.seconds`、`exit_code`（ステップは失敗でも 0 以外を返してよい。ジョブは `continue-on-error` で失敗にしない）。

## 7. 本番の手順（実装の受領の後、各段階で Rocky さんの承認）［P-06］

1. Rocky さん：Googleフォームを新しく作る（タイトル例「SOXL 判定の記録」、説明に「毎朝の判定の記録。HALT・ERROR・F&G 欠測の日は行がありません。通知の列は記録した時点の状態です。」）。§4 の 17 個の質問を、この順に「記述式」で足す（必須はオフ）。
2. 設定 →「回答」：メールアドレスを収集しない、回答を1回に制限しない（オフ）。
3. 右上の「公開」を押し、回答者を「リンクを知っている全員」にする。
4. 「回答」タブ →「スプレッドシートにリンク」で新しいシートを作る（記録はここで見る）。
5. 右上の「︙」→「事前入力したリンクを取得」：各質問に**キーの英字**（`d`、`result`、…、`notice`）を入れて「リンクを取得」→「リンクをコピー」。
6. 非公開リポジトリ soxl-alert-v2-run の Settings → Secrets and variables → Actions → New repository secret：名前 `V2_RECORD_FORM_PREFILL`、値に 5 のリンク。Claude には値を送らない（チャットに貼らない）。「登録した」とスレッドに書く。
7. Claude：**先に `V2_CODE_SHA` を `v2_record` を含む受領版へ切り替える**（判定は変わらないことを dry の手動実行で確認、JST 9:00 より後）。その後で §2.1 のステップを足す。順を逆にすると毎朝 `No module named v2_record` が隠れて続く。
8. Claude：手動で morning（live）を1回起動する（その朝の通知はすでに送ってあるので SKIPPED_CLAIMED になり、Discord へは二重に送られない）→ 記録のステップが過去分を送る。Rocky さんがシートで、行の数と 17 列が全部入ったことを確かめる。status を手動で1回起動し、記録のステップが skipped になることも確かめる。
9. 運用：Actions の要約の `record.pending` は毎朝ふつう 0〜1。運用の手順書に「週に1回シートの最新行の日付を見る」を足す（記録の失敗はメール・通知が出ないため）。

## 8. 限定実装の範囲（Opus 5.5・high）

- 足す：`v2_record/`（`__init__.py`・`rows.py`・`form.py`・`marks.py`・`__main__.py`、名前は変えてよい）、`tests/v2_record/`、結果文書 `docs/tasks/V2_RECORD_FORM_RESULT.md`。ひな形 `docs/ops/V2_MORNING_WORKFLOW_TEMPLATE.yml` に §2.1 のステップを足す。
- 変えない：既存のパッケージ・試験すべて（前段の範囲試験の END を d706083 に固定する 1 行を除く）。
- 依存：標準ライブラリだけ（今までどおり）。読むのは既存の `v2_history`（`validate_history`）・`v2_git_store`（`Git`・`GitOutbox` の読むだけの関数）・`v2_core.display.bstar`・`v2_inputs`（market.json の読み取り）。
- 固定データは**合成する**（本番の history.json を公開リポジトリへ写さない。Rocky さんの F&G の記入時刻が公開されるため）。形と、合図の日（EXFEAR 100% の日、TREND の日、REFERENCE_UNCONFIRMED の日）を作る。［P-02］
- 受入：
  1. 合成した履歴から §4 の 17 列が作れる。合図あり（EXFEAR・NORMAL・TREND）・参考・未確認・合図なしの行を固定値で照合。未知の run_class で `record_row_invalid`。［P-01］
  2. b* が `display.bstar` と同じ値。値が無い列は空欄。
  3. 置き換えられた APPLY を含む履歴で、有効な方だけが行になる。印のある D の `event_hash` が変わったら送らず `record.changed` に数える。検査に通らない履歴で何も送らない。［N-03］
  4. 事前入力リンクの検査：17 キー・重なり・不足・知らないキー・別のホスト・http・編集用 URL・`forms.gle`・`usp=pp_url` 付きは通る・空。［P-04］
  5. 送信（偽の urlopen）：200 で成功、3xx・4xx・5xx・時間切れで失敗、失敗した後ろは送らない。
  6. **本物の opener を 127.0.0.1 の小さな HTTP サーバー（302・200・500 を返す）へ向けた試験**で、302 を追わずに失敗になる（外部へは接続しない）。［N-04］
  7. 印：送った D だけ印、印の後は送らない、push の REJECTED・UNCERTAIN・失敗で止まる、次の回に同じ D を再送（2行を許す）、最大 40 行、`v2-record` の取得の失敗で何も送らない。［N-02］
  8. 時間の予算：偽の時計で 90 秒を過ぎたら新しい POST を始めず、それまでに送った行の印は push 済み（送った数＝印の数、ずれは最後の1行まで）。［N-02］
  9. 通知の列：偽の outbox で 無し・SENT・NOT_SENT・UNKNOWN・DAMAGED・NOT_SENT＋再送 SENT の各通り。［N-05］
  10. 記録に秘密・URL・フォーム ID・`entry` 番号・応答の本文・例外の文が出ない（出力全体と印のファイル・コミットの文の文字列検査）。
  11. dry では何も送らず、何も書かない。
  12. 既存の全件が Py3.10〜3.13 で合格。欠陥注入（上の主な分岐ごと）。
- しない：非公開リポジトリへの push・workflow の変更・実際の Google への送信（これは §7、Rocky さんの承認で）。

## 9. 決めること・決まったことの一覧

| ID | 内容 | 状態 |
|---|---|---|
| D-1 | 朝の実行の後の別ステップ・別プロセス、書く実行の morning・live だけ、失敗してもジョブを失敗にしない | 推奨（第2版で N-01 を反映） |
| D-2 | Googleフォーム（formResponse への POST、ログイン不要、リダイレクトを追わない） | 推奨 |
| D-3 | 送った印を `v2-record` に持ち、未送信を古い順に送る（送る→印、1行ごとに push、90 秒の予算） | 推奨（N-02 を反映） |
| D-4 | 過去分は D=2026-11-06（試運転の最初）から全部 | **決定**（Rocky さん 02:18:27Z「可能なら試運転から」） |
| D-5 | §4 の 17 列（行は有効な APPLY から、通知の列は3値） | 推奨（N-03・N-05 を反映） |
| D-6 | 約定は記録しない | **決定**（Rocky さん 02:12:06Z カード） |
| D-7 | HALT・ERROR・欠測の日は行を作らず、フォームの説明に書く | 推奨（P-05） |

Rocky さんの「推奨通り進めてください」（02:18:27Z）は、この第2版の推奨の採用として扱う（差分の再確認で問題があれば知らせる）。
