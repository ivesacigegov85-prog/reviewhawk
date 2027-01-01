import json
import unittest
from pathlib import Path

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
        for line in [
            'print("hi")',
            "console.log(x);",
            "debugger;",
            "pdb.set_trace()",
            "breakpoint()",
        ]:
            ids = check_ids(diff_for("src/a.py", [line]))
            self.assertIn("debug-print", ids, line)

    def test_possible_secret_redacted(self):
        secret = "sk-1234567890abcdefghijklmnop"
        files = parse_unified_diff(diff_for("src/a.py", [f'api_key = "{secret}"']))
        findings = run_checks(files, Config())
        secret_findings = [f for f in findings if f.check_id == "possible-secret"]
        self.assertEqual(len(secret_findings), 1)
        self.assertNotIn(secret, secret_findings[0].message)
        self.assertEqual(secret_findings[0].severity, "error")

    def test_placeholder_secret_ignored(self):
        ids = check_ids(diff_for("src/a.py", ['api_key = "your_api_key_here_123"']))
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
        text = diff_for("src/a.py", ["a = 1"]) + diff_for("tests/test_a.py", ["def test_a(): pass"])
        self.assertNotIn("missing-tests", check_ids(text))

    def test_deleted_tests(self):
        ids = check_ids(diff_for("tests/test_a.py", ["def test_a(): pass"], deleted=True))
        self.assertIn("deleted-tests", ids)

    def test_deleting_the_only_test_does_not_cover_a_source_change(self):
        text = diff_for("src/a.py", ["a = 1"]) + diff_for("test/a.py", ["old"], deleted=True)
        self.assertEqual(check_ids(text), ["missing-tests", "deleted-tests"])

    def test_test_directories_and_case_insensitive_source_extensions(self):
        for path in ("test/api.ts", "__tests__/api.ts", "lib/__tests__/api.ts", "a_test.go"):
            with self.subTest(path=path):
                self.assertNotIn("missing-tests", check_ids(diff_for(path, ["ok"])))
        self.assertEqual(check_ids(diff_for("lib/main.PY", ["ok"])), ["missing-tests"])
        self.assertEqual(check_ids(diff_for("lib/main.py", ["old"], deleted=True)), [])

    def test_no_debug_warning_for_commented_diagnostics(self):
        calls = ("console.log", "console.debug", "console.trace", "breakpoint", "pdb.set_trace")
        comments = [f"{prefix} {call}()" for prefix in ("#", "  //") for call in calls]
        comments.append("  // debugger;")
        self.assertEqual(check_ids(diff_for("docs/sample.txt", comments)), [])

    def test_placeholder_is_scoped_to_one_value(self):
        value = "aBcd1234" * 3
        for line in (
            f"password = {json.dumps(value)}  # example of a bad practice",
            f'token = "your_token"; password = {json.dumps(value)}',
            json.dumps({"api_key": value}),
            "const auth = " + json.dumps("ghp_" + value * 2),
            "key = " + json.dumps("sk-proj-" + value),
            "prefix = " + json.dumps("github_pat_" + value * 2),
            "sample = " + json.dumps("AKIA" + value.upper()[:16]),
        ):
            with self.subTest(line=line):
                self.assertEqual(check_ids(diff_for("settings.json", [line])), ["possible-secret"])

    def test_private_key_headers_without_key_material(self):
        for prefix in ("", "RSA ", "EC ", "OPENSSH ", "ENCRYPTED "):
            header = f"-----BEGIN {prefix}PRIVATE KEY-----"
            self.assertEqual(check_ids(diff_for("sample.pem", [header])), ["possible-secret"])

    def test_placeholder_and_indirection_near_misses(self):
        lines = [
            json.dumps({"possible-secret": "A descriptive rule name"}),
            json.dumps({"reset-password": "Request a reset"}),
            'password = "changeme"',
            'token = "xxxxxxxxxxxxxxxx"',
            'api_key = "example-key"',
            '"access_token": "${ACCESS_TOKEN}"',
            'secret = os.environ["MY_SECRET"]',
            'password = "short"',
        ]
        self.assertEqual(check_ids(diff_for("settings.json", lines)), [])

    def test_quoted_credential_names_must_match_the_entire_field(self):
        for name in ("access_token", "api-key", "secret", "password", "auth-token"):
            assignment = json.dumps({name: "abc" * 5})
            with self.subTest(name=name):
                self.assertEqual(
                    check_ids(diff_for("tests/config.json", [assignment])), ["possible-secret"]
                )

    def test_all_rules_can_be_disabled(self):
        config = Config(
            disabled_checks={
                "todo-marker",
                "debug-print",
                "long-line",
                "possible-secret",
                "binary-file",
                "deleted-tests",
                "missing-tests",
                "large-pr",
            },
            max_line_length=1,
            large_pr_lines=1,
        )
        sample = Path(__file__).parents[1] / "examples" / "sample.patch"
        text = sample.read_text(encoding="utf-8") + diff_for(
            "tests/test_a.py", ["old"], deleted=True
        )
        enabled = Config(max_line_length=1, large_pr_lines=1)
        self.assertEqual(set(check_ids(text, enabled)), config.disabled_checks)
        self.assertEqual(check_ids(text, config), [])

    def test_size_threshold_uses_active_files_in_both_directions(self):
        cfg = Config(max_line_length=3, large_pr_lines=2, ignore_paths=["vendor/*"])
        text = (
            diff_for("vendor/a.py", ["print(1)", "bad"])
            + diff_for("old.txt", ["old"], deleted=True)
            + diff_for("data.txt", ["abc"])
        )
        self.assertEqual(check_ids(text, cfg), [])
        self.assertEqual(
            check_ids(text + diff_for("b.txt", ["abcd"]), cfg), ["long-line", "large-pr"]
        )

    def test_disabled_check_and_ignore_path(self):
        cfg = Config(disabled_checks={"todo-marker"}, ignore_paths=["vendor/*"])
        ids = check_ids(diff_for("src/a.py", ["# TODO x"]), cfg)
        self.assertNotIn("todo-marker", ids)
        ids = check_ids(diff_for("vendor/lib.py", ['print("x")']), cfg)
        self.assertNotIn("debug-print", ids)


if __name__ == "__main__":
    unittest.main()
