"""Text for the local preview: conditional NO_SELL / P20 display, ratios only, b* reference, summary.

Preview text only. Nothing here is sent anywhere. A day with a signal (CONDITION_MET, REFERENCE_UNCONFIRMED) also shows
the invested ratio in one line under the run-class line (ratio_line) and as a part of the notice's first line
(ratio_headline); both come from rule.ratio of the judgment and are ratios only. No shares, amounts, sale floor, order
method or sale recommendation is produced, and the user's own P20 / first-entry / re-entry status is never asserted.
"""
import datetime
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import NamedTuple

from .engine import DayResult, ErrorResult, RuleStatus, RunClass
from .errors import InputError
from .fixture import PRICE_DEF_SOXL_CLOSE
from .tri import Tri

RULE_LABEL = {"EXFEAR": "極端恐怖", "NORMAL": "通常買い", "TREND": "トレンド参加"}
CLASS_LABEL = {
    RunClass.NO_SIGNAL: "合図なし",
    RunClass.WAITING_FG: "F&G観測待ち",
    RunClass.CONDITION_MET: "市場条件成立（確認済み）",
    RunClass.REFERENCE_UNCONFIRMED: "参考・未確認",
    RunClass.DATA_ERROR: "データ異常",
    RunClass.CONFLICT: "観測記録の衝突",
}
TRI_LABEL = {Tri.TRUE: "確認済みtrue", Tri.FALSE: "確認済みfalse", Tri.UNKNOWN: "不明"}
REASON_TEXT = {
    "armed_confirmed_false": "armedが確認済みfalse（消費済み）",
    "armed_confirmed_true": "armedは確認済みtrue",
    "armed_unknown": "armedは不明",
    "market_side_not_met": "市場側の条件が不成立",
    "market_side_met": "市場側の条件は成立",
    "not_a_rise_prev_normal_raw": "前日もnormal_raw成立で立上がりでない",
    "rise_confirmed": "前日normal_rawは確認済みfalse（立上がり）",
    "prev_normal_raw_unknown": "前日normal_rawは不明",
    "fg_below_25": "F&Gは25未満",
    "fg_not_below_25": "F&Gは25以上",
    "fg_in_25_30": "F&Gは25以上30未満の帯",
    "fg_not_in_25_30": "F&Gは25以上30未満の帯にない",
    "fg_at_least_30": "F&Gは30以上",
    "fg_below_30": "F&Gは30未満",
}

BSTAR_NOTE = (
    "費用込み1株平均原価がこの値以下ならP20のD価格条件（含み益20%以上、手数料なし）を満たします。"
    "売却下限・指値・売却推奨ではありません。保有を入力していないため、本人のP20成立は未判定です。"
)
CONFLICT_STOP_NOTE = ("今回の処理は停止し、状態は変更していません。次の日の扱いは、衝突の内容と適用済みの状態によって"
                      "違うため、ここでは断定しません。")
ERROR_HINT = {
    "decision_conflict": [
        "decisionは1日1件だけです。追加の観測は observation_role を supplemental にして別の行に記録してください"
        "（判断は差し替わりません）。",
        "decisionの内容の訂正は、追加観測とは別の手順です。この核は自動で差し替えません（訂正の手順は未整備）。",
        CONFLICT_STOP_NOTE,
    ],
    "record_id_conflict": [
        "同じrecord_idで内容が違います。追加の観測は新しいrecord_idのsupplementalで記録してください。",
        "既存の記録の訂正は、追加観測とは別の手順です。この核は自動で差し替えません。",
        CONFLICT_STOP_NOTE,
    ],
    "decision_conflict_with_applied": [
        "適用済みのdecisionと内容が違います。適用済みの状態は変更していません。",
        "追加の観測ならsupplementalで別の行に。適用済みdecisionの訂正は、追加観測とは別の明示手順が必要で、"
        "この核は自動で差し替えません（訂正の手順は未整備）。",
        CONFLICT_STOP_NOTE,
    ],
    "target_mismatch": [
        "このセッションの判断窓（確定後〜次回寄付き前）にあるdecisionの対象日(target_us_session_date)が、"
        "処理するDと違います。対象日を直してください（日本時間の日付ではなく、米国セッションの日付）。",
    ],
    "intermediate_session_unprocessed": [
        "基点より後で、このDより前のセッションに有効なdecisionが入力にあります。先にそのセッションから順に処理してください。"
        "自動で過去は処理しません。欠測としても扱っていません。",
    ],
}
FORBIDDEN_HINT = "株数・金額は出しません。売却推奨・注文方式は出しません。"
RATIO_SIGNAL_CLASSES = (RunClass.CONDITION_MET, RunClass.REFERENCE_UNCONFIRMED)

