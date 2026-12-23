"""Reviewer's check 1 and 2.
(1) old.json (accepted 7f0a509) against new.json (tested): the heading and the body of every judged day are the same, the
    detail differs only by the fixed rewording of design 5.5, and the carried values rebuild the heading and the first line.
(2) compose_notice of the tested tree against the reviewer's own assembly of design 5.6, written from the design text and
    the OLD body (never from the carried values), for every day x every sell state, with notes and the after-open note.
usage: check_texts.py <tested tree> <old.json> <new.json>"""
import collections, datetime as dt, itertools, json, os, sys
from decimal import Decimal
root = sys.argv[1]
sys.path.insert(0, root); sys.path.insert(0, os.path.join(root, "tests", "v2_core"))
import v2_helpers as h
import v2_daily_run as A
import v2_notify as N
import v2_position as P
from v2_core import display, engine
from v2_core.state import MarketState
from v2_core.tri import Tri

old, new = json.load(open(sys.argv[2])), json.load(open(sys.argv[3]))
assert set(old) == set(new)
MARK = "▶ **今日すること："
OLD_TAIL = "。売却の推奨・指値ではありません。保有を入力していないので、本人のP20は判定していません"
OLD_BORDER = "・b*と原価の差が0.01未満の境界付近は、表示だけで断定せず n×D終値÷B−1≧0.20 を直接確認してください"

def kind_of(heading):
    c = heading.split("】", 1)[1]
    if c.startswith("買い合図あり：") and c.endswith("（条件つき）"): return "trend"
    if c.startswith("買い合図あり："): return "signal"
    if c.startswith("買い合図の可能性あり（参考・未確認）"): return "reference"
    if c == "F&G未記録のため未確定": return "no_fg_table"
    if c == "買い合図なし（F&Gがどの値でも）": return "no_fg_none"
    if c == "買い合図なし": return "none"
    return None

def new_detail(lines):
    out = []
    for t in lines:
        if t == OLD_BORDER: continue
        if t.startswith("・P20の原価目安 b*=") and t.endswith(OLD_TAIL):
            t = t[:-len(OLD_TAIL)] + "。本人の判定は上の『売りのサイン』の行です"
        if t == "・株数・金額・売却の推奨・注文方式は出しません":
            t = "・株数・金額・注文方式・指値は出しません"
        out.append(t)
    return out

kinds, bad = collections.Counter(), 0
for key in old:
    o, n = old[key], new[key]
    k = kind_of(o["heading"]) if o["type"] == "DayResult" else None
    kinds[(o["type"], k)] += 1
    ok = o["heading"] == n["heading"] and o["body"] == n["body"] and n["buy_kind"] == k
    ok = ok and n["detail"] == (new_detail(o["detail"]) if o["type"] == "DayResult" else o["detail"])
    if k is not None:
        ok = ok and n["body"][0] == MARK + n["today_text"] + "**" + n["today_tail"]
        ok = ok and n["heading"] == "【SOXL %sの判定】%s" % (n["label"], n["conclusion"])
    else:
        ok = ok and (n["label"], n["conclusion"], n["today_text"], n["today_tail"]) == (None, None, None, "")
    if not ok:
        bad += 1
        if bad < 4: print("DIFF", key, o, n)
print("(1) days", len(old), "kinds", dict(kinds), "differences", bad)

# ---------------------------------------------------------------------------------------------------------------------
DEF = "close_split_adjusted_not_dividend_adjusted"
JST = dt.timezone(dt.timedelta(hours=9))
AT = dt.datetime(2026, 12, 14, 7, 12, tzinfo=JST)
def hold(price, basis="fee_unknown", rounding="unknown"):
    return P.Position(P.HOLD, record_id="pos-20261214T0712", price=price, cost_basis=basis, rounding=rounding, observed_at=AT)
