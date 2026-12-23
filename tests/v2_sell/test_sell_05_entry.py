"""SELL-05: the entry of the morning run (design 6, 9-1): position.csv is read at the commit of the F&G ledger, the live
record holds words and ids only (never a price), a bad file changes neither the exit code nor the delivery. A bare remote and
the fake network of the S4-E tests; the prices are made from the research data."""
import os
import sys
import unittest
from decimal import Decimal
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for _p in (ROOT, os.path.join(ROOT, "tests", "v2_run")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import s4e_helpers as H  # noqa: E402  (existing helper; it also disables sockets)
from v2_core.fixture import load_research_fixture  # noqa: E402

D = H.D
DAY = "2026-07-21"
HEADER = "record_id,kind,avg_cost_usd,cost_basis,rounding,sold_us_session_date,observed_at_iso8601\n"


def close_of(day):
    series, _fg = load_research_fixture(D.DATA_DIR, through=day)
    return series.soxl_close(day)


def price_for(day, factor):
    """A distinctive fictitious price with four decimals: the close of the research data divided by `factor`."""
    return str((close_of(day) / Decimal(factor)).quantize(Decimal("0.0001")))


class Morning(H.D.Case):
    def start(self, mode):
        work, net = H.Work(self), H.Net(DAY)
        self.assertEqual(work.init(net, mode).code, 0)
        return work, net

    def morning(self, work, net, mode, position):
        work.sync_ledger(H.START, DAY)
        files = {"observations.csv": work.ledger.encode("utf-8")}
        if position is not None:
            files["position.csv"] = position.encode("utf-8")
        work.remote.plant("v2-ledger", files)
        return work.morning(net, mode, DAY, sync=False)

    def row(self, price):
        return HEADER + "pos-20260720T0712,avg_cost,%s,fee_included,half_up,,2026-07-20T07:12+09:00\n" % price

    def test_a_live_morning_says_the_sale_and_its_record_holds_no_price(self):
        price = price_for(DAY, "2")
        work, net = self.start("live")
        result = self.morning(work, net, "live", self.row(price))
        self.assertEqual((result.code, result.kv["delivery"], result.kv["position.state"], result.kv["position.record_id"],
                          result.kv["sell.status"]), (0, "SENT", "HOLD", "pos-20260720T0712", "MET"))
        sent = "\n".join(p["content"] for p in net.posts())
        self.assertIn("P20の利確条件に到達（売りのサイン）", sent)
        self.assertIn(price, sent)
        self.assertNotIn(price, result.text)
        self.assertNotIn(price, result.summary)

    def test_a_dry_morning_shows_the_text_and_a_bad_file_keeps_the_morning(self):
        work, net = self.start("dry")
        result = self.morning(work, net, "dry", HEADER + "a,b\n")
        self.assertEqual((result.code, result.kv["delivery"], result.kv["position.state"], result.kv["sell.status"]),
                         (0, "SENT", "UNREADABLE", "UNREADABLE"))
        self.assertIn("売りのサイン：台帳が読めないため判定していません", result.block())

    def test_no_file_is_none_and_the_morning_is_as_before(self):
        work, net = self.start("dry")
        result = self.morning(work, net, "dry", None)
        self.assertEqual((result.code, result.kv["position.state"], result.kv["position.record_id"],
                          result.kv["sell.status"]), (0, "NONE", "-", "NONE"))
        self.assertIn("売りのサイン：平均単価の報告が無いため判定していません", result.block())

    def test_an_error_text_of_the_reading_never_reaches_the_record(self):
        import v2_position.ledger as LEDGER
        work, net = self.start("live")
        with mock.patch.object(LEDGER, "_parse", side_effect=RuntimeError("25.4013 secret")):
            result = self.morning(work, net, "live", self.row("25.4013"))
        self.assertEqual((result.code, result.kv["position.state"], result.kv["sell.status"]), (0, "NOT_JUDGED", "NOT_JUDGED"))
        self.assertNotIn("25.4013", result.text + result.summary + "".join(p["content"] for p in net.posts()))

    def test_a_morning_without_the_ledger_has_no_position_and_no_judged_sale(self):
        work, net = self.start("dry")
        work.remote.plant("v2-ledger", {"other.txt": b"x"})
        result = work.morning(net, "dry", DAY, sync=False)
        self.assertEqual((result.code, result.kv["run_outcome"]), (0, "STOPPED"))     # the halt notice went out, as before
        self.assertNotIn("position.state", result.kv)
        self.assertEqual(result.kv["sell.status"], "NOT_JUDGED")
        self.assertIn("・売りのサイン：今朝は判定していません", result.block())


if __name__ == "__main__":
    unittest.main()