SEPARATOR = "────────"                       # between what to do (above) and the record (below) in a notice
WEEKDAYS = "月火水木金土日"
JST = datetime.timezone(datetime.timedelta(hours=9))
TODAY_MARK = "▶ **今日すること："            # the line that is emphasised: bold, right under the heading
# The plain words of the codes (the part of a notice that is read first never shows a code, except one that is unknown).
CODE_PLAIN = {
    "intermediate_session_unprocessed": "このDより前のセッションが、先に処理されていません",
    "target_mismatch": "F&Gの記録の対象日が、処理する日と合いません",
    "target_unconfirmed": "対象のセッションの値がまだ確定していません",
    "target_not_in_sessions": "対象の日が取引日の一覧にありません",
    "next_session_missing": "次の取引日が一覧にありません",
    "previous_session_missing": "前の取引日が一覧にありません",
    "session_series_mismatch": "価格データの日付の並びが、取引日の一覧と合いません",
    "decision_conflict": "同じ日のF&Gの記録が重なり、内容が食い違っています",
    "decision_conflict_with_applied": "処理済みのF&Gの記録と、内容が食い違っています",
    "record_id_conflict": "同じ記録番号で内容が食い違っています",
    "input_market_fetch_failed": "価格データを取得できませんでした",
    "input_market_unavailable": "価格データを取得できませんでした",
    "input_market_rows_missing": "最新の価格データの行が見つかりませんでした",
    "input_market_response_invalid": "価格データの形式が想定と違いました",
    "input_market_value_invalid": "価格データに使えない値がありました",
    "input_market_history_short": "価格データの履歴が足りません",
    "input_market_pin_failed": "価格データの版の確認ができませんでした",
    "input_market_pin_invalid": "価格データの版の確認ができませんでした",
    "input_ledger_missing": "F&Gの記録（台帳）が見つかりませんでした",
    "input_ledger_unreadable": "F&Gの記録（台帳）を読めませんでした",
    "input_ledger_header_invalid": "F&Gの記録（台帳）の形式が想定と違いました",
    "input_ledger_row_invalid": "F&Gの記録（台帳）に読めない行がありました",
    "input_ledger_observation_after_now": "F&Gの記録の時刻が、実行の時刻より後になっています",
    "input_calendar_ended": "取引日カレンダーの範囲を過ぎています",
    "input_calendar_not_covered": "取引日カレンダーの範囲に入っていません",
    "input_calendar_data_mismatch": "取引日カレンダーと価格データが合いません",
    "input_git_failed": "保存先（git）の操作に失敗しました",
    "run_session_unconfirmed": "対象のセッションの価格がまだ確定していません",
    "run_target_before_head": "対象の日が、記録の開始より前です",
    "run_no_closed_session": "終了したセッションがまだありません",
    "run_publish_uncertain": "最後の日の保存が済んだかを確認できません",
    "run_publish_not_published": "最後の日の保存が済んでいません",
    "run_publish_conflict": "最後の日の保存が、別の記録とぶつかりました",
    "store_busy": "別の実行が保存先を使っていました",
    "publication_stale": "保存先が先に更新されていて、保存できませんでした",
    "target_not_after_boundary": "対象の日は記録の開始境界の日で、まだ判定の対象ではありません",
    "soxl_price_definition_unknown": "SOXLの価格の定義が想定と違います",
    "price_definition_unknown": "価格の定義が想定と違います",
    "run_args_invalid": "朝の実行に渡した値に誤りがありました（プログラムの誤りです）",
    "unexpected_error": "想定外のエラーが起きました",
    "unknown_error": "原因を特定できないエラーが起きました",
}
PLAIN_WHY = {
    "armed_confirmed_false": "合図の準備は消費済み",
    "armed_confirmed_true": "合図の準備はできている",
    "armed_unknown": "合図の準備は、記録の途切れで不明",
    "market_side_not_met": "市場側の条件（SOXX・RSIなど）が揃っていない",
    "market_side_met": "市場側の条件は揃っている",
    "not_a_rise_prev_normal_raw": "前のセッションも条件が揃っていて、最初の日ではない",
    "rise_confirmed": "前のセッションは条件が揃っておらず、最初の日",
    "prev_normal_raw_unknown": "前のセッションの状態は不明",
    "fg_below_25": "F&Gは25未満",
    "fg_not_below_25": "F&Gは25以上",
    "fg_in_25_30": "F&Gは25〜29",
    "fg_not_in_25_30": "F&Gは25〜29の帯の外",
    "fg_at_least_30": "F&Gは30以上",
    "fg_below_30": "F&Gは30未満",
}


