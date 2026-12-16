"""REC-04 (acceptance 1, 3, 7, 8, 9, 11): python -m v2_record over the rig's remote (a copy per test), with a fake opener.

The rig's history, market.json and outbox are made by the real v2_run (init, seven live mornings, one resend). Expected
values are read from the copy with git and json directly, and from the design's tables written again."""
import json
import unittest
from decimal import Decimal
from unittest import mock

import rec_helpers as T
from v2_core.display import bstar
from v2_core.fixture import PRICE_DEF_SOXL_CLOSE
from v2_git_store import git as G

E, M = T.E, T.M
OTHER_REFS = ("v2-state", "v2-outbox", "v2-market", "v2-ledger")
EXPECTED = {   # D: (result, rule, ratio, notice) from the rig's plan (design 4, 4.1, 4.3)
    "2026-07-21": ("参考・未確認", "極端恐怖", "100", "送信済み"),
    "2026-07-22": ("買い合図なし", "なし", "0", "送信なし"),          # NOT_SENT
    "2026-07-23": ("買い合図なし", "なし", "0", "不明"),              # UNKNOWN (the post timed out)
    "2026-07-24": ("買い合図なし", "なし", "0", "送信済み"),          # NOT_SENT, then a resend that is SENT
    "2026-07-27": ("買い合図あり", "極端恐怖", "100", "送信済み"),
    "2026-07-28": ("買い合図なし", "なし", "0", "送信済み"),
    "2026-07-29": ("買い合図なし", "なし", "0", "送信済み"),
}


class Base(T.WorldCase, unittest.TestCase):
    def setUp(self):
        self.c = self.copy()
        self.before = self.c.heads()

    def assertOthersUntouched(self):
        after = self.c.heads()
        for ref in OTHER_REFS:
            self.assertEqual(after[ref], self.before[ref], ref)


class FirstRun(Base):
    def test_every_effective_apply_is_sent_oldest_first_with_its_values(self):
        result = self.c.run()
        self.assertEqual(result.code, 0, result.text)
        kv = result.kv
        self.assertEqual((kv["record.pending"], kv["record.sent"], kv["record.sent_through"], kv["record.failed"],
                          kv["record.stopped_by"], kv["record.changed"]), ("7", "7", "2026-07-29", "-", "-", "0"))
        self.assertEqual([r["url"] for r in result.form.requests], [T.FORM_URL] * 7)
        rows = result.form.rows()
        self.assertEqual([r["d"] for r in rows], list(T.DAYS))
        market = json.loads(self.c.blob("v2-market", "market.json").decode("ascii"))["symbols"]["SOXL"]
        closes = dict(zip(market["dates"], market["close"]))
        applies = self.applies(self.c)
        for row in rows:
            d = row["d"]
            self.assertEqual(list(row), list(T.RW.KEYS))
            self.assertEqual((row["result"], row["rule"], row["ratio"], row["notice"]), EXPECTED[d], d)
            fg = dict(T.PLAN_FG)[d]
            self.assertEqual(row["fg"], str(fg))
            self.assertEqual(row["fg_at"], T.D.next_day(d) + " 07:05")             # the rig's ledger: 07:05 JST next day
            self.assertEqual(row["soxl"], str(Decimal(str(closes[d])).quantize(Decimal("0.01"))))
            self.assertEqual(row["bstar"], str(bstar(Decimal(str(closes[d])), PRICE_DEF_SOXL_CLOSE)))
            stored = applies[d]
            self.assertEqual(row["streak"], str(stored["state_after"]["streak"]))
            self.assertEqual(row["armed"], {"TRUE": "できている", "FALSE": "消費済み", "UNKNOWN": "不明"}[
                stored["state_after"]["armed"]])
            self.assertEqual(row["soxx"], "%.2f" % stored["confirmed_inputs"]["row"]["soxx"])
            for value in row.values():
                self.assertNotEqual(value.strip(), "", (d, row))                     # every column has a value here
        self.assertEqual(result.mono.sleeps, [1] * 6)                              # one second between two rows
        self.assertOthersUntouched()

    def test_one_mark_per_row_by_one_commit_and_one_push_each(self):
        result = self.c.run()
        marks = self.c.marks()
        applies = self.applies(self.c)
        self.assertEqual(sorted(marks), list(T.DAYS))
        for d, mark in marks.items():
            self.assertEqual(set(mark), {"d", "event_hash", "sent_at", "code_version"})
            self.assertEqual((mark["d"], mark["event_hash"], mark["code_version"]), (d, applies[d]["event_hash"], T.CODE))
            self.assertRegex(mark["sent_at"], r"^2026-07-29T22:4[0-9]:[0-9]{2}Z$")
        subjects = [s.split("\0")[0] for s in self.c.subjects(M.REF)]
        self.assertEqual(subjects, ["v2 record " + d for d in reversed(T.DAYS)])     # newest first: one commit per row
        first = T.tgit(self.c.path, "rev-list", "--max-parents=0", "refs/heads/" + M.REF)
        self.assertEqual(len(T.C.text(first).split()), 1)
        self.assertEqual(result.code, 0)

    def test_the_second_run_sends_nothing_and_reads_neither_market_nor_outbox(self):
        self.assertEqual(self.c.run().code, 0)
        self.c.plant("v2-market", {"market.json": b"not json"})          # would stop a run that read it
        self.c.plant("v2-outbox", {"x": b"y"})
        again = self.c.run()
        self.assertEqual(again.code, 0, again.text)
        self.assertEqual((again.kv["record.pending"], again.kv["record.sent"], again.kv["record.stopped_by"]), ("0", "0", "-"))
        self.assertEqual(again.form.requests, [])                         # no connection to the form at all
        self.assertEqual(len(self.c.marks()), 7)

    def test_the_start_boundary_moves_the_first_row(self):
        result = self.c.run(extra=("--start-after", "2026-07-24"))
        self.assertEqual([r["d"] for r in result.form.rows()], ["2026-07-27", "2026-07-28", "2026-07-29"])


