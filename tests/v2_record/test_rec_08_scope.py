"""REC-08: the range of the Google Form record and its audits.

START is the code start (the accepted d706083, the final commit of the plain notice and its N-01 fix). END is None until the
next stage freezes it with the accepted final commit (one line); REV is then the committed state under test. Everything is
read from Git at REV (or, for what this file says about itself, at HEAD): the working tree is not read and nothing is written.
No existing file changes except the END line of the previous range test (pinned below as the hunk of this change's own diff):
the new package v2_record, its tests, the step template and the result document are additions, and the rest of the tree is
blob-identical (design 8: "既存のパッケージ・試験すべて" are unchanged)."""
import ast
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "v2_scope_chain"))
import sc_helpers as C  # noqa: E402  (read-only Git helpers of the range tests)

START = "d706083391261e9ffd18afa64732bbc8c545ca15"
END = "7f0a50969b6db396e2d7e3d7b54f0375c863c14a"   # accepted (receipt 60424b2); frozen when the sell signal began
REV = END or "HEAD"

PACKAGE = "v2_record/"
PACKAGE_FILES = ("__init__.py", "__main__.py", "entry.py", "form.py", "marks.py", "rows.py")
NEW_DIR = "tests/v2_record/"
STEP_TEMPLATE = "docs/ops/V2_RECORD_STEP_TEMPLATE.yml"
RESULT_DOC = "docs/tasks/V2_RECORD_FORM_RESULT.md"
PREVIOUS_RANGE = "tests/v2_notice/test_notice_02_scope.py"
CHANGED = (PREVIOUS_RANGE,)
FIRST_OF_CHAIN = "adfdf765aeca0d01c8f10b596a6fac59d7c1a07e"

PINNED = {
    PREVIOUS_RANGE: [
        ("-20", "+20",
         ["END = None          # not accepted yet; the next stage replaces None with the accepted final commit"],
         ['END = "d706083391261e9ffd18afa64732bbc8c545ca15"   # accepted (receipt 97fa378); frozen when the Google Form record began'])],
}


def allowed_new_path(path):
    if path in (RESULT_DOC, STEP_TEMPLATE):
        return True
    if path.startswith(PACKAGE):
        return path[len(PACKAGE):] in PACKAGE_FILES
    name = path[len(NEW_DIR):]
    return (path.startswith(NEW_DIR) and "/" not in name
            and (name == "rec_helpers.py" or (name.startswith("test_rec_") and name.endswith(".py"))))


def parse_hunks(text):
    hunks = []
    for line in text.splitlines():
        if line.startswith("@@"):
            head = line.split("@@")[1].split()
            hunks.append((head[0], head[1], [], []))
        elif line.startswith("--- ") or line.startswith("+++ "):
            continue
        elif hunks and line.startswith("-"):
            hunks[-1][2].append(line[1:])
        elif hunks and line.startswith("+"):
            hunks[-1][3].append(line[1:])
    return hunks


class PathJudgement(unittest.TestCase):
    def test_which_new_paths_are_allowed(self):
        for path in [PACKAGE + n for n in PACKAGE_FILES] + [NEW_DIR + "rec_helpers.py", NEW_DIR + "test_rec_01_rows.py",
                                                             STEP_TEMPLATE, RESULT_DOC]:
            self.assertTrue(allowed_new_path(path), path)
        for path in (PACKAGE + "other.py", PACKAGE + "sub/x.py", NEW_DIR + "__init__.py", NEW_DIR + "other.py",
                     NEW_DIR + "sub/test_rec_x.py", "tests/v2_run/test_s4e_14_x.py", "v2_run/record.py",
                     ".github/workflows/v2-morning.yml", "docs/ops/V2_MORNING_WORKFLOW_TEMPLATE.yml", "docs/ops/OTHER.yml",
                     "docs/tasks/OTHER.md"):
            self.assertFalse(allowed_new_path(path), path)

    def test_the_hunk_reader(self):
        text = "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -3 +3,2 @@ def f():\n-old\n+new\n+more\n"
        self.assertEqual(parse_hunks(text), [("-3", "+3,2", ["old"], ["new", "more"])])


class Base(unittest.TestCase):
    def setUp(self):
        probe = C.git("cat-file", "-e", START + "^{commit}")
        if probe.returncode == 0:
            probe = C.git("cat-file", "-e", REV + "^{commit}")
        if probe.returncode != 0:
            self.skipTest("the code start commit is not available in this checkout")