def bstar(d_close, definition):
    """b* = D close / 1.2, floored to the cent (Decimal). Only the raw split-adjusted close is accepted."""
    if definition != PRICE_DEF_SOXL_CLOSE:
        raise InputError("soxl_price_definition_unknown", "soxl_close")
    value = d_close if isinstance(d_close, Decimal) else Decimal(str(d_close))
    if not value.is_finite() or value <= 0:
        raise InputError("price_not_finite_positive", "soxl_close")
    return (value / Decimal("1.2")).quantize(Decimal("0.01"), rounding=ROUND_FLOOR)


def ratio_emphasis(result):
    """The rule whose invested ratio is emphasised, as (rule, confirmed), or None. Only a day with a signal
    (CONDITION_MET, REFERENCE_UNCONFIRMED) has one; no signal, F&G not yet observed, data error, conflict and ErrorResult
    have none. The rule is the first of the MET / UNCONFIRMED rules, as in _profile_lines; confirmed is True only for MET.
    The ratio is rule.ratio itself (the result of the judgment), never a written-in number."""
    if isinstance(result, ErrorResult) or result.run_class not in RATIO_SIGNAL_CLASSES:
        return None
    met = [r for r in result.rules.values() if r.status in (RuleStatus.MET, RuleStatus.UNCONFIRMED)]
    if not met or type(met[0].ratio) is not int:
        return None
    return met[0], met[0].status is RuleStatus.MET


def ratio_headline(result):
    """The ratio part of the notice's first line (the text after " ／ "), or None when the day has no signal. One line."""
    found = ratio_emphasis(result)
    if found is None:
        return None
    rule, confirmed = found
    if not confirmed:
        return "投入比率の目安：利用可能資金の%d%%（参考・未確認）" % rule.ratio
    tail = "（手元確認が必要）" if rule.name == "TREND" else ""
    return "投入比率：利用可能資金の%d%%%s" % (rule.ratio, tail)


def ratio_line(result):
    """The line right under the run-class line of the body, or None when the day has no signal."""
    found = ratio_emphasis(result)
    if found is None:
        return None
    rule, confirmed = found
    if not confirmed:
        return "▶ 投入比率の目安：利用可能資金の%d%%（参考・未確認、比率のみ）" % rule.ratio
    tail = "。0株か再参加かは手元確認" if rule.name == "TREND" else ""
    return "▶ 投入比率：**利用可能資金の%d%%**（%s・確認済み、比率のみ%s）" % (rule.ratio, RULE_LABEL[rule.name], tail)


def _manifest_text(meta):
    items = meta.get("input_manifest") or []
    if not items:
        return ""
    return "、入力SHA256先頭12桁=" + "/".join(m["sha256"][:12] for m in items)


def _reasons(rule):
    return "、".join(REASON_TEXT.get(r, r) for r in rule.reasons)


def _rule_line(rule):
    label = RULE_LABEL[rule.name]
    if rule.status is RuleStatus.MET:
        return "  %s: 条件成立（確認済み）→ 利用可能資金の%d%%（比率のみ）" % (label, rule.ratio)
    if rule.status is RuleStatus.NOT_MET:
        return "  %s: 不成立（%s）" % (label, _reasons(rule))
    if rule.status is RuleStatus.UNCONFIRMED:
        return "  %s: 条件に該当するが参考・未確認（%s）" % (label, _reasons(rule))
    extra = "。成立してもarmed等が不明のため参考・未確認" if rule.may_be_unconfirmed else ""
    return "  %s: F&G次第（%s%s）" % (label, _reasons(rule), extra)


def _branch_lines(result):
    ex, nm, tr = (result.rules[k] for k in ("EXFEAR", "NORMAL", "TREND"))

    def text(rule, name):
        if rule.status is RuleStatus.NOT_MET:
            return "%sは不成立" % name
        tail = "（参考・未確認）" if rule.may_be_unconfirmed else ""
        return "%sの条件成立%s → 利用可能資金の%d%%（比率のみ）" % (name, tail, rule.ratio)

    return [
        "  F&Gの値による分岐（目視した値で手元判定できます。再通知はありません）",
        "    25未満       → " + text(ex, "極端恐怖"),
        "    25以上30未満 → " + text(nm, "通常買い"),
        "    30以上       → " + text(tr, "トレンド参加") if tr.status is not RuleStatus.NOT_MET
        else "    30以上       → トレンド参加は不成立（RSIの55上抜けまたはSMA200条件を満たさない）",
    ]