class Limits(Base):
    def test_at_most_max_rows_per_run(self):
        with mock.patch.object(E, "MAX_ROWS", 3):
            first, second, third = self.c.run(), self.c.run(), self.c.run()
        self.assertEqual([r.code for r in (first, second, third)], [0, 0, 0])
        self.assertEqual([[x["d"] for x in r.form.rows()] for r in (first, second, third)],
                         [list(T.DAYS[:3]), list(T.DAYS[3:6]), list(T.DAYS[6:])])
        self.assertEqual([r.kv["record.stopped_by"] for r in (first, second, third)], ["limit", "limit", "-"])
        self.assertEqual([r.kv["record.pending"] for r in (first, second, third)], ["7", "4", "1"])

    def test_the_time_budget_stops_new_posts_and_every_sent_row_has_its_mark(self):
        mono = T.Mono()
        form = T.FakeForm(mono, cost=40)               # each post takes 40 seconds on the fake clock
        result = self.c.run(form=form, mono=mono)
        self.assertEqual(result.code, 0, result.text)
        self.assertEqual((result.kv["record.sent"], result.kv["record.stopped_by"], result.kv["record.failed"]),
                         ("3", "budget", "-"))
        self.assertEqual(len(form.requests), 3)
        self.assertEqual(sorted(self.c.marks()), list(T.DAYS[:3]))     # sent = marked: nothing is left without its mark
        nxt = self.c.run()
        self.assertEqual([x["d"] for x in nxt.form.rows()], list(T.DAYS[3:]))

    def test_the_budget_is_checked_before_the_first_post_too(self):
        class Late(T.Mono):
            def __call__(self):
                self.calls = getattr(self, "calls", 0) + 1
                return self.t + (0 if self.calls == 1 else 95)
        result = self.c.run(mono=Late())
        self.assertEqual((result.code, result.kv["record.sent"], result.kv["record.stopped_by"]), (0, "0", "budget"))
        self.assertEqual(result.form.requests, [])

    def test_the_constants_of_the_design(self):
        self.assertEqual((E.BUDGET, E.MAX_ROWS, E.PAUSE, E.GIT_TIMEOUT, T.F.POST_TIMEOUT, E.START_AFTER),
                         (90, 40, 1, 20, 15, "2026-11-05"))