class FilesChanged(Base):
    def changed(self):
        out = C.git("diff", "--name-status", START, REV)
        self.assertEqual(out.returncode, 0, out.stderr)
        rows = [line.split("\t") for line in out.stdout.splitlines()]
        for row in rows:
            self.assertEqual(len(row), 2, row)               # no rename or copy
        return rows

    def test_only_the_previous_range_line_is_modified_and_the_additions_are_allowed_paths(self):
        rows = self.changed()
        self.assertEqual(sorted(p for s, p in rows if s == "M"), sorted(CHANGED))
        for status, path in rows:
            self.assertIn(status, ("M", "A"), "%s %s" % (status, path))
            if status == "A":
                self.assertTrue(allowed_new_path(path), path)
        added = {p for s, p in rows if s == "A"}
        self.assertEqual({p for p in added if p.startswith(PACKAGE)}, {PACKAGE + n for n in PACKAGE_FILES})
        self.assertIn(NEW_DIR + "rec_helpers.py", added)
        self.assertIn(STEP_TEMPLATE, added)
        self.assertTrue(any(p.startswith(NEW_DIR + "test_rec_") for p in added))

    def test_everything_else_is_blob_identical_to_the_code_start(self):
        start_tree = C.git("ls-tree", "-r", START)
        rev_tree = C.git("ls-tree", "-r", REV)
        self.assertEqual((start_tree.returncode, rev_tree.returncode), (0, 0))

        def table(text):
            result = {}
            for line in text.splitlines():
                meta, path = line.split("\t", 1)
                mode, kind, blob = meta.split()
                result[path] = (mode, kind, blob)
            return result
        before, after = table(start_tree.stdout), table(rev_tree.stdout)
        compared = 0
        for path, row in before.items():
            self.assertIn(path, after, "removed: " + path)
            if path in CHANGED:
                self.assertNotEqual(after[path], row, path)
                continue
            self.assertEqual(after[path], row, path)
            compared += 1
        self.assertGreater(compared, 300)
        for path in set(after) - set(before):
            self.assertTrue(allowed_new_path(path), path)

    def test_the_workflow_template_the_entry_and_the_judgment_are_untouched(self):
        for path in ("main.py", "v2_run/entry.py", "v2_run/web.py", "v2_notify/job.py", "v2_notify/outbox.py",
                     "v2_git_store/git.py", "v2_git_store/outbox.py", "v2_history/validate.py", "v2_inputs/market.py",
                     "v2_core/display.py", "v2_core/engine.py", "v2_core/transition.py",
                     "docs/ops/V2_MORNING_WORKFLOW_TEMPLATE.yml", "docs/ops/V2_PRIVATE_RUN_GUIDE.md", "CLAUDE.md"):
            self.assertEqual(C.blob_id(REV, path), C.blob_id(START, path), path)
        self.assertEqual(C.list_files(REV, ".github"), C.list_files(START, ".github"))

    def test_the_freeze_of_the_previous_range_is_exactly_the_pinned_hunk(self):
        for path in PINNED:
            out = C.git("diff", "--unified=0", START, REV, "--", path)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(parse_hunks(out.stdout), [tuple(h) for h in PINNED[path]], path)


class Chain(Base):
    def test_the_previous_range_ends_where_this_one_starts_and_this_is_the_only_open_range(self):
        rows = C.range_tests(REV)
        mine = [r for r in rows if r["path"].startswith(NEW_DIR)]
        self.assertEqual(len(mine), 1)
        self.assertEqual((mine[0]["start"], mine[0]["end"]), (START, None))
        before = [r for r in rows if r["end"] == START]
        self.assertEqual([r["path"] for r in before], [PREVIOUS_RANGE])
        self.assertEqual(len([r for r in rows if r["end"] is None]), 1)
        self.assertEqual(mine[0]["path"], NEW_DIR + "test_rec_08_scope.py")

    def test_the_whole_chain_has_no_gap(self):
        rows = C.range_tests(REV)
        self.assertEqual(C.judge_chain(rows, C.is_ancestor, tip=REV, begin=FIRST_OF_CHAIN), [])
        self.assertGreaterEqual(len(rows), 16)
        self.assertEqual([r["start"] for r in rows].count(START), 1)

    def test_the_previous_range_is_frozen_at_the_code_start_by_the_changed_line(self):
        tree = ast.parse(C.show(REV, PREVIOUS_RANGE))
        directory = os.path.dirname(PREVIOUS_RANGE)
        self.assertEqual(C.read_constant(tree, "END", directory, REV), (True, START))
        self.assertEqual(C.read_constant(tree, "START", directory, REV),
                         (True, "090dfcee60472f75acd4eb3f253e1d34e3b0cf04"))

    def test_the_range_values_of_this_file_are_read_from_the_text_at_head(self):
        path = NEW_DIR + "test_rec_08_scope.py"
        tree = ast.parse(C.show("HEAD", path))
        self.assertEqual(C.read_constant(tree, "START", NEW_DIR.rstrip("/"), "HEAD"), (True, START))
        self.assertEqual(C.read_constant(tree, "END", NEW_DIR.rstrip("/"), "HEAD"), (True, END))
        self.assertIn("FilesChanged", C.top_level(tree))


class TestFiles(Base):
    """What this scope test may do: read Git, never the clock, a socket, a process of its own or a write."""

    def test_git_is_asked_only_through_the_read_only_helper(self):
        scope = ast.parse(C.show(REV, NEW_DIR + "test_rec_08_scope.py"))
        for node in ast.walk(scope):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "git" \
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == "C":
                self.assertTrue(node.args and isinstance(node.args[0], ast.Constant))
                self.assertIn(node.args[0].value, C.READ_ONLY_GIT)

    def test_no_init_file_and_no_bytecode_or_log(self):
        names = [p.rsplit("/", 1)[1] for p in C.list_files(REV, NEW_DIR.rstrip("/"))]
        self.assertNotIn("__init__.py", names)
        out = C.git("diff", "--name-only", START, REV)
        self.assertEqual([p for p in out.stdout.split() if "__pycache__" in p or p.endswith((".pyc", ".log"))], [])


if __name__ == "__main__":
    unittest.main()
