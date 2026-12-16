"""Reviewer's own end-to-end scenarios over the rig's world (nothing leaves the machine: fake opener, bare remotes)."""
import json, os, subprocess, sys, traceback, unittest
TREE = sys.argv[1]
sys.path.insert(0, os.path.join(TREE, "tests", "v2_record"))
import rec_helpers as T
from unittest import mock
from v2_git_store import git as G
E, M, F = T.E, T.M, T.F

class Exp(T.WorldCase, unittest.TestCase):
    def test_s2_killed_between_post_and_mark_doubles_only_that_row(self):
        c = self.copy()
        real_add = M.Marks.add
        n = {"k": 0}
        def add(self_, *a, **k):
            n["k"] += 1
            if n["k"] == 4:
                raise KeyboardInterrupt()
            return real_add(self_, *a, **k)
        form1 = T.FakeForm()
        text = None
        with mock.patch.object(M.Marks, "add", add):
            try:
                c.run(form=form1)
            except KeyboardInterrupt:
                text = traceback.format_exc()
        self.assertIsNotNone(text)
        print("S2 traceback leaks:", T.leaks(text), "| frames mention prefill value:", T.PREFILL in text)
        self.assertEqual(len(form1.requests), 4)
        self.assertEqual(sorted(c.marks()), list(T.DAYS[:3]))
        nxt = c.run()
        self.assertEqual([r["d"] for r in nxt.form.rows()], list(T.DAYS[3:]))
        both = [r["d"] for r in form1.rows()] + [r["d"] for r in nxt.form.rows()]
        dup = sorted(d for d in set(both) if both.count(d) > 1)
        print("S2 rows posted twice:", dup)
        self.assertEqual(dup, [T.DAYS[3]])
        self.assertFalse(os.listdir(c.dir) == [] )

    def test_s3_push_that_arrived_but_reads_uncertain_is_not_sent_again(self):
        c = self.copy()
        real = G.Git.push
        n = {"k": 0}
        def push(self_, commit, ref):
            n["k"] += 1
            how = real(self_, commit, ref)
            return "UNCERTAIN" if n["k"] == 2 else how
        with mock.patch.object(G.Git, "push", push):
            r1 = c.run()
        print("S3 first:", r1.kv["record.sent"], r1.kv["record.failed"], sorted(c.marks()))
        r2 = c.run()
        print("S3 second rows:", [r["d"] for r in r2.form.rows()])
        self.assertEqual([r["d"] for r in r2.form.rows()], list(T.DAYS[2:]))

    def test_s5_a_subtree_or_link_on_the_mark_ref_is_refused(self):
        c = self.copy()
        self.assertEqual(c.run().code, 0)
        head = c.heads()[M.REF]
        tree = T.C.text(T.tgit(c.path, "rev-parse", head + "^{tree}"))
        listing = T.tgit(c.path, "ls-tree", head).stdout.decode()
        listing += "040000 tree %s\tsub\n" % tree
        new_tree = T.C.text(T.tgit(c.path, "mktree", data=listing.encode()))
        commit = T.C.text(T.tgit(c.path, "commit-tree", new_tree, "-p", head, "-m", "x"))
        T.tgit(c.path, "update-ref", "refs/heads/" + M.REF, commit)
        r = c.run()
        print("S5:", r.code, r.kv["record.failed"], r.kv["record.stopped_by"], len(r.form.requests))
        self.assertEqual((r.code, r.kv["record.failed"]), (1, "record_marks_invalid"))

    def test_s10_as_the_step_runs_it(self):
        c = self.copy()
        env = {k: v for k, v in os.environ.items() if not k.upper().endswith("_PROXY")}
        env.pop("V2_RECORD_FORM_PREFILL", None)
        summary = os.path.join(c.summary_dir, "s.md")
        env["GITHUB_STEP_SUMMARY"] = summary
        cmd = ["python3.12", "-E", "-B", "-m", "v2_record", "--mode", "live", "--workdir", c.dir, "--code-version", "2" * 40,
               "--start-after", T.START]
        p = subprocess.run(cmd, cwd=TREE, env=env, capture_output=True, text=True, timeout=120)
        print("S10 no secret: rc", p.returncode, "| stderr:", repr(p.stderr[:200]))
        print(p.stdout)
        self.assertEqual(p.returncode, 1)
        self.assertIn("record_config_invalid", p.stdout)
        self.assertEqual(p.stderr, "")
        self.assertEqual(open(summary, encoding="utf-8").read().strip(), p.stdout.strip())
        self.assertNotIn(M.REF, c.heads())
        # all rows marked by an in-process run, then the step as a process: nothing pending, no secret needed, exit 0
        self.assertEqual(c.run().code, 0)
        p = subprocess.run(cmd, cwd=TREE, env=env, capture_output=True, text=True, timeout=120)
        print("S10 nothing pending: rc", p.returncode, "| stderr:", repr(p.stderr[:200]))
        print(p.stdout)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        # the default start boundary (2026-11-05) on a history that ends in 2026-07: nothing pending
        p = subprocess.run(cmd[:-2], cwd=TREE, env=env, capture_output=True, text=True, timeout=120)
        print("S10 default boundary: rc", p.returncode)
        print(p.stdout)

    def test_s11_dry_of_the_live_shape_shows_rows(self):
        c = self.copy()
        for live, dry in (("v2-state", "v2-dry-state"), ("v2-market", "v2-dry-market"), ("v2-outbox", "v2-dry-outbox")):
            c.copy_ref(live, dry)
        with mock.patch.object(E, "MAX_ROWS", 3):
            r = c.run(mode="dry", prefill_text=None)
        print("S11 dry with MAX_ROWS=3:", r.kv["record.pending"], r.kv["record.rows_checked"], r.kv["record.stopped_by"])

    def test_s12_values_of_a_row_against_the_notice_text(self):
        c = self.copy()
        r = c.run()
        rows = {x["d"]: x for x in r.form.rows()}
        for d in T.DAYS:
            claim = c.blob("v2-outbox", "%s-morning.claim.json" % d)
            text = json.loads(claim.decode("utf-8"))["text"] if claim else ""
            row = rows[d]
            print(d, "|", row["result"], row["rule"], row["ratio"], row["fg"], row["soxl"], row["bstar"], row["armed"], row["streak"], row["notice"])
            head = text.splitlines()[0] if text else ""
            print("   notice head:", head)
            for key in ("soxl", "bstar"):
                if text and row[key] not in text:
                    print("   !!", key, row[key], "not in the notice text")
            import re
            m = re.search(r"Dの反映後：([^、]+)、(\d+)日", text)
            if m:
                print("   notice after-D:", m.group(1), m.group(2), "| row:", row["armed"], row["streak"])

if __name__ == "__main__":
    unittest.main(argv=["x"], verbosity=1)