class Failures(Base):
    def test_a_failed_post_stops_the_run_and_the_rest_waits(self):
        form = T.FakeForm()
        form.behaviours = ["200", "e500"]
        result = self.c.run(form=form)
        self.assertEqual(result.code, 1)
        self.assertEqual((result.kv["record.sent"], result.kv["record.failed"], result.kv["record.stopped_by"]),
                         ("1", "http_500", "post"))
        self.assertEqual(len(form.requests), 2)
        self.assertEqual(sorted(self.c.marks()), [T.DAYS[0]])
        nxt = self.c.run()
        self.assertEqual([x["d"] for x in nxt.form.rows()], list(T.DAYS[1:]))

    def test_every_post_failure_is_a_stop_before_the_mark(self):
        for behaviour, word in (("302", "redirect"), ("e302", "redirect"), ("200_elsewhere", "redirect"),
                                ("e404", "http_404"), ("timeout", "timeout"), ("refused", "url_error"), ("other", "other")):
            c = self.copy()
            form = T.FakeForm()
            form.behaviours = [behaviour]
            result = c.run(form=form)
            self.assertEqual((result.code, result.kv["record.failed"], result.kv["record.sent"]), (1, word, "0"), behaviour)
            self.assertEqual(c.marks(), {}, behaviour)
            self.assertNotIn(M.REF, c.heads())

    def test_a_rejected_push_stops_and_the_next_run_sends_that_day_again(self):
        self.c.hook("pre-receive", 'while read old new ref; do [ "$ref" = "refs/heads/v2-record" ] && exit 1; done; exit 0')
        result = self.c.run()
        self.assertEqual((result.code, result.kv["record.failed"], result.kv["record.stopped_by"], result.kv["record.sent"]),
                         (1, "push_rejected", "push", "0"))
        self.assertEqual(len(result.form.requests), 1)                  # posted once, then stopped
        self.c.hook("pre-receive", "exit 0")
        nxt = self.c.run()
        self.assertEqual(nxt.code, 0)
        self.assertEqual([x["d"] for x in nxt.form.rows()], list(T.DAYS))  # D=07-21 a second time: two rows are allowed

    def test_an_uncertain_push_stops(self):
        real = G.Git.push
        state = {"n": 0}

        def push(self, commit, ref):
            state["n"] += 1
            return "UNCERTAIN" if state["n"] == 2 else real(self, commit, ref)
        with mock.patch.object(G.Git, "push", push):
            result = self.c.run()
        self.assertEqual((result.code, result.kv["record.failed"], result.kv["record.sent"]), (1, "push_uncertain", "1"))
        self.assertEqual(len(result.form.requests), 2)

    def failing_fetch(self, ref):
        real = G.Git.fetch

        def fetch(git, name):
            if name == ref:
                raise G.GitError(G.FAILED, "fetch")
            return real(git, name)
        return mock.patch.object(G.Git, "fetch", fetch)

    def test_a_failed_read_of_any_ref_sends_nothing(self):
        for ref, by, word in (("v2-state", "history", "record_history_unreadable"),
                              (M.REF, "marks", "record_marks_unreadable"),
                              ("v2-market", "market", "record_market_unreadable"),
                              ("v2-outbox", "outbox", "record_outbox_unreadable")):
            with self.failing_fetch(ref):
                result = self.c.run()
            self.assertEqual((result.code, result.kv["record.stopped_by"], result.kv["record.failed"]), (1, by, word), ref)
            self.assertEqual(result.form.requests, [], ref)
            self.assertNotIn(M.REF, self.c.heads())

    def test_a_missing_or_invalid_history_sends_nothing(self):
        self.c.plant("v2-state", {"history.json": b'{"schema_version": 2}'})
        result = self.c.run()
        self.assertEqual((result.code, result.kv["record.failed"]), (1, "record_history_invalid"))
        good = self.copy()
        events = good.history()
        events["events"][3]["state_after"]["streak"] = 99           # the event hash no longer matches
        good.plant("v2-state", {"history.json": json.dumps(events).encode("utf-8")})
        result = good.run()
        self.assertEqual((result.code, result.kv["record.failed"], result.form.requests), (1, "record_history_invalid", []))
        T.tgit(good.path, "update-ref", "-d", "refs/heads/v2-state")
        result = good.run()
        self.assertEqual((result.code, result.kv["record.failed"], result.form.requests), (1, "record_history_missing", []))

    def test_an_invalid_market_or_mark_file_sends_nothing(self):
        self.c.plant("v2-market", {"market.json": b"{}"})
        result = self.c.run()
        self.assertEqual((result.code, result.kv["record.failed"], result.form.requests), (1, "record_market_invalid", []))
        other = self.copy()
        other.plant(M.REF, {"README": b"x"}, parent=None)
        result = other.run()
        self.assertEqual((result.code, result.kv["record.failed"], result.form.requests), (1, "record_marks_invalid", []))
        for bad in (b"{}", b'{"d":"2026-07-21"}', b"\xff"):
            other.plant(M.REF, {"2026-07-21.json": bad}, parent=None)
            result = other.run()
            self.assertEqual((result.code, result.kv["record.failed"]), (1, "record_marks_invalid"), bad)

    def test_a_config_problem_stops_before_the_first_post(self):
        for text, field in ((None, "missing"), ("", "missing"), (T.PREFILL.replace("https", "http"), "scheme"),
                            (T.prefill(order=list(T.RW.KEYS)[1:]), "key_missing")):
            result = self.c.run(prefill_text=text)
            self.assertEqual((result.code, result.kv["record.failed"], result.kv["record.stopped_by"]),
                             (1, "record_config_invalid", "config"), field)
            self.assertEqual(result.form.requests, [])
        self.assertNotIn(M.REF, self.c.heads())

    def test_an_unknown_run_class_stops_at_that_day(self):
        real = T.RW.signal_of

        def signal_of(transition):
            if transition["run_class"] == "CONDITION_MET":
                transition = dict(transition, run_class="WAITING_FG")
            return real(transition)
        with mock.patch.object(T.RW, "signal_of", signal_of):
            result = self.c.run()
        self.assertEqual((result.code, result.kv["record.failed"], result.kv["record.stopped_by"], result.kv["record.sent"]),
                         (1, "record_row_invalid", "row", "4"))               # 07-27 is the EXFEAR day
        self.assertEqual(sorted(self.c.marks()), list(T.DAYS[:4]))


