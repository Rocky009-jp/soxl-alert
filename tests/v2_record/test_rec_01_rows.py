"""REC-01 (acceptance 1, 2, 9 in part): the 17 values of one row, from APPLY records in the stored shape.

The records here are written by hand in the shape of v2_persistence.events (synthetic values; a TREND day and a NORMAL day that
the rig's prices do not give are here). The expected texts are the design's tables (section 4, 4.1) written again."""
import unittest
from decimal import Decimal

import rec_helpers as T  # noqa: F401  (keeps the real socket class first, disables the network)
from v2_core.display import bstar
from v2_core.fixture import PRICE_DEF_SOXL_CLOSE
from v2_record import rows as RW


def rule(name, status="NOT_MET", ratio=None):
    return {"name": name, "status": status, "ratio": ratio, "reasons": [], "may_be_unconfirmed": False}


def apply_event(d="2026-12-15", run_class="NO_SIGNAL", rules=None, fg=22.0, observed="2026-12-15T21:29:00Z",
                armed="FALSE", streak=0, row=None, decision=True):
    rs = {n: rule(n) for n in ("EXFEAR", "NORMAL", "TREND")}
    rs.update(rules or {})
    return {
        "kind": "APPLY", "seq": 5, "parent_seq": 4, "parent_hash": "a" * 64, "d": d,
        "confirmed_inputs": {
            "decision": None if not decision else {
                "record_id": "fg-" + d, "observation_status": "observed", "observation_role": "decision",
                "current_fg_value": fg, "observed_at_iso8601": observed, "target_us_session_date": d},
            "row": row or {"date": d, "soxx": 128.4049, "sma": 162.165, "rsi": 41.6949, "shd": -9.4249, "prev_rsi": 42.235},
            "prev_row": None, "prev_session_date": None, "session_context": []},
        "input_hash": "b" * 64, "skipped_sessions": [],
        "transition_result": {"rules": rs, "run_class": run_class, "gap": False, "effective_armed": "FALSE",
                              "effective_streak": 0, "effective_prev_normal_raw": "FALSE", "notes": []},
        "state_after": {"as_of_d": d, "armed": armed, "streak": streak, "prev_normal_raw": "FALSE",
                        "fixed_decision": None, "base": None},
        "event_hash": "c" * 64}


class Example(unittest.TestCase):
    def test_the_design_example_row_of_2026_12_15(self):
        got = RW.row_values(apply_event(), 30.14, RW.NOTICE_SENT)
        self.assertEqual(list(got), list(RW.KEYS))
        self.assertEqual(got, {
            "d": "2026-12-15", "result": "買い合図なし", "rule": "なし", "ratio": "0", "today": "購入の合図なし",
            "fg": "22", "fg_at": "2026-12-16 06:29", "soxx": "128.40", "sma200": "162.17", "rsi": "41.69",
            "rsi_prev": "42.24", "shd": "-9.42", "armed": "消費済み", "streak": "0", "soxl": "30.14", "bstar": "25.11",
            "notice": "送信済み"})

    def test_the_seventeen_keys_in_the_order_of_the_questions(self):
        self.assertEqual(RW.KEYS, ("d", "result", "rule", "ratio", "today", "fg", "fg_at", "soxx", "sma200", "rsi",
                                   "rsi_prev", "shd", "armed", "streak", "soxl", "bstar", "notice"))


