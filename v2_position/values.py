"""The words and the immutable values of the sell signal. No file, clock, network or store."""

# The states of the reading of position.csv that are not judged further; HOLD is judged into MET / BOUNDARY / NOT_MET.
HOLD = "HOLD"
MET, BOUNDARY, NOT_MET = "MET", "BOUNDARY", "NOT_MET"
NONE, FLAT, MULTIPLE, UNREADABLE, NOT_JUDGED = "NONE", "FLAT", "MULTIPLE", "UNREADABLE", "NOT_JUDGED"
POSITION_STATES = (HOLD, NONE, FLAT, MULTIPLE, UNREADABLE, NOT_JUDGED)
SELL_STATES = (MET, BOUNDARY, NOT_MET, NONE, FLAT, MULTIPLE, UNREADABLE, NOT_JUDGED)

FEE_INCLUDED, FEE_UNKNOWN = "fee_included", "fee_unknown"
COST_BASES = (FEE_INCLUDED, FEE_UNKNOWN)
HALF_UP, ROUNDING_UNKNOWN = "half_up", "unknown"
ROUNDINGS = (HALF_UP, ROUNDING_UNKNOWN)


class _Immutable(object):
    _NAMES = ()
    __slots__ = ()

    def __init__(self, state, **values):
        object.__setattr__(self, "state", state)
        for name in self._NAMES[1:]:
            object.__setattr__(self, name, values.pop(name, None))
        if values:
            raise TypeError("unknown field")

    def __setattr__(self, name, value):
        raise AttributeError("%s is immutable" % type(self).__name__)

    def __delattr__(self, name):
        raise AttributeError("%s is immutable" % type(self).__name__)

    def _fields(self):
        return tuple(getattr(self, n) for n in self._NAMES)

    def __eq__(self, other):
        return type(other) is type(self) and self._fields() == other._fields()

    def __hash__(self):
        return hash(self._fields())

    def __repr__(self):                       # never the price
        return "%s(state=%s, record_id=%s, reason=%s)" % (type(self).__name__, self.state, self.record_id, self.reason)


class Position(_Immutable):
    """The latest report of position.csv: the state (POSITION_STATES), the record_id of the row, the price as reported (a
    text), cost_basis, rounding, the US session date of a full sale (a text), the time of the report (an aware datetime) and,
    for UNREADABLE / NOT_JUDGED, a fixed reason word."""

    _NAMES = ("state", "record_id", "price", "cost_basis", "rounding", "sold_date", "observed_at", "reason")
    __slots__ = _NAMES

    def __init__(self, state, **values):
        if state not in POSITION_STATES:
            raise ValueError("state")
        _Immutable.__init__(self, state, **values)


class SellResult(_Immutable):
    """What one morning says about a sale: the state (SELL_STATES), the report that was used (record_id, price, cost_basis,
    rounding, reported "M/D HH:MM" in Japan time, sold "M/D" of a full sale) and, when the price was judged, the close of D
    (shown to the cent), the close over the price (3 decimals, floored) and the target close (1.2 x price, raised to the
    cent). Every value that is shown is already a text."""

    _NAMES = ("state", "record_id", "price", "cost_basis", "rounding", "reported", "sold", "close", "ratio", "target",
              "reason")
    __slots__ = _NAMES

    def __init__(self, state, **values):
        if state not in SELL_STATES:
            raise ValueError("state")
        _Immutable.__init__(self, state, **values)


def not_judged(reason=None):
    return SellResult(NOT_JUDGED, reason=reason)
