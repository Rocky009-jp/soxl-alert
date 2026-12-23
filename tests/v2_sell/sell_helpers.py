"""Helpers for the sell-signal tests (never imported by the runtime): fictitious prices only, a stand-in for the Git of a
commit, and the judged days of the existing text tests. Nothing here reads the clock or the network."""
import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for _p in (HERE, ROOT, os.path.join(ROOT, "tests", "v2_core"), os.path.join(ROOT, "tests", "v2_notify"),
           os.path.join(ROOT, "tests", "v2_ratio"), os.path.join(ROOT, "tests", "v2_notice")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import notice_cases as C  # noqa: E402
import ratio_cases as R  # noqa: E402
import s4b_helpers as H  # noqa: E402  (existing helper; it also disables sockets)
import v2_helpers as h  # noqa: E402
import v2_daily_run as A  # noqa: E402
import v2_notify as N  # noqa: E402
import v2_position as P  # noqa: E402
from v2_core import display  # noqa: E402

JST = timezone(timedelta(hours=9))
DEF = "close_split_adjusted_not_dividend_adjusted"
NOW = datetime(2026, 12, 15, 7, 40, tzinfo=JST)
HEADER = ",".join(P.COLUMNS)
SESSIONS = h.make_sessions(R.DATES)
RESULTS = dict(R.results(ROOT))
RESULTS.update(C.more_results(ROOT))
REAL = C.real_cases(ROOT)
CLOSE = Decimal("30.709999084472656")          # the shape of a close of market.json

# fictitious rows; (price, cost_basis, rounding) and the state that close 30.709999084472656 gives
ROW_MET = "pos-20261214T0712,avg_cost,25.40,fee_unknown,unknown,,2026-12-14T07:12+09:00"
ROW_BOUNDARY = "pos-20261214T0712,avg_cost,25.59,fee_unknown,unknown,,2026-12-14T07:12+09:00"
ROW_NOT_MET = "pos-20261214T0712,avg_cost,40.00,fee_unknown,unknown,,2026-12-14T07:12+09:00"
ROW_FLAT = "pos-20261230T0705,sold_all,,,,2026-12-29,2026-12-14T07:05+09:00"
ROW_MULTIPLE = "pos-20261214T0700,multiple,,,,,2026-12-14T07:00+09:00"


def csv_of(*rows, header=HEADER):
    return ("\n".join([header] + list(rows)) + "\n").encode("utf-8")


class FakeGit(object):
    """The two calls that read_position makes, on a tree of one commit: {name: bytes} (mode 100644)."""

    def __init__(self, files, error=None):
        self.files, self.error = files, error

    def tree(self, commit):
        if self.error is not None:
            raise self.error
        return {name: ("100644", "blob", name) for name in self.files}

    def blob(self, commit, name):
        return self.files.get(name)


def position(*rows, now=NOW, header=HEADER):
    return P.read_position(FakeGit({"position.csv": csv_of(*rows, header=header)}), "c" * 40, now)


def sell(row, close=CLOSE):
    return P.judge_sell("2026-12-14", close, DEF, position(row) if row is not None else
                        P.read_position(FakeGit({}), "c" * 40, NOW))


SELLS = {"met": sell(ROW_MET), "boundary": sell(ROW_BOUNDARY), "not_met": sell(ROW_NOT_MET), "none": sell(None),
         "flat": sell(ROW_FLAT), "multiple": sell(ROW_MULTIPLE), "unreadable": sell("x,y"),
         "not_judged": P.not_judged("error")}


def report_of(result, close=CLOSE, d=None, notes=()):
    plain = display.plain_notice(result)._replace(notes=tuple(notes))
    return A.RunReport(A.DONE, d or result.d, (), "PREPARED", "text", plain=plain, soxl_close=close,
                       soxl_close_definition=DEF)


def text_of(result, sell_result=None, sessions=SESSIONS, d=None):
    return N.compose_notice(report_of(result, d=d), sessions, datetime(2026, 1, 10, 7, 40, tzinfo=JST), sell_result).text


def above(text):
    return text.split("\n" + display.SEPARATOR + "\n")[0].split("\n")


def below(text):
    return text.split("\n" + display.SEPARATOR + "\n")[1].split("\n")