class Changed(Base):
    def test_a_marked_day_whose_apply_changed_is_counted_and_not_sent(self):
        self.assertEqual(self.c.run().code, 0)
        files = {n: self.c.blob(M.REF, n) for n in self.c.names(M.REF)}
        mark = json.loads(files["2026-07-23.json"].decode("ascii"))
        mark["event_hash"] = "f" * 64
        files["2026-07-23.json"] = M.mark_bytes(mark["d"], mark["event_hash"], mark["sent_at"], mark["code_version"])
        files["2026-07-30.json"] = M.mark_bytes("2026-07-30", "e" * 64, mark["sent_at"], mark["code_version"])
        self.c.plant(M.REF, files)
        result = self.c.run()
        self.assertEqual((result.code, result.kv["record.changed"], result.kv["record.pending"], result.kv["record.sent"]),
                         (0, "2", "0", "0"))
        self.assertEqual(result.form.requests, [])


class Notice(Base):
    def test_a_damaged_or_missing_outbox_key(self):
        files = {n: self.c.blob("v2-outbox", n) for n in self.c.names("v2-outbox")}
        files["2026-07-28-morning.claim.json"] = b"{not json"
        del files["2026-07-29-morning.claim.json"]
        del files["2026-07-29-morning.result.json"]
        self.c.plant("v2-outbox", files)
        rows = {r["d"]: r for r in self.c.run().form.rows()}
        self.assertEqual((rows["2026-07-28"]["notice"], rows["2026-07-29"]["notice"]), ("不明", "送信なし"))
        self.assertEqual(rows["2026-07-27"]["notice"], "送信済み")

    def test_an_outbox_ref_that_is_missing_or_not_plain_files_sends_nothing(self):
        T.tgit(self.c.path, "update-ref", "-d", "refs/heads/v2-outbox")
        result = self.c.run()
        self.assertEqual((result.code, result.kv["record.failed"], result.form.requests), (1, "record_outbox_missing", []))
        other = self.copy()
        other.plant("v2-outbox", {"bad name": b"x"})
        result = other.run()
        self.assertEqual((result.code, result.kv["record.failed"], result.form.requests), (1, "record_outbox_unreadable", []))


