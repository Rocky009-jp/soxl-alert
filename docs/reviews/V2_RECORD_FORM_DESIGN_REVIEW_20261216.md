# V2 判定と指数の記録（Googleフォーム）設計案・限定依頼 初版のレビュー

日付：2026-12-16（UTC）。レビュー：Claude（Opus 5.5・high、スレッド「Googleフォーム記録の設計案をレビューする」）。
開始プロンプト：/mnt/project-files/reviews/V2_RECORD_FORM_REVIEW_START_PROMPT.md（プロジェクトの共有フォルダ）。

## 1. 対象と参照

- 対象：公開 `Rocky009-jp/soxl-alert` ブランチ `docs/v2-record-form-20261216`、コミット df9d644f6001a478084f5146cf66bbb16053f398 の `docs/tasks/V2_RECORD_FORM_DESIGN.md`（開始点 d706083）。
- 照合したコード（同じコミットの木）：`v2_persistence/events.py`（APPLY の形）、`v2_history/validate.py`・`restore.py`（有効な鎖と置き換えられた記録）、`v2_core/transition.py`（run_class・規則）、`v2_core/display.py`（`bstar`・`ratio_emphasis`・準備の言い方）、`v2_core/state.py`、`v2_inputs/market.py`（market.json）、`v2_git_store/git.py`・`outbox.py`、`v2_notify/values.py`、`v2_run/entry.py`・`web.py`、`docs/ops/V2_MORNING_WORKFLOW_TEMPLATE.yml`。
- 公式の確認：Google Forms API の変更（[API changes to Google Forms](https://developers.google.com/workspace/forms/api/guides/api-changes-to-google-forms?hl=en)、[Publish and manage responders](https://developers.google.com/workspace/forms/api/guides/publish-form)）。
- **読んでいないもの**：非公開 `soxl-alert-v2-run`（本番の workflow・`v2-state` の history.json・`v2-outbox`）は、依頼どおり触れていない。本番の workflow の形はひな形とプロジェクトの記録（E-4 で mode のステップを追加）から推定した。Google の formResponse への実際の送信も、この環境から docs.google.com へ接続できないため未実施。

## 2. 結論

**修正後採用を推奨（重大 0・通常 5・提案 7）。** D-1（朝の実行の後ろの別ステップ・別プロセス、既存コード不変）の骨組みは妥当で、判定・状態・outbox・Discord 送信へ影響が漏れる道は、書く参照が新しい `v2-record` だけで `v2_git_store.Git` が作業木・index・HEAD に触れないことから、見つからなかった。ただし、(1) 記録のステップが読むだけのコマンド（status・check-source）でも走り別の同時実行グループで `v2-record` を同時に書ける、(2) 3 分の時間切れと「最後に1回 push」の組み合わせで最大 40 行の二重が出る、(3)「APPLY」の定義が有効な鎖に限られていない、(4) 実際の送信関数がリダイレクトを追わないことが試験で確かめられない（既存の `real_urlopen` は追う）、(5)「通知」列が再送・UNKNOWN を誤って「送信なし」にする、の 5 点を第 2 版で直してから採用するのがよい。第 2 版は差分の確認で足りる。

Rocky さんの決定（2026-12-16、カード）：**約定の手入力フォームは作らず、判定と指数だけを自動で残す。** よって Q-1 と D-6 の「案内」は不要（P-07）。

## 3. 指摘表

| ID | 重大度 | 根拠 | 影響 | 修正案 | 確認方法 |
|---|---|---|---|---|---|
| N-01 | 通常 | 設計 §2（`if: always() && steps.mode.outputs.mode == 'live'`）、ひな形の `concurrency.group`（status・check-source は `v2-read-<run_id>` の別グループ） | 手動の status・check-source（live）の後でも記録のステップが走る。これらは v2-writer の外なので、朝の実行の記録と同時に同じ D を POST し、`v2-record` の push の片方が負ける → 2 行、負けた側は次の朝にもう一度送る。init・resend の後に走る意味もない。`always()` は取り消した実行でも走る | 条件を「書く実行の morning だけ」にする：`if: ${{ !cancelled() && steps.mode.outputs.mode == 'live' && (github.event_name == 'schedule' \|\| inputs.command == 'morning') }}`。足すステップの YAML 全文（env に秘密を渡す形を含む）を設計に書き、ひな形にも同じ形を載せる | 設計の YAML を読む。本番への追加時に status を手動で1回実行し、記録のステップが skipped になること |
| N-02 | 通常 | 設計 §5（送る→印、印は「最後に1回 push」、最大 40 行・1 秒あけ）、§6（時間切れ 15 秒）、§2（`timeout-minutes: 3`）、`Git` の既定 timeout 120 秒 | 40 行×（1 秒＋遅い応答）は 3 分を超えうる。時間切れでステップが殺されると、それまでに送った行の印が1つも push されず、次の朝に全部をもう一度送る（最初の過去分の取り込みで最大 27〜40 行の二重）。git の fetch・push が遅いときも同じ | (a) 時間の予算：開始から例えば 90 秒を過ぎたら新しい POST を始めない。(b) 印は 1 行ごと（または 5 行ごと）に push し、push に負け・不確かならそこで止める。(c) `Git(timeout=...)` をステップの残り時間に合わせて短く（例 20 秒）。受入に「予算を過ぎたら新しい行を送らず、送った分の印は push 済み」を足す | 偽の時計と偽の urlopen で、予算超過・push 失敗の各点で止まり、印と送信の数が合うこと |
| N-03 | 通常 | 設計 §4・§5（「APPLY にあって印に無い D」）、`v2_history/validate.py`（`effective_seqs`・`superseded_seqs`）、`v2_history/restore.py`（REAPPLY・CONSUME で同じ D の APPLY が2つになる） | history.json の全 APPLY を拾うと、復旧の操作（REAPPLY 等）の後に置き換えられた古い APPLY も行になり、同じ D の値が2通りになる・古い方が送られうる。検査していない履歴から行を作る道もある | 行の元は「`validate_history` が通った履歴の `effective_seqs` にある APPLY」だけとする。検査に通らなければ何も送らない（`record_history_invalid`）。印に APPLY の `event_hash` を入れ、印のある D の有効な APPLY が変わっていたら送り直さず `record.changed` の数だけ出す（訂正の行を送るかは今は決めない） | 置き換えられた APPLY を含む固定の履歴で、有効な方だけが行になる・変わった D は送られず数に出る試験 |
| N-04 | 通常 | 設計 §6（リダイレクトを追わず 200 だけ成功）、`v2_run/web.py` の `real_urlopen`（`urllib.request.urlopen` そのもの＝リダイレクトを追う）、§8 受入 4（偽の urlopen だけ） | 実装が既存の `real_urlopen` を使い回すと、ログイン必須の 302 を追って 200 になり、送れていないのに成功・印が付く（行が永久に欠ける）。偽の urlopen の試験ではこれを捕まえられない。また 200 でも記録済みとは限らない：知らない `entry.NNN` は Google が黙って捨てる、と一般に知られており、回答停止・未公開のときの応答（200 の案内画面か 302 か）は公式に書かれていない（未確認） | (a) `v2_record` に専用の opener（`HTTPRedirectHandler` を差し替えて 3xx を例外にする）を置き、既存の `real_urlopen` を使わない。(b) 受入に「本物の opener を 127.0.0.1 の小さなサーバー（302・200・500）へ向けた試験」を足す（外部への接続はしない）。(c) §7 の最初の手動送信で、シートの行に 17 列が全部入ったことを Rocky さんが確かめる。(d) 回答停止・未公開の応答は未確認と明記する | 設計の文言、試験の一覧 |
| N-05 | 通常 | 設計 §4 の 17 列目（`D-morning` の状態：SENT→送信済み、ほか・無し→送信なし）、`v2_notify/values.py`（SENT・NOT_SENT・UNKNOWN・DAMAGED）、`v2_git_store/outbox.py`（`resend-<id>`） | 手動の再送で届いた朝が「送信なし」になる（E-4 の 12-11 のように手で送った例がある運用）。UNKNOWN（送ったかもしれない）や DAMAGED も「送信なし」と断定してしまう（CLAUDE.md §6 の「不明を無と同一視しない」に反する） | 3 値にする：元か再送のどれかが SENT→「送信済み」、どれも SENT でなく UNKNOWN・DAMAGED がある→「不明」、それ以外（NOT_SENT・無し）→「送信なし」。読むのは `GitOutbox.load` と `resend_ids`（読むだけ）。列の意味を「記録した時点の状態」と注記（後の再送では行を直さない） | 偽の outbox で 5 通り（無し・SENT・NOT_SENT・UNKNOWN・NOT_SENT＋再送 SENT）の試験 |
| P-01 | 提案 | 設計 §4 の 2 列目（「ほか→買い合図なし」）、`v2_core/transition.py`（F&G のある APPLY の run_class は CONDITION_MET・REFERENCE_UNCONFIRMED・NO_SIGNAL の3つだけ） | 今は害がないが、「ほか」をまとめて「なし」にすると将来の値の変化で誤記録になる | NO_SIGNAL→「買い合図なし」と明示し、知らない値はその D を送らず `record_row_invalid` で止める。規則の順（EXFEAR・NORMAL・TREND）も明記（保存 JSON はキーの並べ替えで同じ順になるが偶然に頼らない） | 試験に未知の run_class を足す |
| P-02 | 提案 | 設計 §8 受入 1（「現在の live の history.json（28 APPLY）と同じ形の固定データ」） | 本番の history.json を公開リポジトリへ写すと、Rocky さんの F&G の記入時刻が公開される。また 11-06〜12-15 の取引日は暦で数えると 27 日（感謝祭 11-27 休場、11-28 は短縮日で取引あり）で、28 と合わない（GENESIS を数えた可能性）。本番は読んでいないので未確認 | 固定データは合成する（形と合図の日の値だけ合わせる）と明記。28 の数は本番で確かめて直す | 文言 |
| P-03 | 提案 | 設計 §4 の 15・16 列目、`v2_inputs/market.py`（market.json は 1 ファイルを差し替えていく） | 毎朝の送信は同じ実行の market.json なので通知と一致するが、過去分の取り込みでは最新の market.json の SOXL 終値を使うため、価格の訂正や分割があると通知の b* と違いうる | 違いうることを注記する（または D を判定したときの v2-market のコミットから読む）。注記で足りる | 文言 |
| P-04 | 提案 | 設計 §6（事前入力リンクの検査） | 実際の事前入力リンクには `usp=pp_url` が付く。編集用の URL（`/forms/d/<編集ID>/edit`）を貼り間違える可能性もある | `entry.` 以外の引数は無視（`usp` は許す）、`/forms/d/e/<ID>/viewform` 以外の形・編集用 URL・`forms.gle` は `record_config_invalid` と書き、試験の例に入れる | 試験の一覧 |
| P-05 | 提案 | 設計 §5（APPLY の無い朝は行を作らない） | F&G の欠測（DECLARE_MISSING）の日はシートから黙って消え、行が無い理由が見えない | 欠測の宣言がある D に「結論＝欠測」の行を作るか、作らないことをフォームの説明に書く。どちらでもよい（Rocky さんの好み） | 文言 |
| P-06 | 提案 | 設計 §2（`continue-on-error`）・§7 の順 | 記録の失敗はメールも通知も出ないので、止まっても気づきにくい。V2_CODE_SHA が `v2_record` を含まない版のままステップを足すと、毎朝 `No module named v2_record` が隠れて続く | §7 に「V2_CODE_SHA を `v2_record` を含む受領版へ切り替えた後にステップを足す」と順を書く。Actions の要約に `record.pending` を出す（設計どおり）ことに加え、運用の手順書に「週に1回シートの最新行の日付を見る」を足す | 文言 |
| P-07 | 提案 | 設計 §1・§9 Q-1・§10 D-6 | Rocky さんは「判定と指数だけ自動で残す」を選んだ（約定のフォームは作らない） | Q-1 を決定済みにし、D-6 を「約定は記録しない（決定）」に、§1 の「確認中」を消す | 文言 |

## 4. 観点ごとの確認

1. **別ステップで本番を壊さないか**：書く参照は新しい `v2-record`（dry は送らない）だけ。`v2_git_store.Git` は `hash-object`・`mktree`・`commit-tree` と `refs/v2remote/*` だけを使い、作業木・index・HEAD を変えない（git.py 冒頭）ので、`state` の作業場所を `v2_run` と共有しても判定・状態・outbox には触れない。読むのは `Git.fetch` 経由のリモートの参照（`v2_run` の push に失敗した未公開のローカルのコミットを読まない）ことを設計に明記するとよい。漏れる道として見つかったのは N-01（別グループのコマンド）と N-02（時間切れ）。ジョブ全体の 30 分の時間切れは、記録のステップが最後なので朝の判定に影響しない。
2. **二重・取りこぼし**：「送る→印」の向きは妥当（行が消えるより 2 行の方がよい）。N-02 で二重の量を抑え、N-03 で D の取り違えを防ぐ。`Git.fetch` は「確かに無い」ときだけ None を返すので、`v2-record` の取得の失敗を「印が無い」と読んで全部を送り直す道は無い（受入に「fetch 失敗なら送らない」を足すとよい）。
3. **200 だけ成功**：考え方は妥当だが、既存の送信関数がリダイレクトを追う点が落とし穴（N-04）。Google の公式文書は「公開しないと回答を受け付けない」「2026-06-30 より後に API で作ったフォームは既定で未公開」とだけ書き、formResponse の HTTP の応答は書いていない。設計の「2026-06-30 以降に API で作ったフォームは既定で未公開」は公式（after June 30, 2026）と一致。画面で作るフォームも §7 の「公開」「リンクを知っている全員」の手順で足りる。
4. **17 列**：APPLY の `confirmed_inputs.row`（soxx・sma・rsi・prev_rsi・shd）、`decision`（F&G・記録時刻）、`transition_result`（run_class・rules の status と ratio）、`state_after`（armed・streak）で 1〜14 列は作れる。F&G のある日は規則の MET が高々1つ（F&G の範囲が重ならない）なので「最初の1つ」で曖昧さはない。準備の言い方（できている・消費済み・不明）は通知（display.py 466 行）と一致。15・16 は market.json の `close` と `display.bstar` で作れる（P-03）。17 は N-05。
5. **秘密**：秘密を記録のステップの env だけに渡し、型名と決まった語だけを出す方針は `v2_run` と同じで妥当。GitHub は秘密の値そのものしか伏せないので、フォーム ID や `entry` の番号だけを出すと伏せられない点も設計どおり禁止されている。`urllib` の `HTTPError` は URL を持つので、例外の文・repr を出さない試験（受入 6）は必須。印のファイル（d・sent_at・code_version）とコミットの文にも値を入れないこと。
6. **§8 の十分さ**：N-01〜N-05 の受入と、P-01・P-04 の試験を足せば足りる。足すステップの YAML 全文を設計側に持つこと（N-01）。

## 5. Rocky さんの答えで変わるところ（Q-2 過去分の範囲）

- **11-06 から全部（設計の推奨）**：最初の朝に約 27 行（本番で数を確認）を送る。40 行の上限には収まるが、送る量が多いほど N-02 の時間切れ・二重の危険が大きいので、N-02 は必須。「通知」列で試運転（送信なし）と本番（送信済み）を区別できる。
- **本番（D=12-11）からだけ**：`--start-after` の既定を 2026-12-10 にし、最初の朝は 3〜4 行。N-02 は引き続き必要だが急ぎではない。「通知」列はほぼ全部「送信済み」になるので、N-05 の「不明」の扱いだけが意味を持つ。11-19 の合図の行が残らないので、試験の合図ありの例は合成データで作る。
- どちらでも N-01・N-03・N-04・N-05 は同じ。

## 6. 行った確認

- 上の各コードの該当箇所を df9d644 の木で読んだ（試験の実行・欠陥注入は、設計のレビューなので未実施）。
- 11-06〜12-15 の取引日を暦で数えた（27 日、P-02）。本番の履歴では未確認。
- Google の公式文書 2 件を読んだ。formResponse への実際の POST は未実施（この環境から docs.google.com へ接続できない）。

## 7. 次の最小の作業

設計スレッドが N-01〜N-05（と採る提案、Q-1 の決定、Q-2 の答え）を入れた第 2 版を作る → 差分の確認 → Rocky さんの採否 → Sonnet high で限定実装。

## 8. 変更したもの

このファイルの追加だけ（同じブランチ `docs/v2-record-form-20261216`）。コード・workflow・非公開リポジトリ・外部サービスは変えていない。

## 9. 第2版（a695ce2）の差分の再確認（2026-12-16）

対象：同じブランチの a695ce2b880699a3de29f3f0c755225f956dd460 の `docs/tasks/V2_RECORD_FORM_DESIGN.md`（139b7bb との差分）と、実装の開始プロンプト（プロジェクトの共有フォルダ `reviews/V2_RECORD_FORM_IMPL_START_PROMPT.md`）。本番の非公開リポジトリは今回も読んでいない。

**結論：採用を推奨（新しい重大 0・通常 0・提案 3）。** N-01〜N-05 はすべて解消。P-01〜P-04・P-06・P-07 は反映、P-05 は「欠測の日は行を作らずフォームの説明に書く」（D-7）で妥当。開始プロンプトは第2版の §8 と矛盾しない。

| 指摘 | 第2版の箇所 | 判定 |
|---|---|---|
| N-01 | §2・§2.1（`!cancelled() && mode == 'live' && (schedule \|\| command == 'morning')`、YAML 全文、ひな形にも載せる）、§7.8（status で skipped を確かめる） | 解消。`!cancelled()` は状態関数なので `v2_run` が失敗した朝も走る。本番の mode のステップの id・出力名が `mode` であることは本番への追加時に確かめる（E-4 の記録どおりなら一致） |
| N-02 | §5（90 秒の予算、1行ごとに push、`Git(timeout=20)`、二重は最後の1行まで）、§8 受入 7・8 | 解消。3 分の内側に 90 秒＋POST 15 秒＋push 20 秒が収まる |
| N-03 | §4.2（`validate_history` の `effective_seqs` だけ、検査に通らなければ送らない、印に `event_hash`、変われば `record.changed`）、§8 受入 3 | 解消 |
| N-04 | §6（専用の opener、`real_urlopen` を使わない、200 でも記録とは限らない、未公開・回答停止の応答は未確認と明記）、§8 受入 6 | 解消 |
| N-05 | §4.3（3値、再送も見る、記録した時点の状態と注記）、§8 受入 9 | 解消 |
| P-02 の数 | §5（有効な APPLY 27 件、感謝祭 11-26） | 設計側の確認どおり。**本レビュー §3 P-02 の「感謝祭 11-27」は誤りで、正しくは 11-26（木）**（11-27 は短縮取引日）。27 日という数は変わらない |

新しい提案（任意、実装者が採ってよい）：

| ID | 重大度 | 根拠 | 内容 |
|---|---|---|---|
| RP-01 | 提案 | §4.3、`v2_git_store/outbox.py` の `GitOutbox.load`（取得の失敗を DAMAGED として返す） | outbox の取得が一時的に失敗しただけで、その D の「通知」列が永久に「不明」になる。取得の失敗（git の失敗）はその回を止めて次の朝へ回し、「不明」は outbox の中身が UNKNOWN・DAMAGED のときだけにするとよい。今の設計のままでも誤りではない（記録した時点の状態） |
| RP-02 | 提案 | §5（90 秒の予算）・§7.8（Rocky さんが行の数を確かめる） | 1行あたり POST＋1 秒＋コミット＋push で約 3〜4 秒なので、最初の取り込みの 27 行は 90 秒に収まらず、2 回（次の朝か 2 回目の手動実行）に分かれる見込み。§7.8 に「1回目で全部入らなければ、もう1回手動で起動するか次の朝を待つ。`record.stopped_by=budget` は正常」と書くとよい |
| RP-03 | 提案 | §8 受入 6 | `urllib.request.build_opener` は環境変数のプロキシを拾うので、プロキシのある作業環境では 127.0.0.1 の試験がプロキシへ向かい失敗しうる。試験では `no_proxy`/`NO_PROXY` に 127.0.0.1 を入れるか、試験用に `ProxyHandler({})` を足した opener を作る（本番の opener の 3xx の扱いは同じクラスで確かめる） |

行った確認：a695ce2 の設計全文の差分を読み、§2.1 の条件式・§5 の時間の内訳・§8 の受入を初版のレビューの各指摘と突き合わせた。開始プロンプトの範囲・しないこと・受入を §8 と突き合わせた。試験の実行・外部への接続はしていない。変更したのはこの節の追記だけ。