class Signals(unittest.TestCase):
    def row(self, run_class, rules, armed="TRUE"):
        return RW.row_values(apply_event(run_class=run_class, rules=rules, armed=armed), 45.30, RW.NOTICE_NONE)

    def test_exfear_condition_met(self):
        got = self.row("CONDITION_MET", {"EXFEAR": rule("EXFEAR", "MET", 100)})
        self.assertEqual((got["result"], got["rule"], got["ratio"], got["today"]),
                         ("買い合図あり", "極端恐怖", "100", "今夜の寄付きで購入する場合、利用可能資金の100%が目安"))

    def test_normal_condition_met(self):
        got = self.row("CONDITION_MET", {"NORMAL": rule("NORMAL", "MET", 25)})
        self.assertEqual((got["result"], got["rule"], got["ratio"], got["today"]),
                         ("買い合図あり", "通常買い", "25", "今夜の寄付きで購入する場合、利用可能資金の25%が目安"))

    def test_trend_condition_met(self):
        got = self.row("CONDITION_MET", {"TREND": rule("TREND", "MET", 25)})
        self.assertEqual((got["result"], got["rule"], got["ratio"], got["today"]),
                         ("買い合図あり", "トレンド参加", "25",
                          "今夜の寄付きで購入する場合、利用可能資金の25%が目安（0株か再参加のときだけ）"))

    def test_reference_unconfirmed(self):
        got = self.row("REFERENCE_UNCONFIRMED", {"EXFEAR": rule("EXFEAR", "UNCONFIRMED", 100)}, armed="UNKNOWN")
        self.assertEqual((got["result"], got["rule"], got["ratio"], got["today"], got["armed"]),
                         ("参考・未確認", "極端恐怖", "100", "前提が未確認。購入は手元で判断（目安100%）", "不明"))

    def test_the_first_rule_in_the_order_exfear_normal_trend(self):
        got = self.row("CONDITION_MET", {"NORMAL": rule("NORMAL", "MET", 25), "TREND": rule("TREND", "MET", 40)})
        self.assertEqual((got["rule"], got["ratio"]), ("通常買い", "25"))
        got = self.row("REFERENCE_UNCONFIRMED", {"NORMAL": rule("NORMAL", "UNCONFIRMED", 25),
                                                  "TREND": rule("TREND", "MET", 40)})
        self.assertEqual((got["rule"], got["ratio"]), ("通常買い", "25"))      # the first UNCONFIRMED, not the MET

    def test_no_signal(self):
        got = self.row("NO_SIGNAL", {})
        self.assertEqual((got["result"], got["rule"], got["ratio"], got["today"]), ("買い合図なし", "なし", "0", "購入の合図なし"))

    def test_the_ratio_is_the_rule_s_own_number(self):
        got = self.row("CONDITION_MET", {"EXFEAR": rule("EXFEAR", "MET", 73)})
        self.assertEqual((got["ratio"], got["today"]), ("73", "今夜の寄付きで購入する場合、利用可能資金の73%が目安"))

    def test_armed_words(self):
        for stored, word in (("TRUE", "できている"), ("FALSE", "消費済み"), ("UNKNOWN", "不明")):
            self.assertEqual(self.row("NO_SIGNAL", {}, armed=stored)["armed"], word)


class Refused(unittest.TestCase):
    def assertRefused(self, event, field=None, close=30.0, notice=RW.NOTICE_NONE):
        with self.assertRaises(RW.RecordError) as caught:
            RW.row_values(event, close, notice)
        self.assertEqual(caught.exception.code, "record_row_invalid")
        if field is not None:
            self.assertEqual(caught.exception.field, field)
        self.assertNotIn("SECRET", str(caught.exception))

    def test_an_unknown_run_class_is_refused(self):
        for run_class in ("WAITING_FG", "DATA_ERROR", "CONFLICT", "SECRET_X", "", None, 3):
            self.assertRefused(apply_event(run_class=run_class), "run_class")

    def test_a_signal_without_its_rule_or_with_a_bad_ratio_is_refused(self):
        self.assertRefused(apply_event(run_class="CONDITION_MET"), "rules")
        self.assertRefused(apply_event(run_class="REFERENCE_UNCONFIRMED", rules={"EXFEAR": rule("EXFEAR", "MET", 100)}),
                           "rules")
        for ratio in (None, 0, 101, 25.0, True, "25"):
            self.assertRefused(apply_event(run_class="CONDITION_MET", rules={"EXFEAR": rule("EXFEAR", "MET", ratio)}),
                               "ratio")

    def test_other_shapes_are_refused(self):
        event = apply_event()
        event["kind"] = "ACK"
        self.assertRefused(event, "kind")
        self.assertRefused(apply_event(d="2026-02-30"), "d")
        self.assertRefused(apply_event(armed="MAYBE"), "armed")
        self.assertRefused(apply_event(streak=-1), "streak")
        self.assertRefused(apply_event(streak=True), "streak")
        self.assertRefused(apply_event(observed="2026-12-15 21:29"), "observed_at")
        self.assertRefused(apply_event(row={"date": "2026-12-14", "soxx": 1.0, "sma": 1.0, "rsi": 1.0, "shd": 1.0,
                                            "prev_rsi": 1.0}), "row")
        self.assertRefused(apply_event(), "soxl", close=0)
        self.assertRefused(apply_event(), "number", close=True)
        self.assertRefused(apply_event(), "notice", notice="SENT")
        event = apply_event()
        del event["state_after"]
        self.assertRefused(event, "state_after")


