"""Reviewer's check 1 (dump): the parts of the notice (plain_notice) of many judged days, made by the real core.
usage: dump_plain.py <tree> <out.json>   (run once on the accepted tree 7f0a509 and once on the tested tree)"""
import itertools, json, os, sys
root = sys.argv[1]
sys.path.insert(0, root); sys.path.insert(0, os.path.join(root, "tests", "v2_core"))
import v2_helpers as h
from v2_core import display, engine
from v2_core.state import MarketState
from v2_core.tri import Tri

DATES = ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09", "2026-01-12", "2026-01-13"]
D, PREV = "2026-01-09", "2026-01-08"
sessions = h.make_sessions(DATES)
ROWS = {"weak": h.WEAK, "normal": h.NORMAL_OK, "trend": h.TREND_OK,
        "both": dict(soxx=110.0, rsi=56.0, shd=-1.0, prev_rsi=54.0)}
TRI = {"T": Tri.TRUE, "F": Tri.FALSE, "U": Tri.UNKNOWN}
out = {}
for (rn, ra), f, a, streak, p, close, last in itertools.product(
        ROWS.items(), (None, 0, 10, 24.99, 25, 27, 29.99, 30, 55.5, 100), "TFU", (0, 1, 2, 3), "TFU",
        (48.0, 30.709999084472656, None), (PREV, "2026-01-07")):
    series = h.StubSeries([h.row(d, **(ra if d == D else h.WEAK)) for d in DATES])
    if close is not None:
        series.closes[D] = close
    obs = [] if f is None else [h.obs("r", D, f)]
    result = engine.run_day_safe(MarketState(last, TRI[a], streak, TRI[p]), D, series, sessions, obs)
    plain = display.plain_notice(result)
    key = "|".join(str(x) for x in (rn, f, a, streak, p, close, last))
    item = {"type": type(result).__name__, "heading": plain.heading, "body": list(plain.body), "detail": list(plain.detail)}
    for name in ("label", "conclusion", "today_text", "today_tail", "buy_kind"):
        if hasattr(plain, name):
            item[name] = getattr(plain, name)
    out[key] = item
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, sort_keys=True)
print(len(out), "cases")
