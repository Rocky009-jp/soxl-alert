"""V2 sell signal (P20): read the holder's reports (position.csv on the ledger ref) and judge the P20 price condition.

Pure functions only: no clock (the time is passed in), file, network, environment variable or process; the one Git call is
the read of the blob of a commit that the caller already fetched. No float is used; a number is a Decimal. What is read is
for the text of a notice only: it changes no judgment, state, history, outbox key or exit code. A value never shows the
average cost in its repr. Design: docs/tasks/V2_SELL_SIGNAL_DESIGN.md."""
from .judge import judge_sell
from .ledger import COLUMNS, NAME, read_position
from .values import (BOUNDARY, FLAT, HOLD, MET, MULTIPLE, NONE, NOT_JUDGED, NOT_MET, UNREADABLE, Position, SellResult,
                     not_judged)

__all__ = ["judge_sell", "read_position", "not_judged", "Position", "SellResult", "COLUMNS", "NAME", "HOLD", "MET",
           "BOUNDARY", "NOT_MET", "NONE", "FLAT", "MULTIPLE", "UNREADABLE", "NOT_JUDGED"]
