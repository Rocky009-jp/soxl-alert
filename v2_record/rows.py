"""The rows of the record (design 4): one row per target day D, made only from an effective APPLY of a validated history
(N-03), the SOXL close of the pinned market.json, and the state of the D-morning key of the outbox (N-05).

Pure functions over values passed in: no file, clock, network, environment variable or git. Nothing is judged again and
nothing is computed apart from the judgment: the words are read from the stored transition result and state, b* is
v2_core.display.bstar itself, and a number is only rounded for display. A value that is missing is an empty text (never 0)."""
import datetime as dt
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from v2_core.display import bstar
from v2_core.errors import CoreError
from v2_core.fixture import PRICE_DEF_SOXL_CLOSE

# --- the 17 keys, in the order of the questions of the form (design 4) ---------------------------------------------------
KEYS = ("d", "result", "rule", "ratio", "today", "fg", "fg_at", "soxx", "sma200", "rsi", "rsi_prev", "shd", "armed",
        "streak", "soxl", "bstar", "notice")

CONDITION_MET, REFERENCE_UNCONFIRMED, NO_SIGNAL = "CONDITION_MET", "REFERENCE_UNCONFIRMED", "NO_SIGNAL"
RESULT_WORDS = {CONDITION_MET: "買い合図あり", REFERENCE_UNCONFIRMED: "参考・未確認", NO_SIGNAL: "買い合図なし"}
RULE_ORDER = ("EXFEAR", "NORMAL", "TREND")
RULE_WORDS = {"EXFEAR": "極端恐怖", "NORMAL": "通常買い", "TREND": "トレンド参加"}
NO_RULE = "なし"
ARMED_WORDS = {"TRUE": "できている", "FALSE": "消費済み", "UNKNOWN": "不明"}
NOTICE_SENT, NOTICE_UNKNOWN, NOTICE_NONE = "送信済み", "不明", "送信なし"
NOTICE_WORDS = (NOTICE_SENT, NOTICE_UNKNOWN, NOTICE_NONE)

TODAY_BUY = "今夜の寄付きで購入する場合、利用可能資金の%d%%が目安"
TODAY_TREND = TODAY_BUY + "（0株か再参加のときだけ）"
TODAY_UNCONFIRMED = "前提が未確認。購入は手元で判断（目安%d%%）"
TODAY_NONE = "購入の合図なし"

ROW_INVALID = "record_row_invalid"
JST = dt.timezone(dt.timedelta(hours=9))
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_UTC = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(\.[0-9]{6})?Z")
_CENT = Decimal("0.01")


class RecordError(CoreError):
    """A fixed code and a field name only (never a value of the history, the form or the response)."""


def _bad(field):
    return RecordError(ROW_INVALID, field)


def is_date(text):
    ok = type(text) is str and _DATE.fullmatch(text) is not None
    if ok:
        try:
            ok = dt.date.fromisoformat(text).isoformat() == text
        except ValueError:
            ok = False
    return ok


def _number(x):
    """A Decimal of a stored number (a bool is not one), or None for None. Anything else is a row error."""
    if x is None:
        return None
    if isinstance(x, bool) or not isinstance(x, (int, float, Decimal)):
        raise _bad("number")
    try:
        value = x if isinstance(x, Decimal) else Decimal(str(x))
    except InvalidOperation:
        raise _bad("number") from None
    if not value.is_finite():
        raise _bad("number")
    return value


def cents(x):
    """Two decimals, rounded half up for display only; empty for a missing value."""
    value = _number(x)
    return "" if value is None else str(value.quantize(_CENT, rounding=ROUND_HALF_UP))


def whole(x):
    """An integer as it is; a value with a fraction keeps two decimals (a band is never moved by the display)."""
    value = _number(x)
    if value is None:
        return ""
    if value == value.to_integral_value():
        return str(int(value))
    return str(value.quantize(_CENT, rounding=ROUND_HALF_UP))


def jst_minute(text):
    """The stored UTC time text (YYYY-MM-DDTHH:MM:SS[.ffffff]Z) as 'YYYY-MM-DD HH:MM' in Japan time; empty for None."""
    if text is None:
        return ""
    found = _UTC.fullmatch(text) if type(text) is str else None
    if found is None:
        raise _bad("observed_at")
    try:
        when = dt.datetime.fromisoformat(found.group(1)).replace(tzinfo=dt.timezone.utc)
    except ValueError:
        raise _bad("observed_at") from None
    return when.astimezone(JST).strftime("%Y-%m-%d %H:%M")


def _get(mapping, key, field):
    if not isinstance(mapping, dict) or key not in mapping:
        raise _bad(field)
    return mapping[key]


