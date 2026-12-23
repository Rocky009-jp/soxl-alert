"""position.csv of the ledger ref (design 3.2 / 3.3 / 4.1): read at the commit that the F&G ledger was read at, so that no
further fetch is made. The latest report by observed_at is used; a row written wrongly anywhere makes the whole file
UNREADABLE, never a silently older report. Nothing is written."""
import csv
import datetime as dt
import io
import re
from decimal import Decimal

from v2_core.errors import CoreError

from .values import (COST_BASES, FLAT, HOLD, MULTIPLE, NONE, NOT_JUDGED, ROUNDINGS, UNREADABLE, Position)

NAME = "position.csv"
COLUMNS = ("record_id", "kind", "avg_cost_usd", "cost_basis", "rounding", "sold_us_session_date", "observed_at_iso8601")
AVG_COST, SOLD_ALL, KIND_MULTIPLE = "avg_cost", "sold_all", "multiple"

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_PRICE = re.compile(r"[0-9]{1,7}(\.[0-9]{1,4})?")
_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}\+09:00")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class _Bad(Exception):
    """A fixed reason word only."""


def _need(ok, reason):
    if not ok:
        raise _Bad(reason)


def _date(text):
    if _DATE.fullmatch(text) is None:
        return False
    try:
        dt.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _when(text):
    _need(_TIME.fullmatch(text) is not None, "observed_at")
    try:
        return dt.datetime.fromisoformat(text)
    except ValueError:
        raise _Bad("observed_at") from None


def _row(cells):
    """The position of one row, or _Bad."""
    _need(len(cells) == len(COLUMNS), "columns")
    record_id, kind, price, basis, rounding, sold, observed = (c.strip() for c in cells)
    _need(_ID.fullmatch(record_id) is not None, "record_id")
    when = _when(observed)
    if kind == AVG_COST:
        _need(_PRICE.fullmatch(price) is not None and Decimal(price) > 0, "avg_cost_usd")
        _need(basis in COST_BASES, "cost_basis")
        _need(rounding in ROUNDINGS, "rounding")
        _need(sold == "", "sold_date")
        return Position(HOLD, record_id=record_id, price=price, cost_basis=basis, rounding=rounding, observed_at=when)
    _need(kind in (SOLD_ALL, KIND_MULTIPLE), "kind")
    _need(price == "" and basis == "" and rounding == "", "values")
    if kind == SOLD_ALL:
        _need(_date(sold), "sold_date")
        return Position(FLAT, record_id=record_id, sold_date=sold, observed_at=when)
    _need(sold == "", "sold_date")
    return Position(MULTIPLE, record_id=record_id, observed_at=when)


def _parse(data, now):
    try:
        text = data.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(text, newline=""))
        header = next(reader)
        body = [row for row in reader if any(cell.strip() for cell in row)]
    except (UnicodeDecodeError, csv.Error, StopIteration):
        raise _Bad("not_csv") from None
    _need(tuple(c.strip() for c in header) == COLUMNS, "header")
    rows = [_row(cells) for cells in body]
    if not rows:
        return Position(NONE)
    ids = [r.record_id for r in rows]
    _need(len(set(ids)) == len(ids), "duplicate_record_id")
    _need(all(r.observed_at <= now for r in rows), "future_row")
    latest = max(r.observed_at for r in rows)
    chosen = [r for r in rows if r.observed_at == latest]
    _need(len(chosen) == 1, "same_time")
    return chosen[0]


def read_position(git, commit, now):
    """The position of position.csv of `commit` as of `now` (an aware datetime). Never raises: NONE (no file or no row),
    UNREADABLE (a file that cannot be read or is written wrongly; Git failing) or NOT_JUDGED (any other error)."""
    try:
        entry = git.tree(commit).get(NAME)
        if entry is None:
            return Position(NONE)
        data = git.blob(commit, NAME)
        if data is None:                       # not a regular file
            return Position(UNREADABLE, reason="not_a_file")
        return _parse(data, now)
    except _Bad as error:
        return Position(UNREADABLE, reason=error.args[0])
    except CoreError:
        return Position(UNREADABLE, reason="git")
    except Exception:
        return Position(NOT_JUDGED, reason="error")