def _trend_lines(result, tag, lead):
    lines = ["  %sNO_SELL I25%s: 本人が0株の場合のみ、利用可能資金の25%%（比率のみ）。再参加は該当しません。" % (lead, tag)]
    lines.append("  %sP20_ONLY I25/R25%s: 初回（0株・売却歴なし）か全売却後の再参加か、どちらでもないかは手元確認。25%%"
                 % (lead, tag))
    if result.wait_session_date:
        wait = ("全売却の約定セッションS・合図D・手動購入next(D)を区別します。再参加はD−S≧3（最短でS+4に購入）。"
                "今回のD=%s では、Sが%s以前ならD−S≧3です。購入予定はnext(D)=%s の寄付き（目安）。"
                "本人のSは未入力のため、待機の成立は未判定です。"
                % (result.d, result.wait_session_date, result.next_session_date))
    else:
        wait = "セッション列が短く、待機の目安日を算出できません。本人のSは未入力のため待機の成立は未判定です。"
    lines.append("  待機の表示: " + wait)
    return lines


def _profile_lines(result):
    met = [r for r in result.rules.values() if r.status in (RuleStatus.MET, RuleStatus.UNCONFIRMED)]
    lines = ["プロファイル別（案U: 保有・原価・現金・余力は入力していません）"]
    pending_trend = result.rules["TREND"].status is RuleStatus.PENDING_FG
    if not met and not pending_trend:
        lines.append("  条件が成立した場合の口座条件は、手元で確認してください。")
        return lines
    if not met:
        # F&G not observed yet, but the trend rule can still fire: show what the user must check by hand
        lines.append("  F&Gが30以上でトレンド参加の条件が成立する場合（観測後に手元で判断。再通知はありません）:")
        lines += _trend_lines(result, "", "")
    else:
        rule = met[0]
        tag = "" if rule.status is RuleStatus.MET else "（参考・未確認）"
        if rule.name in ("EXFEAR", "NORMAL"):
            lines.append("  NO_SELL I25／P20_ONLY I25/R25 とも共通%s: 利用可能資金の100%%（比率のみ）" % tag)
            lines.append("  100%は保有を全部買い換える意味ではなく、本人が確認した利用可能資金の条件付き投入割合です。"
                         "注文拘束・未受渡・MMF利用可否は確定しません。")
        else:
            lines += _trend_lines(result, tag, "")
    lines.append("  P20保有があり本人にP20が成立し得る場合は、売却側の手元確認が先です（同日の売買両建ての推奨ではありません）。")
    lines.append("  手元確認: 保有株数／全売却歴／利用可能USD／未約定注文")
    return lines


# The kind of the buy side of a judged day (the branch of _day_parts that was taken); compose picks its "買いの側" line by it.
BUY_SIGNAL, BUY_TREND, BUY_REFERENCE = "signal", "trend", "reference"
BUY_NO_FG_TABLE, BUY_NO_FG_NONE, BUY_NONE = "no_fg_table", "no_fg_none", "none"
BUY_KINDS = (BUY_SIGNAL, BUY_TREND, BUY_REFERENCE, BUY_NO_FG_TABLE, BUY_NO_FG_NONE, BUY_NONE)


class PlainNotice(NamedTuple):
    """The parts of a notice that a person reads (made by plain_notice, carried by RunReport.plain): the heading (one line,
    the line a phone shows), the body (what to do today and why, down to the separator), the notes (lines that appear only
    on some mornings, put between the body and the separator) and the detail (for the record, below the separator).
    Every part is plain text; no part holds a line break inside a line. A judged day also carries the values that the heading
    and the first lines of the body are made of, so that a sell part can be put above them without reading a text back: the
    date label, the buy conclusion, the sentence of what to do today (without the mark and the bold), what follows the bold,
    and the kind of the buy side. They are None (today_tail: "") for a day that could not be judged."""
    heading: str
    body: tuple
    notes: tuple
    detail: tuple
    label: str = None
    conclusion: str = None
    today_text: str = None
    today_tail: str = ""
    buy_kind: str = None


def date_label(d):
    """'M/D(曜)' of an ISO date text (the US session date), or None when d is not such a date."""
    ok = isinstance(d, str) and len(d) == 10 and d.isascii() and d[4] == "-" and d[7] == "-"
    if not ok:
        return None
    try:
        day = datetime.date.fromisoformat(d)
    except ValueError:
        return None
    return "%d/%d(%s)" % (day.month, day.day, WEEKDAYS[day.weekday()])