C = 30.709999084472656
SELLS = {"MET": P.judge_sell("2026-12-14", C, DEF, hold("25.40")), "BOUNDARY": P.judge_sell("2026-12-14", C, DEF, hold("25.59")),
         "NOT_MET": P.judge_sell("2026-12-14", C, DEF, hold("40.00")),
         "NONE": P.judge_sell("2026-12-14", C, DEF, P.Position(P.NONE)),
         "FLAT": P.judge_sell("2026-12-14", C, DEF, P.Position(P.FLAT, record_id="pos-20261230T0705", sold_date="2026-12-29", observed_at=AT)),
         "MULTIPLE": P.judge_sell("2026-12-14", C, DEF, P.Position(P.MULTIPLE, record_id="pos-m", observed_at=AT)),
         "UNREADABLE": P.judge_sell("2026-12-14", C, DEF, P.Position(P.UNREADABLE, reason="header")),
         "NOT_JUDGED": P.not_judged("error")}
assert [s.state for s in SELLS.values()] == list(SELLS), [s.state for s in SELLS.values()]
TOP = {"MET": ["▶ **今日すること：売る場合は、今夜の寄付きで全部です。平均単価を下回る値段では売りません（損切りはしません）。注文方法・指値は手元で決めます。**",
               "手元で確かめること：画面の平均取得価額が 25.40 のままか（買い足した後に未報告なら、この判定は使えません）／未約定の注文",
               "理由：SOXL終値 30.71 ÷ 平均単価 25.40 ＝ 1.209 で、+20%以上（P20の利確条件）に届きました。",
               "判定に使った平均単価：25.40（12/14 07:12 報告）。売った後は「全部売却」と報告してください。"],
       "BOUNDARY": ["▶ **今日すること：取引履歴の受渡金額の合計で「保有株数 × 30.71 ÷ 受渡金額の合計 − 1」が 0.20 以上なら、売る場合は今夜の寄付きで全部です。平均単価を下回る値段では売りません（損切りはしません）。**",
                    "手元で確かめること：画面の平均取得価額が 25.59 のままか／未約定の注文／途中で一部を売っていないか（一部を売ったことがあれば受渡金額の合計では計算できないので、今朝は見送り）",
                    "理由：平均単価 25.59 は丸め・手数料の幅の中で、+20%ちょうど付近です（終値÷単価 1.200）。手元で確かめないなら今朝は見送り、明日の朝もう一度判定します。",
                    "判定に使った平均単価：25.59（12/14 07:12 報告）"]}
HEAD = {"MET": "P20の利確条件に到達（売りのサイン）", "BOUNDARY": "P20の利確条件の境界（手元で確認）"}
LINE = {"NOT_MET": "売りのサイン：なし（平均単価 40.00・12/14 07:12報告で判定。目安は終値 48.00 以上）",
        "NONE": "売りのサイン：平均単価の報告が無いため判定していません", "FLAT": "売りのサイン：保有なし（12/29 全部売却の報告）",
        "MULTIPLE": "売りのサイン：保有が複数の口座区分に分かれているため判定していません",
        "UNREADABLE": "売りのサイン：台帳が読めないため判定していません。チャットで知らせてください",
        "NOT_JUDGED": "売りのサイン：今朝は判定していません"}
ASK = "買ったら、次の朝までに新しい平均単価を報告してください。"
SEP = display.SEPARATOR

def expect(o, state, notes, after):
    """The reviewer's assembly of design 5.6 from the OLD parts (accepted text)."""
    k = kind_of(o["heading"]) if o["type"] == "DayResult" else None
    detail = new_detail(o["detail"]) if o["type"] == "DayResult" else list(o["detail"])
    if k is None:                                              # kind 7: nothing above, one fixed line in the detail
        return [o["heading"]] + o["body"] + notes + after + [SEP] + detail + ["・売りのサイン：今朝は判定していません"], None
    ask = [ASK] if k in ("signal", "trend", "reference", "no_fg_table") else []
    if state in ("MET", "BOUNDARY"):
        first = o["body"][0]
        assert first.startswith(MARK)
        sentence = first[len(MARK):].replace("**", "", 1)      # the sentence without the mark and the bold (the tail stays after it)
        if k in ("none", "no_fg_none"):
            side = "買いの側：" + sentence
        else:
            side = "買いの側：売る場合は見送り、売らない場合は次のとおりです。" + sentence
            if k == "trend":
                side += "保有があるので、通常は該当しません。"
        label, conclusion = o["heading"][len("【SOXL "):].split("の判定】", 1)
        heading = "【SOXL %sの判定】%s／%s" % (label, HEAD[state], conclusion)
        body = TOP[state] + [side] + o["body"][1:] + ask
    else:
        heading, body = o["heading"], o["body"] + [LINE[state]] + ask
    return [heading] + body + notes + after + [SEP] + detail, k

