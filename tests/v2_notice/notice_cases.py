"""The scenarios of the plain-notice tests (never imported by the runtime).

more_results(root) makes judgments (the result of the core) for the days that the ratio tests do not have: every band of
the F&G with every reason, the three states of the preparation for the next signals, the days without the F&G. real_cases(root)
rebuilds the three days that the request names (N-05): a real day of D=2026-12-14, a real day of D=2026-11-19 and a morning
without the F&G. facts(root) runs a few whole mornings and returns the values that must not change (N-02); the file
golden_090dfce.json holds what it returned at the code start 090dfce. Nothing here reads the clock, a file other than the
sources, or the network: every time comes from the values written below."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
D = "2026-01-09"
PREV = "2026-01-08"
DATES = ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09", "2026-01-12", "2026-01-13"]


def _modules(root):
    for path in (root, os.path.join(root, "tests", "v2_core")):
        if path not in sys.path:
            sys.path.insert(0, path)
    import v2_helpers as h
    from v2_core import display, engine
    from v2_core.state import MarketState
    from v2_core.tri import Tri
    return h, display, engine, MarketState, Tri


def more_results(root):
    """{name: the result of the core} for the days that the ratio tests do not hold."""
    h, display, engine, MarketState, Tri = _modules(root)
    sessions = h.make_sessions(DATES)

    def day(row_args, f, armed=Tri.TRUE, streak=0, prev_nr=Tri.FALSE, close=48.00):
        series = h.StubSeries([h.row(d, **(row_args if d == D else h.WEAK)) for d in DATES])
        series.closes[D] = close
        obs = [] if f is None else [h.obs("r", D, f)]
        return engine.run_day_safe(MarketState(PREV, armed, streak, prev_nr), D, series, sessions, obs)

    return {
        "normal_market_not_met": day(h.WEAK, 27),
        "normal_after_normal": day(h.NORMAL_OK, 27, prev_nr=Tri.TRUE),
        "normal_not_ready": day(h.NORMAL_OK, 27, armed=Tri.FALSE),
        "trend_not_met": day(h.WEAK, 33),
        "ready_after_third_day": day(h.WEAK, 31, armed=Tri.FALSE, streak=2),
        "ready_one_day": day(h.WEAK, 31, armed=Tri.FALSE, streak=0),
        "ready_unknown": day(h.WEAK, 40, armed=Tri.UNKNOWN),
        "ready_decimal_fg": day(h.WEAK, 24.5, armed=Tri.FALSE),
        "no_fg_no_signal": day(h.WEAK, None, armed=Tri.FALSE),
        "no_fg_normal_after_normal": day(h.NORMAL_OK, None, prev_nr=Tri.TRUE),
        "no_fg_normal_not_ready": day(h.NORMAL_OK, None, armed=Tri.FALSE),
        "no_fg_unconfirmed": day(h.NORMAL_OK, None, armed=Tri.UNKNOWN),
        "no_close": day(h.WEAK, 40, close=None),
    }


def real_cases(root):
    """{name: (result, sessions)} for the three days of N-05 (the real series is replaced by rows of the same shape)."""
    h, display, engine, MarketState, Tri = _modules(root)

    def make(dates, d, prev_state, f, observed_at, close, last_date, rows, sha, row_args):
        class Series(h.StubSeries):
            def through(self, upto):
                return Series([r for r in self.rows.values() if r.date <= upto])._copy_closes(self)

            def description(self):
                return {"price_definition": "adj_close_total_return",
                        "soxl_close_definition": "close_split_adjusted_not_dividend_adjusted", "rows": rows,
                        "first_date": "2010-02-11", "last_date": last_date,
                        "input_manifest": [{"sha256": sha + "0" * 52}]}

        series = Series([h.row(x, **(row_args if x == d else h.WEAK)) for x in dates])
        series.closes[d] = close
        sessions = h.make_sessions(dates)
        observations = []
        if f is not None:
            observation = h.obs("r", d, f, hour=21)
            observation["observed_at_iso8601"] = observed_at
            observations = [observation]
        return engine.evaluate_day(prev_state, d, series, sessions, observations), sessions

    dec = ["2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15", "2026-12-16"]
    nov = ["2026-11-16", "2026-11-17", "2026-11-18", "2026-11-19", "2026-11-20", "2026-11-23"]
    return {
        # (a) the morning of D=2026-12-14: F&G 24 and the extreme-fear signal already used
        "dec14": make(dec, "2026-12-14", MarketState("2026-12-11", Tri.FALSE, 0, Tri.FALSE), 24,
                      "2026-12-14T21:29:00+00:00", 30.709999084472656, "2026-12-14", 4236, "ea1c47eacb6f", h.WEAK),
        # (b) the signal morning of D=2026-11-19: F&G 18, the signal can be given
        "nov19": make(nov, "2026-11-19", MarketState("2026-11-18", Tri.TRUE, 0, Tri.FALSE), 18,
                      "2026-11-19T21:26:00+00:00", 45.29999923706055, "2026-11-19", 4220, "d5c99d9b6fc2", h.WEAK),
        # (c) a morning without the F&G (made up): D=2026-12-15, the trend condition holds on the market side
        "no_fg": make(dec, "2026-12-15", MarketState("2026-12-14", Tri.TRUE, 0, Tri.FALSE), None, None,
                      31.25, "2026-12-15", 4237, "9c1d5e0a7b42", h.TREND_OK),
    }


def facts(root):
    """The values of a few whole mornings that the change of the text must not change (N-02): the report's fields, the
    consumed days, the digest of the history, the names of the outbox files and the claim's kind, date, outcome and code,
    the hash of every history file, the delivery. Never the text itself (nor the hash of it, nor the claim id)."""
    import hashlib
    import json
    for path in (root, os.path.join(root, "tests", "v2_notify"), os.path.join(root, "tests", "v2_daily_run")):
        if path not in sys.path:
            sys.path.insert(0, path)
    import s4b_helpers as H
    D, P, S = H.D, H.P, H.S

    class Run(H.Case):
        def runTest(self):
            pass

        def history_files(self):
            out = {}
            for base, _dirs, names in os.walk(self.hroot):
                for name in names:
                    rel = os.path.relpath(os.path.join(base, name), self.hroot)
                    out[rel.replace(os.sep, "/")] = hashlib.sha256(H.bread(self.hroot, rel)).hexdigest()
            return dict(sorted(out.items()))

        def claims(self):
            claims = {}
            for name in H.names(self.oroot):
                if name.endswith(".claim.json"):
                    c = H.jread(self.oroot, name)
                    claims[name] = [c["kind"], c["d"], c["run_outcome"], c["code"], c["resend_of"]]
            return claims

        def record(self, report):
            inner = report.report
            return {
                "job": [report.run_outcome, report.kind, report.d, report.delivery, report.send_status,
                        report.existing_status, report.code, report.exit_code],
                "report": None if inner is None else [
                    inner.outcome, inner.exit_code, inner.target_d, inner.target_status, inner.code, inner.field, inner.rule,
                    inner.detail, inner.history_digest,
                    [[c.d, c.status, c.gap, list(c.skipped_sessions)] for c in inner.consumed]],
                "outbox": H.names(self.oroot), "claims": self.claims(), "history": self.history_files(),
                "sent": len(self.sender.texts)}

    def scenario(name, build, hours):
        case = Run("runTest")
        case.setUp()
        try:
            now = H.now_at(D[3] if hours is None else D[hours])
            build(case)
            first = None
            try:
                first = case.job(now, **case.extra)
            except ZeroDivisionError:
                first = None
            out = {"first": case.record(first) if first is not None else
                   {"raised": "ZeroDivisionError", "outbox": H.names(case.oroot), "claims": case.claims(),
                    "history": case.history_files(), "sent": len(case.sender.texts)}}
            if first is not None:
                out["second"] = case.record(case.job(H.now_at(D[3] if hours is None else D[hours], 19), **case.extra))
            return out
        finally:
            case.doCleanups()

    def decided(*days):
        def build(case):
            case.extra = {}
            S.decide(case.w, list(days))
        return build

    def trend(case):
        case.extra = {}
        case.w = P.World(0, per_date={D[3]: dict(soxx=110.0, rsi=56.0, shd=1.0, prev_rsi=54.0)})
        for i in (1, 2, 3):
            case.w.ledger.append(P.obs("R%d" % i, D[i], 35.0))

    def stale(case):
        case.extra = {}
        case.w = P.World(0, unconfirmed=(D[4],))
        S.decide(case.w, [1, 2, 3])

    def raising(case):
        S.decide(case.w, [1])
        case.extra = {"series": H.RaisingSeries(ZeroDivisionError("x"))}

    return {"no_signal": scenario("no_signal", decided(1, 2, 3), None), "no_record": scenario("no_record", decided(1, 2), None),
            "trend": scenario("trend", trend, None), "stale": scenario("stale", stale, 4),
            "error": scenario("error", raising, 2), "gap": scenario("gap", decided(1, 3), None)}