def plain_code(code):
    """The plain words of a fixed code, or None when the code is not known."""
    return CODE_PLAIN.get(code)


def code_reason_line(code):
    """The reason line of a morning that gave no judgment: the plain words of the code, or the code itself when unknown."""
    words = plain_code(code)
    head = "理由：%s。" % words if words else "理由コード：%s。" % code
    return head + "前日の値や古い日付で補っていません。"


def _fg(value):
    return "%g" % value


def _today(text, tail=""):
    return TODAY_MARK + text + "**" + tail


class _Buy(NamedTuple):
    """The buy side of a judged day: its kind, the heading conclusion, the sentence of today, what follows the bold, and
    the lines of the body after the line of today."""
    kind: str
    conclusion: str
    today: str
    tail: str
    rest: tuple


def _signal_rule(result):
    """The rule of a day with a signal: the first MET one (CONDITION_MET) or the first UNCONFIRMED one."""
    want = RuleStatus.MET if result.run_class is RunClass.CONDITION_MET else RuleStatus.UNCONFIRMED
    for rule in result.rules.values():
        if rule.status is want and type(rule.ratio) is int:
            return rule
    return None


def _ready_line(state):
    """One line on whether the signals of the extreme fear / normal buy can be given now, after D was applied."""
    if state.armed is Tri.TRUE:
        return "極端恐怖・通常買いの合図は出せる状態です。"
    if state.armed is Tri.UNKNOWN:
        return "記録の途切れのため、合図が出せる状態かは不明です。"
    return "極端恐怖・通常買いの合図は、F&Gが30以上の日が3日続くとまた出せる状態に戻ります（今は%d日／3日）。" % state.streak


def _signal_parts(result, rule):
    fg, ratio = _fg(result.decision.value), rule.ratio
    if result.run_class is RunClass.CONDITION_MET:
        if rule.name == "TREND":
            kind = BUY_TREND
            heading = "買い合図あり：利用可能資金の%d%%（条件つき）" % ratio
            today = ("今夜の寄付きで購入する場合、利用可能資金の%d%%が目安です。0株のとき、または全売却から3セッション以上空けた"
                     "再参加のときだけです（手元で確かめてください）。" % ratio)
            check = "手元で確かめること：保有株数／全売却歴／利用可能USD／未約定の注文"
            reason = "理由：F&G %s は30以上で、SOXXが200日平均より上、RSIが55を上抜けました。" % fg
        else:
            kind = BUY_SIGNAL
            heading = "買い合図あり：利用可能資金の%d%%" % ratio
            today = "今夜の寄付きで購入する場合、利用可能資金の%d%%が目安です（比率だけ。株数・金額は手元で）。" % ratio
            check = "手元で確かめること：保有株数／利用可能USD／未約定の注文"
            if rule.name == "EXFEAR":
                reason = "理由：F&G %s で極端恐怖の帯（25未満）に入り、極端恐怖の合図が出せる状態でした。" % fg
            else:
                reason = "理由：F&G %s が通常買いの帯（25〜29）に入り、市場側の条件が揃った最初の日で、合図が出せる状態でした。" % fg
        return _Buy(kind, heading, today, "", (check, reason))
    heading = "買い合図の可能性あり（参考・未確認）：目安 利用可能資金の%d%%" % ratio
    today = "合図の前提が確認できていません。購入するかは手元で判断してください。"
    if rule.name == "EXFEAR":
        reason = "理由：F&G %s は極端恐怖の帯ですが、記録の途切れのため、合図が出せる状態だったかを確認できません。" % fg
    elif rule.name == "NORMAL":
        reason = ("理由：F&G %s は通常買いの帯で、市場側の条件は揃っていますが、記録の途切れのため、"
                  "合図が出せる状態だったかを確認できません。" % fg)
    else:
        reason = "理由：F&G %s で条件に当たりますが、前提の一部を確認できません。" % fg
    return _Buy(BUY_REFERENCE, heading, today, "（目安は利用可能資金の%d%%）" % ratio, (reason,))


