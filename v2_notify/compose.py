"""The text of a notification. Pure: no clock, file, network or environment variable.

compose_notice(report, sessions, now) makes the MORNING notice (a judgment, the run was DONE) or the HALT notice (no
judgment, the run was STALE or STOPPED) from an S4-A RunReport. compose_error_notice makes the ERROR notice (no
report). Parts, top to bottom, the same in all three kinds: the heading (one line: the date of the US session and its
weekday, and the conclusion); the line of what to do today (bold, right under the heading); the reason in plain words;
the notes that appear only on some mornings (days without a record, a run after the next open, an uncertain save, a
boundary day, a run at the same time); the separator; the detail for the record. A MORNING notice takes the heading,
the body and the detail from RunReport.plain (made by run_morning from the judgment itself, never read out of a text);
a HALT notice and an ERROR notice are made here from the fixed code. An ERROR notice names only a fixed code and the
name of the exception type: never the text of an exception, a path, a URL or a secret.

The sell part (design docs/tasks/V2_SELL_SIGNAL_DESIGN.md section 5): compose_notice takes the SellResult of the morning
(None: no sell part). MET and BOUNDARY go to the top (the heading, what to do today, the checks, the reason, the report that
was used) with the buy side under it in one "買いの側：" line; every other state adds one line at the end of the body. A day that
could not be judged, a HALT and an ERROR say only in the detail that no sell judgment was made."""
import datetime

from v2_core.display import (BUY_NONE, BUY_NO_FG_NONE, BUY_NO_FG_TABLE, BUY_REFERENCE, BUY_SIGNAL, BUY_TREND, SEPARATOR,
                             TODAY_MARK, code_reason_line, date_label)
from v2_core.sessions import SessionList
from v2_daily_run import DONE, RunReport
from v2_position import (BOUNDARY, FLAT, MET, MULTIPLE, NONE, NOT_JUDGED, NOT_MET, UNREADABLE, SellResult)

from .values import (ARGS_INVALID, ERROR, HALT, MORNING, PUBLICATION_STALE, PUBLISH_CONFLICT, PUBLISH_UNCERTAIN,
                     STORE_BUSY, TARGET_NOT_AFTER_BOUNDARY, UNKNOWN_ERROR, Notice, NotifyError, code_text, date_text,
                     type_name_text)

NO_COMMIT_STATUS = "NO_COMMIT"
_UNSURE_CODES = (PUBLISH_UNCERTAIN, PUBLISH_CONFLICT)
_CONCURRENT_CODES = (STORE_BUSY, PUBLICATION_STALE)

NOTE_AFTER_OPEN = "※この実行は対象Dの次の寄付き（%s）の後です。「今夜の寄付き」と書いてあっても、その寄付きは過ぎています。"
NOTE_UNSURE = "※最後の日の保存は確認できていません。"
NOTE_BOUNDARY = "※対象Dは記録の開始境界の日です。次のセッションから処理します。異常ではありません。"
NOTE_CONCURRENT = "※別の実行が同時に動いていた可能性があります。同じDの判定が別に届いたら、そちらが有効です。"
MISSING_HEAD = "【F&Gの記録の欠け】"

# --- the sell part --------------------------------------------------------------------------------------------------
SELL_HEAD = {MET: "P20の利確条件に到達（売りのサイン）", BOUNDARY: "P20の利確条件の境界（手元で確認）"}
NO_LOSS = "平均単価を下回る値段では売りません（損切りはしません）。"
BUY_SIDE = "買いの側："
BUY_SIDE_SELL_FIRST = BUY_SIDE + "売る場合は見送り、売らない場合は次のとおりです。"
TREND_HELD = "保有があるので、通常は該当しません。"
REPORT_REQUEST = "買ったら、次の朝までに新しい平均単価を報告してください。"
SELL_NOT_JUDGED = "・売りのサイン：今朝は判定していません"
_WITH_SALE_KINDS = (BUY_SIGNAL, BUY_TREND, BUY_REFERENCE, BUY_NO_FG_TABLE)
_BASIS = {("fee_unknown", "unknown"): "手数料込み・丸め方は未確認のため幅を含めて判定",
          ("fee_unknown", "half_up"): "手数料込みは未確認のため幅を含めて判定",
          ("fee_included", "unknown"): "丸め方は未確認のため幅を含めて判定",
          ("fee_included", "half_up"): "手数料込み・四捨五入と確認済み、表示の丸めの幅を含めて判定"}


def _aware(now):
    return isinstance(now, datetime.datetime) and now.tzinfo is not None and now.utcoffset() is not None


