"""Independent check: real core transitions -> stored shape -> row_values; compare with the notice's own choice (ratio_emphasis)."""
import sys, itertools, datetime as dt
sys.path.insert(0, sys.argv[1])
from v2_core.transition import apply_transition, RunClass, RuleStatus
from v2_core.state import MarketState
from v2_core.tri import Tri
from v2_core.fixture import MarketRow
from v2_core.observations import Observation
from v2_core.display import ratio_emphasis, RULE_LABEL
from v2_persistence.events import serialize_transition, row_dict, decision_dict
from v2_record import rows as RW
import inspect
print(inspect.signature(MarketRow))
D, PREV = "2026-12-15", "2026-12-14"
n = bad = 0
seen = {}
for armed, streak, pnr, fg, soxx_above, rsi, prsi, shd in itertools.product(
        (Tri.TRUE, Tri.FALSE, Tri.UNKNOWN), (0, 1, 2, 3), (Tri.TRUE, Tri.FALSE, Tri.UNKNOWN),
        (0.0, 10.0, 24.99, 25.0, 27.0, 29.99, 30.0, 55.5, 100.0), (True, False), (40.0, 55.0, 56.0), (50.0, 56.0), (-1.0, 1.0)):
    base = MarketState(PREV, armed, streak, pnr, None, None)
    row = MarketRow(date=D, soxx=110.0 if soxx_above else 90.0, sma=100.0, rsi=rsi, shd=shd, prev_rsi=prsi)
    obs = Observation("fg-" + D, "observed", "decision", fg, dt.datetime(2026, 12, 15, 21, 29, tzinfo=dt.timezone.utc), D)
    t = apply_transition(base, D, PREV, row, None, obs)
    ev = {"kind": "APPLY", "d": D, "transition_result": serialize_transition(t),
          "confirmed_inputs": {"row": row_dict(row), "decision": decision_dict(obs)},
          "state_after": t.next_state.to_dict()}
    n += 1
    try:
        got = RW.row_values(ev, 30.14, RW.NOTICE_NONE)
    except Exception as e:
        bad += 1
        print("REFUSED", armed, streak, pnr, fg, t.run_class, getattr(e, "field", e))
        continue
    emph = ratio_emphasis(t)
    key = (t.run_class.value, got["result"], got["rule"], got["ratio"])
    seen[key] = seen.get(key, 0) + 1
    if t.run_class is RunClass.NO_SIGNAL:
        assert emph is None and (got["rule"], got["ratio"]) == ("なし", "0"), key
    else:
        rule, confirmed = emph
        words = {"EXFEAR": "極端恐怖", "NORMAL": "通常買い", "TREND": "トレンド参加"}
        assert got["rule"] == words[rule.name] and got["ratio"] == str(rule.ratio), (key, rule)
        assert (got["result"] == "買い合図あり") == confirmed, key
        nsig = sum(1 for r in t.rules.values() if r.status in (RuleStatus.MET, RuleStatus.UNCONFIRMED))
        assert nsig == 1, ("more than one signal rule", key)
    assert got["armed"] == {"TRUE": "できている", "FALSE": "消費済み", "UNKNOWN": "不明"}[t.next_state.armed.value]
    assert got["streak"] == str(t.next_state.streak)
print("cases", n, "refused", bad)
for k, v in sorted(seen.items()):
    print(v, k)