def signal_of(transition):
    """(result word, rule word, ratio, today text) of a stored transition result (P-01: the run class is named; the rule is
    the first MET of EXFEAR, NORMAL, TREND for CONDITION_MET and the first UNCONFIRMED for REFERENCE_UNCONFIRMED)."""
    run_class = _get(transition, "run_class", "run_class")
    if type(run_class) is not str or run_class not in RESULT_WORDS:
        raise _bad("run_class")
    if run_class == NO_SIGNAL:
        return RESULT_WORDS[run_class], NO_RULE, 0, TODAY_NONE
    rules = _get(transition, "rules", "rules")
    want = "MET" if run_class == CONDITION_MET else "UNCONFIRMED"
    found = [name for name in RULE_ORDER if _get(_get(rules, name, "rules"), "status", "rules") == want]
    if not found:
        raise _bad("rules")
    name = found[0]
    ratio = _get(rules[name], "ratio", "ratio")
    if type(ratio) is not int or not 0 < ratio <= 100:
        raise _bad("ratio")
    if run_class == REFERENCE_UNCONFIRMED:
        today = TODAY_UNCONFIRMED % ratio
    else:
        today = (TODAY_TREND if name == "TREND" else TODAY_BUY) % ratio
    return RESULT_WORDS[run_class], RULE_WORDS[name], ratio, today


def notice_word(statuses):
    """The notice column (N-05) from the statuses of the original D-morning key and its resends, as the outbox reads them:
    any SENT -> sent; else any UNKNOWN or DAMAGED -> unknown; else (NONE, NOT_SENT, nothing) -> not sent."""
    statuses = list(statuses)
    if "SENT" in statuses:
        return NOTICE_SENT
    if "UNKNOWN" in statuses or "DAMAGED" in statuses:
        return NOTICE_UNKNOWN
    return NOTICE_NONE


def row_values(event, soxl_close, notice):
    """{key: text} of one effective APPLY. soxl_close: the D close of SOXL in market.json (a number) or None. notice: one of
    NOTICE_WORDS. Raises RecordError(record_row_invalid) when the record is not in the stored shape."""
    if _get(event, "kind", "kind") != "APPLY":
        raise _bad("kind")
    d = _get(event, "d", "d")
    if not is_date(d):
        raise _bad("d")
    if notice not in NOTICE_WORDS:
        raise _bad("notice")
    result, rule, ratio, today = signal_of(_get(event, "transition_result", "transition_result"))
    inputs = _get(event, "confirmed_inputs", "confirmed_inputs")
    row = _get(inputs, "row", "row")
    if not isinstance(row, dict) or row.get("date") != d:
        raise _bad("row")
    decision = _get(inputs, "decision", "decision")
    if decision is not None and not isinstance(decision, dict):
        raise _bad("decision")
    state = _get(event, "state_after", "state_after")
    armed = _get(state, "armed", "armed")
    streak = _get(state, "streak", "streak")
    if armed not in ARMED_WORDS:
        raise _bad("armed")
    if type(streak) is not int or streak < 0:
        raise _bad("streak")
    close = _number(soxl_close)
    if close is not None and close <= 0:
        raise _bad("soxl")
    values = {
        "d": d, "result": result, "rule": rule, "ratio": str(ratio), "today": today,
        "fg": "" if decision is None else whole(_get(decision, "current_fg_value", "decision")),
        "fg_at": "" if decision is None else jst_minute(_get(decision, "observed_at_iso8601", "decision")),
        "soxx": cents(_get(row, "soxx", "row")), "sma200": cents(_get(row, "sma", "row")),
        "rsi": cents(_get(row, "rsi", "row")), "rsi_prev": cents(_get(row, "prev_rsi", "row")),
        "shd": cents(_get(row, "shd", "row")), "armed": ARMED_WORDS[armed], "streak": str(streak),
        "soxl": "" if close is None else cents(close),
        "bstar": "" if close is None else str(bstar(close, PRICE_DEF_SOXL_CLOSE)),
        "notice": notice}
    return {k: values[k] for k in KEYS}


def effective_applies(events, check, start_after):
    """{D: event} of the APPLY records on the effective chain (validate_history's effective_seqs, N-03) whose D is after
    start_after; a superseded record never makes a row. When the chain holds two APPLY of one D, the later one is the one."""
    by_d = {}
    for seq in check.effective_seqs:
        event = events[seq]
        if event.get("kind") == "APPLY" and is_date(event.get("d")) and event["d"] > start_after:
            by_d[event["d"]] = event
    return by_d