class Values(unittest.TestCase):
    def test_b_star_is_display_bstar_itself(self):
        for close in (30.14, 30.71, 45.3, 31.25, 0.06, 1234.5678, 100.0):
            got = RW.row_values(apply_event(), close, RW.NOTICE_NONE)
            self.assertEqual(got["bstar"], str(bstar(Decimal(str(close)), PRICE_DEF_SOXL_CLOSE)))
        self.assertEqual(RW.row_values(apply_event(), 30.71, RW.NOTICE_NONE)["bstar"], "25.59")   # the 12-14 notice

    def test_a_missing_value_is_empty_never_zero(self):
        got = RW.row_values(apply_event(decision=False), None, RW.NOTICE_NONE)
        self.assertEqual((got["soxl"], got["bstar"], got["fg"], got["fg_at"]), ("", "", "", ""))
        self.assertEqual(got["streak"], "0")                    # a real 0 stays 0

    def test_display_rounding_is_half_up_and_only_for_display(self):
        self.assertEqual(RW.cents(2.675), "2.68")              # binary 2.67499..., the stored text is 2.675
        self.assertEqual(RW.cents(-9.425), "-9.43")
        self.assertEqual(RW.cents(128.4), "128.40")
        self.assertEqual(RW.cents(None), "")

    def test_the_fg_value_is_whole_and_a_fraction_is_kept(self):
        self.assertEqual(RW.whole(22.0), "22")
        self.assertEqual(RW.whole(29.57), "29.57")             # never 30: the band is not moved by the display
        self.assertEqual(RW.whole(None), "")

    def test_the_fg_time_is_japan_time_to_the_minute(self):
        self.assertEqual(RW.jst_minute("2026-12-15T21:29:00Z"), "2026-12-16 06:29")
        self.assertEqual(RW.jst_minute("2026-11-30T15:00:59.500000Z"), "2026-12-01 00:00")


class NoticeWord(unittest.TestCase):
    def test_the_three_values(self):
        table = (([], "送信なし"), (["NONE"], "送信なし"), (["NOT_SENT"], "送信なし"), (["SENT"], "送信済み"),
                 (["UNKNOWN"], "不明"), (["DAMAGED"], "不明"), (["NOT_SENT", "SENT"], "送信済み"),
                 (["UNKNOWN", "SENT"], "送信済み"), (["NOT_SENT", "UNKNOWN"], "不明"), (["NOT_SENT", "NOT_SENT"], "送信なし"),
                 (["DAMAGED", "NOT_SENT"], "不明"))
        for statuses, word in table:
            self.assertEqual(RW.notice_word(statuses), word, statuses)


class Effective(unittest.TestCase):
    class Check(object):
        def __init__(self, seqs):
            self.effective_seqs = seqs

    def test_only_the_effective_applies_after_the_start(self):
        events = [{"kind": "GENESIS", "d": None}, apply_event("2026-11-05"), apply_event("2026-11-06"),
                  apply_event("2026-11-09"), apply_event("2026-11-08"), {"kind": "RECOVERY_RESTORE"},
                  apply_event("2026-11-09"), apply_event("2026-11-10")]
        events[3]["event_hash"], events[6]["event_hash"] = "1" * 64, "2" * 64
        got = RW.effective_applies(events, self.Check((0, 1, 2, 5, 6, 7)), "2026-11-05")
        self.assertEqual(sorted(got), ["2026-11-06", "2026-11-09", "2026-11-10"])   # 11-08 is only superseded
        self.assertEqual(got["2026-11-09"]["event_hash"], "2" * 64)     # seq 3 is superseded

    def test_a_superseded_apply_after_its_replacement_is_still_left_out(self):
        events = [{"kind": "GENESIS", "d": None}, apply_event("2026-11-09"), apply_event("2026-11-09")]
        events[1]["event_hash"], events[2]["event_hash"] = "1" * 64, "2" * 64
        got = RW.effective_applies(events, self.Check((0, 1)), "2026-11-05")
        self.assertEqual(got["2026-11-09"]["event_hash"], "1" * 64)


if __name__ == "__main__":
    unittest.main()