def _no_signal_reason(result):
    """The one reason line of a day without a signal: the rule of the band that the F&G is in."""
    fg = _fg(result.decision.value)
    ex, nm, tr = (result.rules[k] for k in ("EXFEAR", "NORMAL", "TREND"))
    if "fg_below_25" in ex.reasons:
        if "armed_unknown" in ex.reasons:
            return "理由：記録の途切れのため、極端恐怖の合図が出せる状態か確認できません。"
        return ("理由：F&G %s は極端恐怖の帯（25未満）ですが、前にF&Gが25未満になってから、F&Gが30以上の日がまだ3日続いていない"
                "ため、極端恐怖の合図は出ません。" % fg)
    if "fg_in_25_30" in nm.reasons:
        if "market_side_not_met" in nm.reasons:
            return "理由：F&G %s は通常買いの帯（25〜29）ですが、市場側の条件（SOXX・RSIなど）が揃っていません。" % fg
        if "not_a_rise_prev_normal_raw" in nm.reasons:
            return "理由：通常買いの条件は前のセッションから続いており、合図は条件が揃った最初の日だけです。"
        if "armed_confirmed_false" in nm.reasons:
            return ("理由：市場側の条件は揃っていますが、F&Gが30以上の日がまだ3日続いていないため、通常買いの合図は出ません。")
        return "理由：F&G %s は通常買いの帯（25〜29）ですが、合図の条件が揃いませんでした。" % fg
    if "fg_at_least_30" in tr.reasons:
        return ("理由：F&G %s は30以上ですが、トレンド参加の条件（SOXXが200日平均より上で、RSIが55を上抜けた日）に当たりません。" % fg)
    return "理由：合図の条件が揃いませんでした。"


def _branch_rows(result):
    """The table of a morning without the F&G: one row per band, from the judgment of each rule (never written in)."""
    ex, nm, tr = (result.rules[k] for k in ("EXFEAR", "NORMAL", "TREND"))

    def pending(rule, tail=""):
        mark = "（参考・未確認）" if rule.may_be_unconfirmed else ""
        return "買い合図が出ます：利用可能資金の%d%%%s%s" % (rule.ratio, tail, mark)

    rows = []
    if ex.status is RuleStatus.PENDING_FG:
        rows.append("・25未満 → " + pending(ex))
    else:
        rows.append("・25未満 → 買い合図なし（極端恐怖の合図はまだ出せません）")
    if nm.status is RuleStatus.PENDING_FG:
        rows.append("・25〜29 → " + pending(nm))
    elif "not_a_rise_prev_normal_raw" in nm.reasons:
        rows.append("・25〜29 → 買い合図なし（条件が前のセッションから続いており、最初の日ではありません）")
    elif "armed_confirmed_false" in nm.reasons:
        rows.append("・25〜29 → 買い合図なし（合図の準備ができていません）")
    else:
        rows.append("・25〜29 → 買い合図なし（市場側の条件が揃っていません）")
    if tr.status is RuleStatus.PENDING_FG:
        rows.append("・30以上 → " + pending(tr, "（条件つき。0株か再参加かは手元で）"))
    else:
        rows.append("・30以上 → 買い合図なし（トレンド参加の条件に当たりません）")
    return rows


FG_NOT_RECORDED = "再通知はありません。記録しないと、次の朝の判定で合図の準備が「不明」になります。"


def _day_parts(result):
    """The buy side (a _Buy) of a day that was judged (a DayResult)."""
    if result.decision is not None and result.run_class in RATIO_SIGNAL_CLASSES:
        rule = _signal_rule(result)
        if rule is not None:
            return _signal_parts(result, rule)
    if result.decision is None and result.run_class is RunClass.WAITING_FG:
        today = "F&Gを見て、下の表で判断してください。F&Gは今夜の寄付きの前までに記録してください。"
        return _Buy(BUY_NO_FG_TABLE, "F&G未記録のため未確定", today, "", tuple(_branch_rows(result)) + (FG_NOT_RECORDED,))
    if result.decision is None:
        today = "購入の合図はありません。F&Gは今夜の寄付きの前までに記録してください。"
        return _Buy(BUY_NO_FG_NONE, "買い合図なし（F&Gがどの値でも）", today, "",
                    ("理由：今日は、F&Gがどの値でも買いの条件が揃いません。", FG_NOT_RECORDED))
    return _Buy(BUY_NONE, "買い合図なし", "このツールからの購入の合図はありません。", "",
                (_no_signal_reason(result), _ready_line(result.next_state)))


def _plain_why(rule):
    return "、".join(PLAIN_WHY.get(r, r) for r in rule.reasons)


def _plain_rule(rule):
    label = RULE_LABEL[rule.name]
    if rule.status is RuleStatus.MET:
        return "%s：成立（利用可能資金の%d%%）" % (label, rule.ratio)
    if rule.status is RuleStatus.NOT_MET:
        return "%s：不成立（%s）" % (label, _plain_why(rule))
    if rule.status is RuleStatus.UNCONFIRMED:
        return "%s：参考・未確認（%s）" % (label, _plain_why(rule))
    return "%s：F&G次第（%s）" % (label, _plain_why(rule))