def _missing_lines(report, only_without_gap):
    lines = []
    for day in report.consumed:
        if not day.skipped_sessions or (only_without_gap and day.gap):
            continue
        lines.append("  %s の前に、F&Gの記録が無いセッションがありました: %s" % (day.d, "、".join(day.skipped_sessions)))
    return [MISSING_HEAD] + lines if lines else []


HALT_CONCLUSION = "今朝は判定できませんでした（条件未達ではありません）"
HALT_TODAY = TODAY_MARK + ("この通知を買い合図として扱わないでください。8:40の2回目で判定が届くことがあります。"
                           "届かなければチャットで知らせてください。**")


def _days(days):
    return "、".join(days) if days else "なし"


def _heading(d, d_is_target=True):
    label = date_label(d) if d_is_target else None
    return "【SOXL %s】%s" % (label, HALT_CONCLUSION) if label else "【SOXL】" + HALT_CONCLUSION


def _sell_top(sell):
    """The lines that go above the buy side on a MET or BOUNDARY morning (the first one is what to do today)."""
    if sell.state == MET:
        today = "売る場合は、今夜の寄付きで全部です。" + NO_LOSS + "注文方法・指値は手元で決めます。"
        check = ("手元で確かめること：画面の平均取得価額が %s のままか（買い足した後に未報告なら、この判定は使えません）／未約定の注文"
                 % sell.price)
        reason = ("理由：SOXL終値 %s ÷ 平均単価 %s ＝ %s で、+20%%以上（P20の利確条件）に届きました。"
                  % (sell.close, sell.price, sell.ratio))
        used = "判定に使った平均単価：%s（%s 報告）。売った後は「全部売却」と報告してください。" % (sell.price, sell.reported)
    else:
        today = ("取引履歴の受渡金額の合計で「保有株数 × %s ÷ 受渡金額の合計 − 1」が 0.20 以上なら、売る場合は今夜の寄付きで全部です。"
                 % sell.close) + NO_LOSS
        check = ("手元で確かめること：画面の平均取得価額が %s のままか／未約定の注文／途中で一部を売っていないか（一部を売ったことがあれば"
                 "受渡金額の合計では計算できないので、今朝は見送り）" % sell.price)
        reason = ("理由：平均単価 %s は丸め・手数料の幅の中で、+20%%ちょうど付近です（終値÷単価 %s）。手元で確かめないなら今朝は見送り、"
                  "明日の朝もう一度判定します。" % (sell.price, sell.ratio))
        used = "判定に使った平均単価：%s（%s 報告）" % (sell.price, sell.reported)
    return [TODAY_MARK + today + "**", check, reason, used]


def _buy_side(plain):
    """The one line that says what the buy side of the morning is, under a sell judgment."""
    if plain.buy_kind in (BUY_NONE, BUY_NO_FG_NONE):
        return BUY_SIDE + plain.today_text + plain.today_tail
    held = TREND_HELD if plain.buy_kind == BUY_TREND else ""
    return BUY_SIDE_SELL_FIRST + plain.today_text + plain.today_tail + held


def _sell_line(sell):
    """The one line at the end of the body of a morning that is neither MET nor BOUNDARY."""
    if sell.state == NOT_MET:
        return "売りのサイン：なし（平均単価 %s・%s報告で判定。目安は終値 %s 以上）" % (sell.price, sell.reported, sell.target)
    if sell.state == NONE:
        return "売りのサイン：平均単価の報告が無いため判定していません"
    if sell.state == FLAT:
        return "売りのサイン：保有なし（%s 全部売却の報告）" % sell.sold
    if sell.state == MULTIPLE:
        return "売りのサイン：保有が複数の口座区分に分かれているため判定していません"
    if sell.state == UNREADABLE:
        return "売りのサイン：台帳が読めないため判定していません。チャットで知らせてください"
    return "売りのサイン：今朝は判定していません"


def _sell_detail(sell):
    """The line of the sell state at the end of the detail (a fixed reason word, never a value, for an unreadable file)."""
    if sell.state in (MET, BOUNDARY, NOT_MET):
        word = {MET: "到達", BOUNDARY: "境界", NOT_MET: "未達"}[sell.state]
        return ("・売りのサイン（P20）：%s。報告 %s、平均単価 %s（%s）、終値÷単価 %s"
                % (word, sell.record_id, sell.price, _BASIS[(sell.cost_basis, sell.rounding)], sell.ratio))
    if sell.state == NONE:
        return "・売りのサイン（P20）：平均単価の報告がありません"
    if sell.state == FLAT:
        return "・売りのサイン（P20）：保有なし。報告 %s、全部売却 %s" % (sell.record_id, sell.sold)
    if sell.state == MULTIPLE:
        return "・売りのサイン（P20）：判定していません（保有が複数の口座区分）。報告 %s" % sell.record_id
    if sell.state == UNREADABLE:
        return "・売りのサイン（P20）：判定していません（台帳が読めません。理由コード: %s）" % sell.reason
    if sell.state != NOT_JUDGED:
        raise NotifyError(ARGS_INVALID, "sell")
    return SELL_NOT_JUDGED


