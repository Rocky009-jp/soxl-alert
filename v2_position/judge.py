"""The P20 price condition of one morning (design 4.2 / 4.3): D close >= 1.2 x the average cost, with the width of the
rounding of the screen and of an unconfirmed purchase fee. Only products of Decimals are compared (nothing is divided in a
comparison), so the result does not depend on the precision of the caller's context."""
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Context, Decimal, localcontext

from v2_core.fixture import PRICE_DEF_SOXL_CLOSE

from .values import (BOUNDARY, FEE_INCLUDED, HALF_UP, HOLD, MET, NOT_JUDGED, NOT_MET, UNREADABLE, Position, SellResult,
                     not_judged)

GAIN = Decimal("1.2")                                 # P20: the close is at least 1.2 x the cost per share
FEE_WIDTH = Decimal("1.00495")                        # the purchase fee (0.495%) when the screen may not include it
LOWEST, HIGHEST = Decimal("0.02"), Decimal("50")      # outside these (close / price) the digits do not fit
_CENT = Decimal("0.01")
_MILLI = Decimal("0.001")


def _label(day):
    """'M/D' of an ISO date text."""
    return "%d/%d" % (int(day[5:7]), int(day[8:]))


def _reported(when):
    return "%d/%d %02d:%02d" % (when.month, when.day, when.hour, when.minute)


def _close(close, definition):
    """The close as a positive finite Decimal (of its text, as bstar does), or None."""
    if definition != PRICE_DEF_SOXL_CLOSE or isinstance(close, bool) or not isinstance(close, (Decimal, int, float)):
        return None
    value = close if isinstance(close, Decimal) else Decimal(str(close))
    return value if value.is_finite() and value > 0 else None


def _bounds(price, rounding):
    b = Decimal(price)
    unit = Decimal(1).scaleb(b.as_tuple().exponent)          # the unit of the last digit that was reported
    half = unit / 2 if rounding == HALF_UP else unit
    return b, b - half, b + half


def judge_sell(target_d, soxl_close, soxl_close_definition, position):
    """The SellResult of the morning of target_d. A position that is not HOLD keeps its state; HOLD needs the SOXL close
    of D (the raw split-adjusted close), else NOT_JUDGED."""
    if not isinstance(position, Position):
        raise TypeError("position")
    if position.state != HOLD:
        sold = None if position.sold_date is None else _label(position.sold_date)
        reported = None if position.observed_at is None else _reported(position.observed_at)
        return SellResult(position.state, record_id=position.record_id, sold=sold, reported=reported,
                          reason=position.reason)
    with localcontext(Context(prec=50)):
        c = _close(soxl_close, soxl_close_definition)
        if c is None or target_d is None:
            return not_judged("no_close")
        b, low, high = _bounds(position.price, position.rounding)
        if c < LOWEST * b or c > HIGHEST * b:
            return SellResult(UNREADABLE, record_id=position.record_id, reason="scale")
        fee = Decimal(1) if position.cost_basis == FEE_INCLUDED else FEE_WIDTH
        if GAIN * high * fee <= c:
            state = MET
        elif GAIN * low > c:
            state = NOT_MET
        else:
            state = BOUNDARY
        ratio = (c / b).quantize(_MILLI, rounding=ROUND_FLOOR)     # floored: a day short of 20% never shows 1.200
        return SellResult(state, record_id=position.record_id, price=position.price, cost_basis=position.cost_basis,
                          rounding=position.rounding, reported=_reported(position.observed_at),
                          close=str(c.quantize(_CENT, rounding=ROUND_HALF_UP)), ratio=str(ratio),
                          target=str((GAIN * b).quantize(_CENT, rounding=ROUND_CEILING)))
