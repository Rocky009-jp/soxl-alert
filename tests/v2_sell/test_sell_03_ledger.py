"""SELL-03: position.csv (design 3.2 / 3.3 / 4.1, acceptance 2). Fictitious rows only."""
import datetime as dt
import os
import shutil
import subprocess
import tempfile
import unittest

from sell_helpers import HEADER, JST, NOW, P, FakeGit, csv_of, position
from v2_git_store import Git, GitError

GOOD = "a1,avg_cost,25.40,fee_unknown,unknown,,2026-12-14T07:12+09:00"


def read(files, now=NOW, error=None):
    return P.read_position(FakeGit(files, error), "c" * 40, now)


class Reading(unittest.TestCase):
    def test_no_file_and_no_row_are_none(self):
        self.assertEqual(read({}).state, P.NONE)
        self.assertEqual(read({"observations.csv": b"x"}).state, P.NONE)
        self.assertEqual(position().state, P.NONE)
        self.assertEqual(read({"position.csv": csv_of("", " , ,,,,,")}).state, P.NONE)

    def test_the_three_kinds(self):
        held = position(GOOD)
        self.assertEqual((held.state, held.record_id, held.price, held.cost_basis, held.rounding),
                         (P.HOLD, "a1", "25.40", "fee_unknown", "unknown"))
        self.assertEqual(held.observed_at, dt.datetime(2026, 12, 14, 7, 12, tzinfo=JST))
        flat = position("a2,sold_all,,,,2026-12-29,2026-12-14T07:05+09:00")
        self.assertEqual((flat.state, flat.sold_date), (P.FLAT, "2026-12-29"))
        self.assertEqual(position("a3,multiple,,,,,2026-12-14T07:05+09:00").state, P.MULTIPLE)

    def test_the_byte_order_mark_and_spaces_are_accepted(self):
        data = b"\xef\xbb\xbf" + csv_of(" a1 , avg_cost , 25.40 , fee_included , half_up ,, 2026-12-14T07:12+09:00 ")
        self.assertEqual(read({"position.csv": data}).state, P.HOLD)

    def test_the_newest_observed_at_is_used_whatever_the_order_of_the_rows(self):
        older = "a1,avg_cost,25.40,fee_unknown,unknown,,2026-12-13T07:12+09:00"
        newer = "a2,sold_all,,,,2026-12-11,2026-12-14T07:12+09:00"
        for rows in ((older, newer), (newer, older)):
            got = position(*rows)
            self.assertEqual((got.state, got.record_id), (P.FLAT, "a2"))

    def test_every_wrong_row_or_header_makes_the_whole_file_unreadable(self):
        cases = {
            "header": (GOOD,),
            "columns": ("a1,avg_cost,25.40,fee_unknown,unknown,2026-12-14T07:12+09:00",),
            "avg_cost_usd": tuple("a1,avg_cost,%s,fee_unknown,unknown,,2026-12-14T07:12+09:00" % v
                                  for v in ("", "0", "0.00", "-1", "25.40000", "25.", ".4", "1e2", "二十五", "nan")),
            "cost_basis": ("a1,avg_cost,25.40,,unknown,,2026-12-14T07:12+09:00",
                           "a1,avg_cost,25.40,included,unknown,,2026-12-14T07:12+09:00"),
            "rounding": ("a1,avg_cost,25.40,fee_unknown,,,2026-12-14T07:12+09:00",
                         "a1,avg_cost,25.40,fee_unknown,down,,2026-12-14T07:12+09:00"),
            "sold_date": ("a1,avg_cost,25.40,fee_unknown,unknown,2026-12-11,2026-12-14T07:12+09:00",
                          "a1,sold_all,,,,,2026-12-14T07:12+09:00", "a1,sold_all,,,,2026-13-01,2026-12-14T07:12+09:00",
                          "a1,multiple,,,,2026-12-11,2026-12-14T07:12+09:00"),
            "kind": ("a1,split,,,,,2026-12-14T07:12+09:00", "a1,,,,,,2026-12-14T07:12+09:00"),
            "values": ("a1,sold_all,25.40,,,2026-12-11,2026-12-14T07:12+09:00",
                       "a1,multiple,,fee_included,,,2026-12-14T07:12+09:00"),
            "record_id": (",avg_cost,25.40,fee_unknown,unknown,,2026-12-14T07:12+09:00",
                          "a b,avg_cost,25.40,fee_unknown,unknown,,2026-12-14T07:12+09:00"),
            "observed_at": tuple("a1,avg_cost,25.40,fee_unknown,unknown,,%s" % v
                                 for v in ("", "2026-12-14 07:12+09:00", "2026-12-14T07:12Z", "2026-12-14T07:12+00:00",
                                           "2026-12-14T07:12:00+09:00", "2026-12-32T07:12+09:00")),
        }
        for reason, rows in cases.items():
            if reason == "header":
                for head in ("", "record_id,kind", HEADER + ",x", HEADER.replace("kind", "type")):
                    got = position(*rows, header=head)
                    self.assertEqual((got.state, got.reason), (P.UNREADABLE, "header"), head)
                continue
            for row in rows:
                got = position(GOOD.replace("a1", "z9").replace("14T07:12", "13T07:12"), row)
                self.assertEqual((got.state, got.reason), (P.UNREADABLE, reason), row)

    def test_a_repeated_id_a_future_row_and_two_rows_at_the_newest_time(self):
        older = "a1,avg_cost,25.40,fee_unknown,unknown,,2026-12-13T07:12+09:00"
        got = position(older, GOOD)
        self.assertEqual((got.state, got.reason), (P.UNREADABLE, "duplicate_record_id"))
        future = GOOD.replace("a1", "a9").replace("2026-12-14T07:12", "2026-12-15T07:41")
        got = position(GOOD, future)                        # the newer one must not be skipped in silence
        self.assertEqual((got.state, got.reason), (P.UNREADABLE, "future_row"))
        self.assertEqual(position(GOOD.replace("2026-12-14T07:12", "2026-12-15T07:40")).state, P.HOLD)   # at now
        got = position(GOOD, GOOD.replace("a1", "a2"))
        self.assertEqual((got.state, got.reason), (P.UNREADABLE, "same_time"))
        self.assertEqual(position(older, older.replace("a1", "a3"), GOOD.replace("a1", "a4")).state, P.HOLD)

    def test_bytes_that_are_not_a_table(self):
        for data in (b"", b"\xff\xfe\x00", b'"unterminated'):
            self.assertEqual(read({"position.csv": data}).state, P.UNREADABLE, data)

    def test_git_that_fails_is_unreadable_and_anything_else_not_judged(self):
        self.assertEqual(read({}, error=GitError("git_failed", "ls-tree")).state, P.UNREADABLE)
        self.assertEqual(read({}, error=RuntimeError("25.40")).state, P.NOT_JUDGED)
        self.assertNotIn("25.40", repr(read({}, error=RuntimeError("25.40"))))


