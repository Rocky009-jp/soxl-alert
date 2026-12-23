"""SELL-02: the P20 price condition (design 4.2 / 4.3, acceptance 6). Fictitious prices; the expected thresholds are
written here as exact decimals."""
import decimal
import unittest
from decimal import Decimal

from sell_helpers import CLOSE, DEF, P, position


def state(price, close, basis="fee_unknown", rounding="unknown"):
    row = "r1,avg_cost,%s,%s,%s,,2026-12-14T07:12+09:00" % (price, basis, rounding)
    return P.judge_sell("2026-12-14", close, DEF, position(row))


D = Decimal
# (cost_basis, rounding): (the MET threshold 1.2 x b_hi x f, the NOT_MET threshold 1.2 x b_lo) for the price 25.40
COMBOS = {("fee_included", "half_up"): (D("30.486"), D("30.474")),
          ("fee_included", "unknown"): (D("30.492"), D("30.468")),
          ("fee_unknown", "half_up"): (D("30.6369057"), D("30.474")),
          ("fee_unknown", "unknown"): (D("30.6429354"), D("30.468"))}
STEP = D("0.0000000001")


class Thresholds(unittest.TestCase):
    def test_the_four_combinations_at_the_exact_point_and_next_to_it(self):
        for (basis, rounding), (met, low) in COMBOS.items():
            names = (basis, rounding)
            self.assertEqual(state("25.40", met, basis, rounding).state, P.MET, names)
            self.assertEqual(state("25.40", met - STEP, basis, rounding).state, P.BOUNDARY, names)
            self.assertEqual(state("25.40", low, basis, rounding).state, P.BOUNDARY, names)
            self.assertEqual(state("25.40", low - STEP, basis, rounding).state, P.NOT_MET, names)

    def test_the_width_is_the_unit_of_the_last_reported_digit(self):
        # 25.4: unit 0.1; 25: unit 1; 25.4000: unit 0.0001 (fee included, rounding unknown)
        for price, high, low in (("25.4", "25.5", "25.3"), ("25", "26", "24"), ("25.4000", "25.4001", "25.3999")):
            self.assertEqual(state(price, D(high) * D("1.2"), "fee_included").state, P.MET, price)
            self.assertEqual(state(price, D(high) * D("1.2") - STEP, "fee_included").state, P.BOUNDARY, price)
            self.assertEqual(state(price, D(low) * D("1.2"), "fee_included").state, P.BOUNDARY, price)
            self.assertEqual(state(price, D(low) * D("1.2") - STEP, "fee_included").state, P.NOT_MET, price)

    def test_the_counter_example_of_the_review(self):
        # true price 25.5999 shown as 25.59 (cut, not rounded): must not be MET
        self.assertEqual(state("25.59", D("30.714"), "fee_included", "unknown").state, P.BOUNDARY)
        self.assertEqual(state("25.59", D("30.714"), "fee_included", "half_up").state, P.MET)

    def test_the_examples_of_the_design_with_a_close_of_the_market_file(self):
        for price, expected, ratio in (("25.40", P.MET, "1.209"), ("25.59", P.BOUNDARY, "1.200"),
                                       ("40.00", P.NOT_MET, "0.767")):
            got = state(price, D("30.709999084472656"))
            self.assertEqual((got.state, got.ratio, got.close), (expected, ratio, "30.71"), price)
        self.assertEqual(state("40.00", CLOSE).target, "48.00")
        self.assertEqual(state("25.59", CLOSE).target, "30.71")        # 30.708 raised to the cent

    def test_the_ratio_is_cut_off_and_a_day_short_of_20_never_shows_1_200(self):
        got = state("25.00", D("29.9999999"), "fee_included", "half_up")
        self.assertEqual((got.state, got.ratio), (P.BOUNDARY, "1.199"))
        got = state("25.00", D("29.99"), "fee_included", "half_up")
        self.assertEqual((got.state, got.ratio), (P.NOT_MET, "1.199"))

    def test_a_float_of_the_stub_series_is_read_as_its_text(self):
        self.assertEqual(state("25.40", 30.709999084472656).state, P.MET)

    def test_the_precision_of_the_callers_context_changes_nothing(self):
        with decimal.localcontext() as context:
            context.prec = 3
            got = state("25.40", D("30.6429354"))
            below = state("25.40", D("30.6429353999"))
        self.assertEqual((got.state, below.state), (P.MET, P.BOUNDARY))

    def test_a_close_that_is_missing_or_of_another_definition_is_not_judged(self):
        held = position("r1,avg_cost,25.40,fee_unknown,unknown,,2026-12-14T07:12+09:00")
        for close, definition in ((None, DEF), (D("30"), "adj_close"), (D("30"), None), (D("0"), DEF), (D("-1"), DEF),
                                  (D("NaN"), DEF), (D("Infinity"), DEF), (True, DEF), ("30", DEF)):
            got = P.judge_sell("2026-12-14", close, definition, held)
            self.assertEqual(got.state, P.NOT_JUDGED, (close, definition))
        self.assertEqual(P.judge_sell(None, D("30"), DEF, held).state, P.NOT_JUDGED)

    def test_digits_that_do_not_fit_are_unreadable(self):
        # the close over the price: below 0.02 or above 50 (the two ends are still judged)
        self.assertEqual(state("100", D("2")).state, P.NOT_MET)
        self.assertEqual((state("100", D("1.99")).state, state("100", D("1.99")).reason), (P.UNREADABLE, "scale"))
        self.assertEqual(state("1", D("50")).state, P.MET)
        self.assertEqual((state("1", D("50.01")).state, state("1", D("50.01")).reason), (P.UNREADABLE, "scale"))
        self.assertIsNone(state("1", D("50.01")).price)

    def test_the_other_states_pass_through_without_a_close(self):
        self.assertEqual(P.judge_sell("d", None, None, position("r,multiple,,,,,2026-12-14T07:00+09:00")).state, P.MULTIPLE)
        self.assertEqual(P.judge_sell("d", None, None, position()).state, P.NONE)
        with self.assertRaises(TypeError):
            P.judge_sell("2026-12-14", CLOSE, DEF, None)

    def test_the_repr_never_shows_the_price(self):
        held = position("r1,avg_cost,25.4013,fee_unknown,unknown,,2026-12-14T07:12+09:00")
        for value in (held, P.judge_sell("2026-12-14", CLOSE, DEF, held)):
            self.assertNotIn("25.4013", repr(value))


if __name__ == "__main__":
    unittest.main()