def _cents(value):
    return str(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _observed_text(decision):
    at = decision.observed_at.astimezone(JST)
    return "%d/%d %02d:%02d" % (at.month, at.day, at.hour, at.minute)


def _day_detail(result):
    meta = result.series_meta
    lines = ["詳細（記録用） 対象D=%s（米国セッション）" % result.d]
    if result.decision is None:
        lines.append("・F&G：未記録（購入条件は未確定です）")
    else:
        lines.append("・F&G %s（%s 記録）" % (_fg(result.decision.value), _observed_text(result.decision)))
    lines.append("・" + "／".join(_plain_rule(result.rules[k]) for k in ("EXFEAR", "NORMAL", "TREND")))
    state = {Tri.TRUE: "できている（確認済み）", Tri.FALSE: "確認済みでない（消費済み）", Tri.UNKNOWN: "不明"}
    ready = "・合図の準備（Dの判定に使った値）：%s、F&G 30以上の連続：%d日" % (state[result.effective_armed], result.effective_streak)
    if result.decision is not None and result.next_state is not None:
        # the body (the last line of a day without a signal) tells the state after D; both are named, never one for the other
        ready += " → Dの反映後：%s、%d日" % (state[result.next_state.armed], result.next_state.streak)
    lines.append(ready)
    if result.gap:
        lines.append("・前日までの記録が途切れたため、合図の準備を不明、連続を0日にしました（F&Gが0という意味ではありません）")
    if result.soxl_close is not None:
        lines.append("・P20の原価目安 b*=%s（SOXL終値 %s÷1.2、終値は表示だけ丸めています）。本人の判定は上の『売りのサイン』の行です"
                     % (bstar(result.soxl_close, meta.get("soxl_close_definition")), _cents(result.soxl_close)))
    else:
        lines.append("・P20の原価目安 b*：SOXL D終値が入力にないため表示しません")
    pending_trend = result.rules["TREND"].status is RuleStatus.PENDING_FG
    if any(r.status in (RuleStatus.MET, RuleStatus.UNCONFIRMED) for r in result.rules.values()) or pending_trend:
        lines += ["・" + t.strip() for t in _profile_lines(result)[1:]]
    lines.append("・データ検査済み（%s〜%s、入力 %s）" % (meta.get("first_date"), meta.get("last_date"), "/".join(
        m["sha256"][:12] for m in (meta.get("input_manifest") or [])) or "なし"))
    lines.append("・株数・金額・注文方式・指値は出しません")
    return tuple(lines)


def _error_parts(result):
    """(heading conclusion, body lines, detail lines) of a day that could not be judged (an ErrorResult)."""
    if result.run_class is RunClass.CONFLICT:
        today = _today("F&Gの記録が重なっています。チャットで知らせてください。")
    else:
        today = _today("この通知を買い合図として扱わないでください。8:40の2回目で判定が届くことがあります。届かなければチャットで知らせてください。")
    body = (today, code_reason_line(result.code))
    detail = ["詳細（記録用） 対象D=%s" % (result.d or "不明"),
              "・コード: %s%s" % (result.code, "" if result.field is None else "（%s）" % result.field),
              "・条件未達ではありません。古い日付に落とした判定や前日補完は行っていません。市場状態は変更していません。"]
    if result.detail:
        detail.append("・先に処理するセッション: %s" % result.detail)
    detail += ["・" + t for t in ERROR_HINT.get(result.code, [])]
    return "今朝は判定できませんでした（条件未達ではありません）", body, tuple(detail)


def plain_notice(result):
    """The parts of the notice that a person reads, from the result of a day (the judgment itself, never from a text)."""
    label = date_label(result.d)
    if isinstance(result, ErrorResult):
        conclusion, body, detail = _error_parts(result)
        head = "【SOXL %s】%s" % (label, conclusion) if label else "【SOXL】" + conclusion
        return PlainNotice(head, body, (), detail)
    buy = _day_parts(result)
    body = (_today(buy.today, buy.tail),) + tuple(buy.rest)
    return PlainNotice("【SOXL %sの判定】%s" % (label, buy.conclusion), body, (), _day_detail(result), label,
                       buy.conclusion, buy.today, buy.tail, buy.kind)


def render_message(result):
    if isinstance(result, ErrorResult):
        out = [
            "【SOXL日次・ローカルプレビュー（実送信なし）】 対象D=%s ／実行区分: %s"
            % (result.d, CLASS_LABEL[result.run_class]),
            "  コード: %s%s" % (result.code, "" if result.field is None else "（%s）" % result.field),
            "  条件未達ではありません。古い日付に落とした判定や前日補完は行っていません。市場状態は変更していません。",
        ]
        if result.detail:
            out.append("  先に処理するセッション: %s" % result.detail)
        out += ["  " + t for t in ERROR_HINT.get(result.code, [])]
        return "\n".join(out)
    meta = result.series_meta
    lines = [
        "【SOXL日次・ローカルプレビュー（実送信なし）】 対象D=%s ／実行区分: %s"
        % (result.d, CLASS_LABEL[result.run_class]),
    ]
    emphasis = ratio_line(result)
    if emphasis is not None:
        lines.append(emphasis)
    lines += [
        "データ: 検査済み（SOXX価格定義=%s、前史 %s〜%s、%d行%s）"
        % (meta.get("price_definition"), meta.get("first_date"), meta.get("last_date"), meta.get("rows"),
           _manifest_text(meta)),
        "市場側（F&G以外の条件を含む判定）",
    ]
    lines += [_rule_line(result.rules[k]) for k in ("EXFEAR", "NORMAL", "TREND")]
    if result.decision is None:
        lines.append("F&G現在値（目視）: 未記録 → 購入条件は未確定です。")
        if result.run_class is RunClass.WAITING_FG:
            lines += _branch_lines(result)
        lines.append("  ※この日のdecision観測を記録しないと（合図なしの日も）、次のセッションを処理するときにarmedが不明、"
                     "連続数が0になります。毎日記録してください。")
    else:
        lines.append("F&G現在値（目視）: %s（decision、observed_at=%s、対象D=%s）"
                     % (("%g" % result.decision.value), result.decision.observed_at.isoformat(), result.d))
    lines.append("市場状態: armed=%s、連続数（確認済み観測）=%d、前日normal_raw=%s"
                 % (TRI_LABEL[result.effective_armed], result.effective_streak,
                    TRI_LABEL[result.effective_prev_normal_raw]))
    if result.gap:
        lines.append("  前日までの観測が途切れたため、armedを不明・連続数を0にしました（F&G=0という意味ではありません）。")
    lines += _profile_lines(result)
    if result.soxl_close is not None:
        lines.append("P20の原価目安 b*=%s（SOXL D終値%s÷1.2、%s、セント未満切り捨て）"
                     % (bstar(result.soxl_close, result.series_meta.get("soxl_close_definition")),
                        result.soxl_close, PRICE_DEF_SOXL_CLOSE))
        lines.append("  " + BSTAR_NOTE)
        lines.append("  b*と原価の差が0.01未満の境界付近は、表示だけで断定せず n×D終値÷B−1≧0.20 を直接確認してください。")
    else:
        lines.append("P20の原価目安 b*: SOXL D終値が入力にないため表示しません。")
    lines.append(FORBIDDEN_HINT)
    return "\n".join(lines)


def render_summary(result):
    lines = ["――完了サマリ（ローカルプレビュー・実送信なし）――"]
    if isinstance(result, ErrorResult):
        check = ("観測記録の検査: 衝突（価格データの異常ではありません。コード=%s）" % result.code
                 if result.run_class is RunClass.CONFLICT else "データ検査: 異常（コード=%s）" % result.code)
        lines += [
            "実行区分: %s" % CLASS_LABEL[result.run_class],
            "対象D: %s" % result.d,
            check,
            "状態更新: なし（既存の市場状態は変更していません）",
            "記録・通知: 本コアは保存・送信しません（Sheets/Discord未接続）",
            "終了コード: %d" % result.exit_code,
        ]
        return "\n".join(lines)
    if result.decision is None:
        update = "保留（decision観測が未記録のため前日までの状態を維持）"
    elif result.state_updated:
        update = "次状態候補あり（as_of_d=%s。保存はしません）" % result.next_state.as_of_d
    else:
        update = "変更なし（同じDの再実行。保存済みの基点と固定decisionから再計算）"
    lines += [
        "実行区分: %s" % CLASS_LABEL[result.run_class],
        "対象D: %s（確定: %s、次回寄付き: %s）" % (result.d, result.close_at.isoformat(), result.next_open_at.isoformat()),
        "データ検査: 正常",
        "F&G: %s" % ("decision記録あり" if result.decision else "未記録"),
        "状態更新: " + update,
        "記録・通知: 本コアは保存・送信しません（Sheets/Discord未接続）",
        "終了コード: %d" % result.exit_code,
    ]
    return "\n".join(lines)


def render(result):
    return render_message(result) + "\n\n" + render_summary(result)