def _with_sell(plain, sell):
    """(heading, body, detail) of a DONE notice with its sell part."""
    detail = list(plain.detail)
    if plain.buy_kind is None:                       # the day could not be judged: nothing is said about a sale above
        return plain.heading, list(plain.body), detail + [SELL_NOT_JUDGED]
    request = [REPORT_REQUEST] if plain.buy_kind in _WITH_SALE_KINDS else []
    if sell.state in (MET, BOUNDARY):
        heading = "【SOXL %sの判定】%s／%s" % (plain.label, SELL_HEAD[sell.state], plain.conclusion)
        body = _sell_top(sell) + [_buy_side(plain)] + list(plain.body[1:])
    else:
        heading, body = plain.heading, list(plain.body) + [_sell_line(sell)]
    return heading, body + request, detail + [_sell_detail(sell)]


def compose_notice(report, sessions, now, sell=None):
    """The notice for an S4-A report; sell (a SellResult of the morning, or None for no sell part) is used on a DONE report.
    Raises NotifyError (notify_args_invalid) for a wrong argument (a DONE report without the parts that a person reads is
    one)."""
    if not isinstance(report, RunReport):
        raise NotifyError(ARGS_INVALID, "report")
    if not isinstance(sessions, SessionList):
        raise NotifyError(ARGS_INVALID, "sessions")
    if not _aware(now):
        raise NotifyError(ARGS_INVALID, "now")
    if sell is not None and type(sell) is not SellResult:
        raise NotifyError(ARGS_INVALID, "sell")
    if report.outcome == DONE:
        plain = report.plain
        if plain is None:
            raise NotifyError(ARGS_INVALID, "report")
        if sell is None:
            heading, body, detail = plain.heading, list(plain.body), list(plain.detail)
        else:
            heading, body, detail = _with_sell(plain, sell)
        lines = [heading] + body + list(plain.notes)
        lines += _missing_lines(report, only_without_gap=True)
        following = sessions.next(report.target_d)
        if report.target_status == NO_COMMIT_STATUS and following is not None and now >= following.open_at:
            lines.append(NOTE_AFTER_OPEN % following.open_at.isoformat())
        lines.append(SEPARATOR)
        lines += detail
        return Notice(MORNING, report.target_d, "\n".join(lines), report.outcome, None)
    lines = [_heading(report.target_d), HALT_TODAY, code_reason_line(report.code or UNKNOWN_ERROR)]
    lines += _missing_lines(report, only_without_gap=False)
    if report.code in _UNSURE_CODES:
        lines.append(NOTE_UNSURE)
    if report.code == TARGET_NOT_AFTER_BOUNDARY:
        lines.append(NOTE_BOUNDARY)
    if report.code in _CONCURRENT_CODES:
        lines.append(NOTE_CONCURRENT)
    lines += [SEPARATOR, "詳細（記録用） 対象D=%s" % report.target_d,
              "・理由コード: %s%s" % (report.code, "" if report.field is None else "（%s）" % report.field)]
    if report.detail is not None:
        lines.append("・対象のセッション: %s" % report.detail)
    lines += ["・この実行で保存した日: %s" % _days([d.d for d in report.consumed]),
              "・今朝は結果を出していません。条件未達ではありません。前日の値や古い日付で補ってもいません。",
              "・市場状態は、保存した日までです。それより後の日は処理していません。", SELL_NOT_JUDGED]
    return Notice(HALT, report.target_d, "\n".join(lines), report.outcome, report.code)


def compose_error_notice(d, code, type_name=None, d_is_target=True):
    """The ERROR notice. d: the target date (d_is_target True) or, when no target date could be found, the UTC date
    of the call. code: a fixed code; type_name: the name of the exception type or None. Nothing else is written."""
    if date_text(d) is None:
        raise NotifyError(ARGS_INVALID, "d")
    code = code_text(code)
    if code is None:
        raise NotifyError(ARGS_INVALID, "code")
    label = "対象D" if d_is_target else "日付（UTC）"
    lines = [_heading(d, d_is_target), HALT_TODAY, code_reason_line(code), SEPARATOR,
             "詳細（記録用） %s=%s" % (label, d), "・理由コード: %s" % code]
    if type_name is not None:
        lines.append("・例外の型: %s" % type_name_text(type_name))
    lines += ["・今朝は結果を出していません。条件未達ではありません。", SELL_NOT_JUDGED]
    return Notice(ERROR, d, "\n".join(lines), None, code)
