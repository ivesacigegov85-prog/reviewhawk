import unittest

from reviewhawk.checks import run_checks
from reviewhawk.config import Config
from reviewhawk.diff import parse_unified_diff


def diff_for(path, added, deleted=False):
    header = f"diff --git a/{path} b/{path}\n"
    if deleted:
        header += "deleted file mode 100644\n"
        header += f"--- a/{path}\n+++ /dev/null\n"
        body = "".join(f"-{line}\n" for line in added)
        return header + f"@@ -1,{len(added)} +0,0 @@\n" + body
    header += f"--- a/{path}\n+++ b/{path}\n"
    body = "".join(f"+{line}\n" for line in added)
    return header + f"@@ -1,0 +1,{len(added)} @@\n" + body


def check_ids(text, config=None):
    files = parse_unified_diff(text)
    return [f.check_id for f in run_checks(files, config or Config())]


class TestChecks(unittest.TestCase):
    def test_todo_marker(self):
        ids = check_ids(diff_for("src/a.py", ["# FIXME: broken"]))
        self.assertIn("todo-marker", ids)

    def test_debug_prints(self):
        for line in ['print("hi")', "console.log(x);", "debugger;",
                     "pdb.set_trace()", "breakpoint()"]:
            ids = check_ids(diff_for("src/a.py", [line]))
            self.assertIn("debug-print", ids, line)

    def test_possible_secret_redacted(self):
        secret = "sk-1234567890abcdefghijklmnop"
        files = parse_unified_diff(
            diff_for("src/a.py", [f'api_key = "{secret}"']))
        findings = run_checks(files, Config())
        secret_findings = [f for f in findings
                           if f.check_id == "possible-secret"]
        self.assertEqual(len(secret_findings), 1)
        self.assertNotIn(secret, secret_findings[0].message)
        self.assertEqual(secret_findings[0].severity, "error")

    def test_placeholder_secret_ignored(self):
        ids = check_ids(diff_for(
            "src/a.py", ['api_key = "your_api_key_here_123"']))
        self.assertNotIn("possible-secret", ids)

    def test_long_line(self):
        ids = check_ids(diff_for("src/a.py", ["x = " + "1" * 200]))
        self.assertIn("long-line", ids)

    def test_large_pr(self):
        cfg = Config(large_pr_lines=5)
        ids = check_ids(diff_for("src/a.py", ["a=1"] * 10), cfg)
        self.assertIn("large-pr", ids)

    def test_missing_tests(self):
        ids = check_ids(diff_for("src/a.py", ["a = 1"]))
        self.assertIn("missing-tests", ids)

    def test_no_missing_tests_when_tests_changed(self):
        text = (diff_for("src/a.py", ["a = 1"])
                + diff_for("tests/test_a.py", ["def test_a(): pass"]))
        self.assertNotIn("missing-tests", check_ids(text))

    def test_deleted_tests(self):
        ids = check_ids(diff_for("tests/test_a.py",
                                 ["def test_a(): pass"], deleted=True))
        self.assertIn("deleted-tests", ids)

    def test_disabled_check_and_ignore_path(self):
        cfg = Config(disabled_checks={"todo-marker"},
                     ignore_paths=["vendor/*"])
        ids = check_ids(diff_for("src/a.py", ["# TODO x"]), cfg)
        self.assertNotIn("todo-marker", ids)
        ids = check_ids(diff_for("vendor/lib.py", ['print("x")']), cfg)
        self.assertNotIn("debug-print", ids)


if __name__ == "__main__":
    unittest.main()