class Dry(Base):
    def test_a_dry_run_reads_the_dry_refs_and_sends_and_writes_nothing(self):
        for live, dry in (("v2-state", "v2-dry-state"), ("v2-market", "v2-dry-market"), ("v2-outbox", "v2-dry-outbox")):
            self.c.copy_ref(live, dry)
        before = self.c.heads()

        class Env(dict):
            asked = []

            def get(self, key, default=None):
                Env.asked.append(key)
                return dict.get(self, key, default)
        result = self.c.run(mode="dry", env=Env({E.SECRET_NAME: T.PREFILL}), prefill_text=None)
        self.assertEqual(result.code, 0, result.text)
        self.assertEqual((result.kv["record.pending"], result.kv["record.rows_checked"], result.kv["record.sent"]),
                         ("7", "7", "0"))
        self.assertEqual(result.form.requests, [])
        self.assertEqual(self.c.heads(), before)
        self.assertNotIn(M.REF, self.c.heads())
        self.assertNotIn("v2-dry-record", self.c.heads())
        local = T.C.text(T.tgit(self.c.dir, "for-each-ref", "--format=%(refname)"))
        self.assertNotIn("v2-record", local)                        # the marks were not even read
        self.assertNotIn("v2remote/v2-state", local)                # the live refs were not read

    def test_a_dry_run_does_not_read_the_secret(self):
        for live, dry in (("v2-state", "v2-dry-state"), ("v2-market", "v2-dry-market"), ("v2-outbox", "v2-dry-outbox")):
            self.c.copy_ref(live, dry)
        seen = []

        class Env(dict):
            def get(self, key, default=None):
                seen.append(key)
                return dict.get(self, key, default)
        self.c.run(mode="dry", env=None, prefill_text=None)
        lines = []
        code = E.main(["--mode", "dry", "--workdir", self.c.dir, "--start-after", T.START],
                      env=Env({E.SECRET_NAME: T.PREFILL}), out=lines.append, now_fn=T.Clock(T.NOW),
                      monotonic=T.Mono(), sleep=lambda n: None, open_fn=T.FakeForm())
        self.assertEqual(code, 0)
        self.assertNotIn(E.SECRET_NAME, seen)


class Arguments(unittest.TestCase):
    def test_a_wrong_argument_is_refused_before_anything_is_read(self):
        for argv, bad in (([], "mode"), (["--mode", "both", "--workdir", "/x"], "mode"), (["--mode", "live"], "workdir"),
                          (["--mode", "live", "--workdir", "/x", "--start-after", "2026-13-01"], "start_after"),
                          (["--mode", "live", "--workdir", "/x", "--other", "1"], "arguments")):
            lines = []
            form = T.FakeForm()
            code = E.main(argv, env={}, out=lines.append, now_fn=T.Clock(T.NOW), monotonic=T.Mono(), sleep=lambda n: None,
                          open_fn=form)
            self.assertEqual(code, 2, argv)
            self.assertIn("- refused: arguments_invalid (%s)" % bad, lines[0])
            self.assertEqual(form.requests, [])

    def test_a_workdir_that_is_not_a_repository_is_a_failure_with_its_type_name_only(self):
        lines = []
        code = E.main(["--mode", "live", "--workdir", "/nonexistent/" + T.MARK], env={E.SECRET_NAME: T.PREFILL},
                      out=lines.append, now_fn=T.Clock(T.NOW), monotonic=T.Mono(), sleep=lambda n: None,
                      open_fn=T.FakeForm())
        self.assertEqual(code, 1)
        self.assertIn("- failed: GitError（git_args_invalid）", lines[0])
        self.assertEqual(T.leaks(lines[0]), [])


if __name__ == "__main__":
    unittest.main()