DATES = ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09", "2026-01-12", "2026-01-13"]
D, PREV = "2026-01-09", "2026-01-08"
sessions = h.make_sessions(DATES)
ROWS = {"weak": h.WEAK, "normal": h.NORMAL_OK, "trend": h.TREND_OK, "both": dict(soxx=110.0, rsi=56.0, shd=-1.0, prev_rsi=54.0)}
TRI = {"T": Tri.TRUE, "F": Tri.FALSE, "U": Tri.UNKNOWN}
early = dt.datetime(2026, 1, 10, 7, 40, tzinfo=JST)            # before the open of 01-12
late = dt.datetime(2026, 1, 13, 7, 40, tzinfo=JST)             # after it
cells, n, bad, longest = collections.Counter(), 0, 0, collections.Counter()
seen = set()
for (rn, ra), f, a, streak, p, close, last in itertools.product(
        ROWS.items(), (None, 0, 10, 24.99, 25, 27, 29.99, 30, 55.5, 100), "TFU", (0, 1, 2, 3), "TFU",
        (48.0, 30.709999084472656, None), (PREV, "2026-01-07")):
    key = "|".join(str(x) for x in (rn, f, a, streak, p, close, last))
    o = old[key]
    sig = json.dumps(o, ensure_ascii=False, sort_keys=True)
    if sig in seen:                                            # the same accepted text: one check is enough
        continue
    seen.add(sig)
    series = h.StubSeries([h.row(d, **(ra if d == D else h.WEAK)) for d in DATES])
    if close is not None:
        series.closes[D] = close
    result = engine.run_day_safe(MarketState(last, TRI[a], streak, TRI[p]), D, series, sessions, [] if f is None else [h.obs("r", D, f)])
    for state, sell in SELLS.items():
        for notes, (status, now) in itertools.product(([], ["※注記の例"]), (("PREPARED", early), ("NO_COMMIT", late))):
            plain = display.plain_notice(result)._replace(notes=tuple(notes))
            report = A.RunReport(A.DONE, D, (), status, "text", plain=plain)
            text = N.compose_notice(report, sessions, now, sell).text
            after = [N.compose.NOTE_AFTER_OPEN % sessions.next(D).open_at.isoformat()] if status == "NO_COMMIT" else []
            want, k = expect(o, state, notes, after)
            if state not in ("MET", "BOUNDARY") and k is not None:
                tail = {"NOT_MET": "・売りのサイン（P20）：未達。報告 pos-20261214T0712、平均単価 40.00（手数料込み・丸め方は未確認のため幅を含めて判定）、終値÷単価 0.767"}.get(state)
            want_detail_last = None
            got = text.split("\n")
            n += 1
            cells[(state, k)] += 1
            if k is None:
                good = got == want
            else:
                good = got[:-1] == want and got[-1].startswith("・売りのサイン")
                if state == "MET":
                    good = good and got[-1] == "・売りのサイン（P20）：到達。報告 pos-20261214T0712、平均単価 25.40（手数料込み・丸め方は未確認のため幅を含めて判定）、終値÷単価 1.209"
            longest[(state in ("MET", "BOUNDARY"), k)] = max(longest[(state in ("MET", "BOUNDARY"), k)], len(text))
            if not good:
                bad += 1
                if bad < 4:
                    print("MISMATCH", key, state)
                    for x, y in zip(got, want): print("  " + ("= " if x == y else "! ") + x + ("" if x == y else "\n    want " + y))
print("(2) composed", n, "distinct days", len(seen), "mismatches", bad)
for (state, k), v in sorted(cells.items(), key=str): print("   ", state, k, v)
print("longest text by (sale above, kind):", dict(longest))
print("detail lines:")
for s in SELLS.values(): print("   ", N.compose._sell_detail(s))
