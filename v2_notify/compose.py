"""The text of a notification. Pure: no clock, file, network or environment variable.

compose_notice(report, sessions, now) makes the MORNING notice (a judgment, the run was DONE) or the HALT notice (no
judgment, the run was STALE or STOPPED) from an S4-A RunReport. compose_error_notice makes the ERROR notice (no
report). Parts, top to bottom, the same in all three kinds: the heading (one line: the date of the US session and its
weekday, and the conclusion); the line of what to do today (bold, right under the heading); the reason in plain words;
the notes that appear only on some mornings (days without a record, a run after the next open, an uncertain save, a
boundary day, a run at the same time); the separator; the detail for the record. A MORNING notice takes the heading,
the body and the detail from RunReport.plain (made by run_morning from the judgment itself, never read out of a text);
a HALT notice and an ERROR notice are made here from the fixed code. An ERROR notice names only a fixed code and the
name of the exception type: never the text of an exception, a path, a URL or a secret."""
import datetime

from v2_core.display import SEPARATOR, TODAY_MARK, code_reason_line, date_label
from v2_core.sessions import SessionList
from v2_daily_run import DONE, RunReport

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


def compose_notice(report, sessions, now):
    """The notice for an S4-A report. Raises NotifyError (notify_args_invalid) for a wrong argument (a DONE report
    without the parts that a person reads is one)."""
    if not isinstance(report, RunReport):
        raise NotifyError(ARGS_INVALID, "report")
    if not isinstance(sessions, SessionList):
        raise NotifyError(ARGS_INVALID, "sessions")
    if not _aware(now):
        raise NotifyError(ARGS_INVALID, "now")
    if report.outcome == DONE:
        plain = report.plain
        if plain is None:
            raise NotifyError(ARGS_INVALID, "report")
        lines = [plain.heading] + list(plain.body) + list(plain.notes)
        lines += _missing_lines(report, only_without_gap=True)
        following = sessions.next(report.target_d)
        if report.target_status == NO_COMMIT_STATUS and following is not None and now >= following.open_at:
            lines.append(NOTE_AFTER_OPEN % following.open_at.isoformat())
        lines.append(SEPARATOR)
        lines += plain.detail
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
              "・市場状態は、保存した日までです。それより後の日は処理していません。"]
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
    lines.append("・今朝は結果を出していません。条件未達ではありません。")
    return Notice(ERROR, d, "\n".join(lines), None, code)
