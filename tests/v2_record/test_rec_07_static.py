"""REC-07: the shape of the package, read from its source text (ast): what each module may import and touch, the defaults
of main, and the step template (design 2.1, the YAML written again here)."""
import ast
import inspect
import os
import time
import unittest

import rec_helpers as T

PACKAGE = os.path.join(T.ROOT, "v2_record")
FILES = ("__init__.py", "__main__.py", "entry.py", "form.py", "marks.py", "rows.py")
STEP = os.path.join(T.ROOT, "docs", "ops", "V2_RECORD_STEP_TEMPLATE.yml")
DESIGN_STEP = """      # 判定の記録（Googleフォーム）。書く実行の morning・live だけ。失敗してもジョブは失敗にしない。
      - name: v2_record
        if: ${{ !cancelled() && steps.mode.outputs.mode == 'live' && (github.event_name == 'schedule' || inputs.command == 'morning') }}
        continue-on-error: true
        timeout-minutes: 3
        working-directory: code
        env:
          V2_RECORD_FORM_PREFILL: ${{ secrets.V2_RECORD_FORM_PREFILL }}
        run: python3 -E -B -m v2_record --mode live --workdir "$GITHUB_WORKSPACE/state" --code-version "$V2_CODE_SHA"
"""


def read(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8")


def tree_of(name):
    return ast.parse(read(os.path.join(PACKAGE, name)))


def imports(tree):
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            found.add(("." * node.level) + (node.module or ""))
    return found


class Package(unittest.TestCase):
    def test_the_package_is_the_six_files(self):
        self.assertEqual(sorted(n for n in os.listdir(PACKAGE) if n != "__pycache__"), sorted(FILES))

    def test_what_each_module_imports(self):
        allowed = {
            "__init__.py": {".entry", ".form", ".marks", ".rows"},
            "__main__.py": {"sys", "."},
            "rows.py": {"datetime", "re", "decimal", "v2_core.display", "v2_core.errors", "v2_core.fixture"},
            "form.py": {"re", "socket", "urllib.error", "urllib.parse", "urllib.request", ".rows"},
            "marks.py": {"json", "re", "v2_git_store", "v2_git_store.git", ".rows"},
            "entry.py": {"argparse", "datetime", "os", "re", "shutil", "sys", "tempfile", "time", "v2_git_store",
                         "v2_git_store.git", "v2_history_publish", "v2_inputs", "v2_notify", ".", ".marks", ".rows"},
        }
        for name in FILES:
            self.assertEqual(imports(tree_of(name)), allowed[name], name)

    def test_nothing_of_v2_run_and_no_urlopen(self):
        for name in FILES:
            text = read(os.path.join(PACKAGE, name))
            self.assertNotIn("v2_run", text, name)
            self.assertNotIn("urlopen", text, name)
            self.assertNotIn("subprocess", text, name)

    def test_only_entry_reads_the_environment_and_the_clock(self):
        for name in FILES:
            tree = tree_of(name)
            attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
            if name == "entry.py":
                continue
            for word in ("environ", "getenv", "now", "utcnow", "monotonic", "sleep", "today", "time"):
                self.assertNotIn(word, attrs, (name, word))

    def test_the_defaults_of_main(self):
        params = inspect.signature(T.E.main).parameters
        self.assertEqual(list(params), ["argv", "env", "out", "now_fn", "monotonic", "sleep", "open_fn"])
        self.assertIsNone(params["env"].default)
        self.assertIs(params["now_fn"].default, T.E.utc_now)
        self.assertIs(params["monotonic"].default, time.monotonic)
        self.assertIs(params["sleep"].default, time.sleep)
        self.assertIsNone(params["open_fn"].default)
        self.assertIs(params["out"].default, print)

    def test_main_dunder_is_one_call(self):
        self.assertEqual(read(os.path.join(PACKAGE, "__main__.py")).strip().splitlines()[-1], "sys.exit(main(sys.argv[1:]))")

    def test_no_private_attribute_of_another_object(self):
        for name in FILES:
            for node in ast.walk(tree_of(name)):
                if isinstance(node, ast.Attribute) and node.attr.startswith("_") and not node.attr.startswith("__"):
                    self.assertTrue(isinstance(node.value, ast.Name) and node.value.id == "self", (name, node.attr))

    def test_no_eval_no_retry_loop(self):
        for name in FILES:
            tree = tree_of(name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    self.assertNotIn(node.func.id, ("eval", "exec", "compile", "__import__"), name)
                self.assertNotIsInstance(node, ast.While, name)

    def test_the_refs_of_the_modes(self):
        self.assertEqual(T.E.MODES["live"], {"state": "v2-state", "outbox": "v2-outbox", "market": "v2-market",
                                             "record": "v2-record"})
        self.assertEqual(T.E.MODES["dry"], {"state": "v2-dry-state", "outbox": "v2-dry-outbox", "market": "v2-dry-market",
                                            "record": None})
        self.assertEqual(T.E.SECRET_NAME, "V2_RECORD_FORM_PREFILL")


class StepTemplate(unittest.TestCase):
    def test_the_step_is_the_design_s_yaml(self):
        text = read(STEP)
        code = "".join(l + "\n" for l in text.splitlines() if not l.startswith("#"))
        self.assertEqual(code, DESIGN_STEP)

    def test_the_comments_name_the_order_and_the_mode_step(self):
        text = read(STEP)
        for phrase in ("§2.1", "§7", "V2_CODE_SHA", "steps.mode", "id: mode", "No module named v2_record", "live"):
            self.assertIn(phrase, text)
        self.assertNotRegex(text, r"https?://")

    def test_the_condition_of_the_step(self):
        condition = [l for l in DESIGN_STEP.splitlines() if l.strip().startswith("if:")][0].strip()
        expression = condition[len("if: ${{ "):-3]
        python = (expression.replace("!cancelled()", "not cancelled").replace("&&", " and ").replace("||", " or ")
                  .replace("steps.mode.outputs.mode", "mode").replace("github.event_name", "event")
                  .replace("inputs.command", "command"))

        def runs(cancelled, mode, event, command):
            return eval(python, {"__builtins__": {}}, {"cancelled": cancelled, "mode": mode, "event": event,
                                                       "command": command})
        self.assertTrue(runs(False, "live", "schedule", ""))
        self.assertTrue(runs(False, "live", "workflow_dispatch", "morning"))
        for command in ("status", "check-source", "init", "resend"):
            self.assertFalse(runs(False, "live", "workflow_dispatch", command), command)
        self.assertFalse(runs(False, "dry", "schedule", ""))
        self.assertFalse(runs(True, "live", "schedule", ""))


if __name__ == "__main__":
    unittest.main()
