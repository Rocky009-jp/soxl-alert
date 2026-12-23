"""SELL-04: whole mornings (run_morning -> the outbox). The sale changes the text only: the history, the outbox keys, the
delivery and the exit code are those of the same morning without it (design D-0, acceptance 2 to 5)."""
import hashlib
import os
import unittest
from decimal import Decimal
from unittest import mock

from sell_helpers import CLOSE, DEF, H, N, P, ROW_BOUNDARY, ROW_MET, ROW_NOT_MET, FakeGit, csv_of

import v2_notify.job as JOB
from v2_daily_run import DONE

D, S = H.D, H.S
NOW_ROW_TIME = "2026-01-05T07:12+09:00"
ASK = "買ったら、次の朝までに新しい平均単価を報告してください。"


def row(price):
    return "a1,avg_cost,%s,fee_included,half_up,,%s" % (price, NOW_ROW_TIME)


def held(now, *rows, **kw):
    files = {} if not rows else {"position.csv": csv_of(*rows, **kw)}
    return P.read_position(FakeGit(files), "c" * 40, now)


class Mornings(H.Case):
    def prepare(self):
        S.decide(self.w, [1, 2, 3])

    def now(self):
        return H.now_at(D[3])

    def facts(self, report):
        history = {}
        for base, _dirs, names in os.walk(self.hroot):
            for name in names:
                rel = os.path.relpath(os.path.join(base, name), self.hroot)
                history[rel] = hashlib.sha256(H.bread(self.hroot, rel)).hexdigest()
        claims = {n: {k: v for k, v in H.jread(self.oroot, n).items() if k in ("kind", "d", "run_outcome", "code")}
                  for n in H.names(self.oroot) if n.endswith(".claim.json")}
        inner = report.report
        return (report.run_outcome, report.kind, report.d, report.delivery, report.send_status, report.existing_status,
                report.code, report.exit_code, H.names(self.oroot), claims, history,
                None if inner is None else (inner.history_digest, inner.target_status, len(inner.consumed)))

    def series(self):
        """The series of the world with a fictitious SOXL close (the stub series has none)."""
        return H.OddSeries(list(self.w.series.rows.values()), Decimal("30.709999084472656"))

    def morning(self, position=None, log=None):
        self.setUp()
        self.prepare()
        report = N.morning_job(self.store(), self.outbox(), self.sender, self.now(), self.series(), self.w.sessions,
                               self.w.ledger, position=position, sell_log=log)
        return report, self.facts(report), self.sender.texts

    def text_with(self, *rows, **kw):
        log = []
        report, facts, texts = self.morning(held(self.now(), *rows, **kw), log)
        self.assertEqual(len(texts), 1)
        return report, facts, texts[0], log

    def test_the_report_carries_the_close_and_its_definition(self):
        report, _facts, _texts = self.morning()
        inner = report.report
        self.assertEqual(inner.outcome, DONE)
        self.assertEqual(inner.soxl_close_definition, DEF)
        self.assertEqual(inner.soxl_close, Decimal("30.709999084472656"))

    def test_no_position_is_the_text_of_before_and_a_morning_with_no_file_adds_only_the_sale_lines(self):
        _report, facts, texts = self.morning()
        before = texts[0]
        log = []
        _report2, facts2, text2, log = self.text_with()
        self.assertEqual(facts2[:8], facts[:8])
        self.assertEqual(facts2[8], facts[8])
        self.assertEqual(facts2[9:], facts[9:])
        added = [t for t in text2.split("\n") if t not in before.split("\n")]
        self.assertEqual(added, ["売りのサイン：平均単価の報告が無いため判定していません", "・売りのサイン（P20）：平均単価の報告がありません"])
        self.assertEqual([t for t in before.split("\n") if t not in text2.split("\n")], [])
        self.assertEqual(log, ["NONE"])

    def test_every_state_leaves_the_state_of_the_morning_alone_and_exit_0(self):
        _report, facts, _texts = self.morning()
        high, low = "15", "60"
        cases = {"MET": (row(high),), "NOT_MET": (row(low),), "MULTIPLE": ("a1,multiple,,,,,%s" % NOW_ROW_TIME,),
                 "FLAT": ("a1,sold_all,,,,2026-01-05,%s" % NOW_ROW_TIME,), "UNREADABLE": ("broken,row",),
                 "NONE": ()}
        for state, rows in cases.items():
            report, got, _text, log = self.text_with(*rows)
            self.assertEqual(log, [state], state)
            self.assertEqual(report.exit_code, 0, state)
            self.assertEqual(got, facts, state)

    def test_bad_files_change_nothing_but_the_sale_line(self):
        _report, facts, texts = self.morning()
        plain = texts[0]
        bad = {"header": (row("25.40"),), "empty price": (row(""),), "zero": (row("0"),), "negative": (row("-1"),),
               "five digits": (row("1.00000"),), "not a number": (row("abc"),), "columns": (row("25.40") + ",x",),
               "kind": ("a1,buy,,,,,%s" % NOW_ROW_TIME,), "basis": (row("25.40").replace("fee_included", "x"),),
               "rounding": (row("25.40").replace("half_up", "x"),), "same id": (row("25.40"), row("25.50")),
               "future": (row("25.40").replace(NOW_ROW_TIME, "2027-01-01T00:00+09:00"),),
               "same time": (row("25.40"), row("25.50").replace("a1", "a2")), "digits": (row("9999999"),)}
        for name, rows in bad.items():
            kw = {"header": "record_id,kind"} if name == "header" else {}
            report, got, text, log = self.text_with(*rows, **kw)
            self.assertEqual(log, ["UNREADABLE"], name)
            self.assertEqual(got, facts, name)
            self.assertEqual(report.exit_code, 0, name)
            self.assertIn("売りのサイン：台帳が読めないため判定していません。チャットで知らせてください", text.split("\n"), name)
            added = [t for t in text.split("\n") if t not in plain.split("\n")]
            self.assertEqual(len(added), 2, name)
            self.assertEqual([t for t in plain.split("\n") if t not in text.split("\n")], [], name)

    def test_an_exception_of_the_judgment_makes_the_sale_not_judged_only(self):
        _report, facts, texts = self.morning()
        plain = texts[0]
        with mock.patch.object(JOB, "judge_sell", side_effect=RuntimeError("secret 25.40")):
            report, got, text, log = self.text_with(row("25.40"))
        self.assertEqual((log, got, report.exit_code), (["NOT_JUDGED"], facts, 0))
        self.assertIn("売りのサイン：今朝は判定していません", text.split("\n"))
        self.assertEqual([t for t in plain.split("\n") if t not in text.split("\n")], [])
        self.assertNotIn("secret", text)

    def test_an_exception_of_the_words_of_the_sale_is_composed_once_again(self):
        _report, facts, texts = self.morning()
        import v2_notify.compose as COMPOSE
        with mock.patch.object(COMPOSE, "_sell_top", side_effect=RuntimeError("x")):
            report, got, text, log = self.text_with(row("15"))
        self.assertEqual((log, got, report.exit_code), (["NOT_JUDGED"], facts, 0))
        self.assertIn("売りのサイン：今朝は判定していません", text.split("\n"))
        with mock.patch.object(COMPOSE, "_with_sell", side_effect=RuntimeError("x")):
            report, got, text, log = self.text_with(row("15"))
        self.assertEqual((log, got, report.exit_code), (["NOT_JUDGED"], facts, 0))
        self.assertEqual(text, texts[0])                      # the last way out: the notice without any sale part

    def test_a_halt_and_an_error_say_that_no_sale_was_judged(self):
        self.w = H.P.World(0, unconfirmed=(D[3],))
        S.decide(self.w, [1, 2])
        log = []
        report = N.morning_job(self.store(), self.outbox(), self.sender, self.now(), self.series(), self.w.sessions,
                               self.w.ledger, position=held(self.now(), row("15")), sell_log=log)
        self.assertEqual((report.kind, log), ("halt", ["NOT_JUDGED"]))
        self.assertEqual(self.sender.texts[-1].split("\n")[-1], "・売りのサイン：今朝は判定していません")
        self.setUp()
        self.prepare()
        log = []
        with self.assertRaises(ZeroDivisionError):
            N.morning_job(self.store(), self.outbox(), self.sender, self.now(), H.RaisingSeries(ZeroDivisionError("x")),
                          self.w.sessions, self.w.ledger, position=held(self.now(), row("15")), sell_log=log)
        self.assertEqual(self.sender.texts[-1].split("\n")[-1], "・売りのサイン：今朝は判定していません")
        self.assertEqual(log, ["NOT_JUDGED"])


if __name__ == "__main__":
    unittest.main()