class RealGit(unittest.TestCase):
    """read_position on the Git of the store: a commit with and without the file, and a path that is not a regular file."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="v2sell_git_")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.git("init", "-q")

    def git(self, *args):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@invalid", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@invalid", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        return subprocess.run(["git", "-C", self.dir] + list(args), check=True, capture_output=True, env=env).stdout

    def commit(self, name):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", name)
        return self.git("rev-parse", "HEAD").decode().strip()

    def test_file_no_file_and_a_directory(self):
        empty = self.commit("empty")
        with open(os.path.join(self.dir, "position.csv"), "wb") as f:
            f.write(csv_of(GOOD))
        held = self.commit("held")
        os.remove(os.path.join(self.dir, "position.csv"))
        os.mkdir(os.path.join(self.dir, "position.csv"))
        with open(os.path.join(self.dir, "position.csv", "x"), "wb") as f:
            f.write(b"x")
        directory = self.commit("directory")
        git = Git(self.dir)
        self.assertEqual(P.read_position(git, empty, NOW).state, P.NONE)
        self.assertEqual(P.read_position(git, held, NOW).price, "25.40")
        got = P.read_position(git, directory, NOW)
        self.assertEqual((got.state, got.reason), (P.UNREADABLE, "not_a_file"))
        self.assertEqual(P.read_position(git, "f" * 40, NOW).state, P.UNREADABLE)


if __name__ == "__main__":
    unittest.main()
