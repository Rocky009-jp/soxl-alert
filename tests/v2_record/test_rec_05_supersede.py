"""REC-05 (acceptance 3, N-03): only the effective APPLY records of a validated history make rows; a superseded APPLY (the old
one of a RECOVERY_RESTORE's REAPPLY) never does.

The history is example R1 of the v2_history tests' builder (synthetic sessions and F&G; seqs 4 and 6 are superseded and
re-applied as 8 and 10), planted on a bare remote with a synthetic market.json and an outbox that holds only its marker."""
import json
import os
import shutil
import tempfile
import unittest

import rec_helpers as T
import h_helpers as HH  # noqa: E402
import v2_history as V
from v2_inputs.market import PREHISTORY_START, SYMBOLS, snapshot_bytes

M = T.M


class Superseded(unittest.TestCase):
    def setUp(self):
        self.builder = HH.example_r1()
        self.check = self.builder.check()
        bare = tempfile.mkdtemp(prefix=T.MARK + "rec5_")
        self.addCleanup(shutil.rmtree, bare, True)
        T.tgit(bare, "init", "-q", "--bare")
        self.c = T.Copy(self, bare)
        events = self.builder.events
        days = sorted({e["d"] for e in events if e["kind"] == "APPLY"})
        rows = {s: {PREHISTORY_START: (10.0, 10.0)} for s in SYMBOLS}
        for i, d in enumerate(days):
            rows["SOXL"][d] = (30.0 + i, 30.0 + i)
        self.closes = {d: 30.0 + i for i, d in enumerate(days)}
        self.c.plant("v2-state", {"history.json": V.encode_history(self.builder.history()).encode("utf-8")}, parent=None)
        self.c.plant("v2-market", {"market.json": snapshot_bytes(days[-1], rows)}, parent=None)
        self.c.plant("v2-outbox", {"v2-outbox-init": b"v2-outbox\n"}, parent=None)
        self.start = events[0]["start_after"]

    def test_the_example_has_superseded_applies(self):
        events = self.builder.events
        superseded = [s for s in self.check.superseded_seqs if events[s]["kind"] == "APPLY"]
        self.assertEqual(superseded, [4, 6])
        self.assertEqual((events[4]["d"], events[8]["d"]), (events[8]["d"], events[4]["d"]))
        self.assertNotEqual(events[4]["event_hash"], events[8]["event_hash"])

    def test_rows_and_marks_come_from_the_effective_chain_only(self):
        result = self.c.run(extra=("--start-after", self.start))
        self.assertEqual(result.code, 0, result.text)
        events = self.builder.events
        effective = {events[s]["d"]: events[s] for s in self.check.effective_seqs if events[s]["kind"] == "APPLY"}
        rows = result.form.rows()
        self.assertEqual([r["d"] for r in rows], sorted(effective))
        self.assertEqual(len(rows), 4)
        marks = self.c.marks()
        self.assertEqual({d: m["event_hash"] for d, m in marks.items()}, {d: e["event_hash"] for d, e in effective.items()})
        old = {events[4]["event_hash"], events[6]["event_hash"]}
        self.assertFalse(old & {m["event_hash"] for m in marks.values()})
        for row in rows:
            event = effective[row["d"]]
            self.assertEqual(row["fg"], T.RW.whole(event["confirmed_inputs"]["decision"]["current_fg_value"]))
            self.assertEqual(row["streak"], str(event["state_after"]["streak"]))
            self.assertEqual(row["soxl"], "%.2f" % self.closes[row["d"]])
            self.assertEqual(row["notice"], "送信なし")            # the outbox has no key of these days

    def test_a_mark_of_a_superseded_apply_is_a_change_and_is_not_sent_again(self):
        events = self.builder.events
        d = events[4]["d"]
        self.c.plant(M.REF, {M.mark_name(d): M.mark_bytes(d, events[4]["event_hash"], "2026-03-06T00:00:00Z", T.CODE)},
                     parent=None)
        result = self.c.run(extra=("--start-after", self.start))
        self.assertEqual((result.code, result.kv["record.changed"], result.kv["record.pending"]), (0, "1", "3"))
        self.assertNotIn(d, [r["d"] for r in result.form.rows()])

    def test_a_history_whose_effective_chain_does_not_validate_sends_nothing(self):
        broken = json.loads(V.encode_history(self.builder.history()))
        broken["events"][7]["superseded_seqs"] = [3, 4, 5]           # the union no longer matches the chain
        self.c.plant("v2-state", {"history.json": json.dumps(broken).encode("utf-8")})
        result = self.c.run(extra=("--start-after", self.start))
        self.assertEqual((result.code, result.kv["record.failed"], result.form.requests), (1, "record_history_invalid", []))


if __name__ == "__main__":
    unittest.main()
