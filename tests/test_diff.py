import difflib
import unittest

from reviewhawk.diff import DiffError, parse_unified_diff

SAMPLE = """\
diff --git a/src/app.py b/src/app.py
--- a/src/app.py
+++ b/src/app.py
@@ -1,3 +1,4 @@
 import os
-old_line = 1
+new_line = 2
+another = 3
 keep = True
diff --git a/old_name.py b/new_name.py
similarity index 90%
rename from old_name.py
rename to new_name.py
diff --git a/img/logo.png b/img/logo.png
new file mode 100644
Binary files /dev/null and b/img/logo.png differ
diff --git a/tests/test_gone.py b/tests/test_gone.py
deleted file mode 100644
--- a/tests/test_gone.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def test_x():
-    assert True
"""


class TestDiffParser(unittest.TestCase):
    def setUp(self):
        self.files = parse_unified_diff(SAMPLE)

    def test_file_count(self):
        self.assertEqual(len(self.files), 4)

    def test_added_removed_and_line_numbers(self):
        app = self.files[0]
        self.assertEqual(app.path, "src/app.py")
        self.assertEqual(app.additions, 2)
        self.assertEqual(app.deletions, 1)
        added = app.added_lines
        self.assertEqual(added[0].content, "new_line = 2")
        self.assertEqual(added[0].new_lineno, 2)
        self.assertEqual(added[1].new_lineno, 3)
        self.assertEqual(app.removed_lines[0].old_lineno, 2)

    def test_rename_detection(self):
        renamed = self.files[1]
        self.assertTrue(renamed.is_rename)
        self.assertEqual(renamed.old_path, "old_name.py")
        self.assertEqual(renamed.new_path, "new_name.py")

    def test_binary_and_new(self):
        logo = self.files[2]
        self.assertTrue(logo.is_binary)
        self.assertTrue(logo.is_new)

    def test_deleted(self):
        gone = self.files[3]
        self.assertTrue(gone.is_deleted)
        self.assertIsNone(gone.new_path)
        self.assertEqual(gone.deletions, 2)

    def test_empty_diff(self):
        self.assertEqual(parse_unified_diff(""), [])

    def test_generated_patches_match_the_original_line_numbers(self):
        original = [f"line {i}\n" for i in range(80)]
        for context in (0, 1, 3, 20):
            for offset in range(0, 17):
                revised = original.copy()
                revised[offset : offset + 2] = ["++ looks like a header\n", "新增行\n", "\n"]
                revised[60:61] = ["changed\n"]
                patch = "".join(
                    difflib.unified_diff(original, revised, "a/doc", "b/doc", n=context)
                )
                with self.subTest(context=context, offset=offset):
                    (file,) = parse_unified_diff(patch)
                    self.assertEqual((file.additions, file.deletions), (4, 3))
                    for line in file.removed_lines:
                        self.assertEqual(line.content + "\n", original[line.old_lineno - 1])
                    for line in file.added_lines:
                        self.assertEqual(line.content + "\n", revised[line.new_lineno - 1])

    def test_unrecognized_git_metadata_does_not_inherit_the_previous_file(self):
        files = parse_unified_diff(
            "diff --git a/file.txt b/file.txt\n"
            "diff --git invalid header\nnew file mode 100644\n"
            "--- foo.txt\n+++ foo.txt\n@@ -1 +1 @@\n-old\n+new\n"
        )
        self.assertFalse(files[0].is_new)
        self.assertEqual([f.path for f in files], ["file.txt", "foo.txt"])

    def test_plain_diff_with_timestamps_new_and_deleted_files(self):
        files = parse_unified_diff(
            "comparison follows\n"
            "--- /dev/null\t1970-01-01 00:00:00 +0000\n"
            "+++ b/a file.py\t2026-01-02 03:04:05 +0000\n"
            "@@ -0,0 +1 @@\n+created\n"
            "--- a/tests/test_old.py\n+++ /dev/null\n"
            "@@ -1 +0,0 @@\n-deleted\n"
        )
        self.assertEqual([f.path for f in files], ["a file.py", "tests/test_old.py"])
        self.assertIsNone(files[0].old_path)
        self.assertTrue(files[0].is_new)
        self.assertTrue(files[1].is_deleted)
        self.assertEqual([(f.additions, f.deletions) for f in files], [(1, 0), (0, 1)])

    def test_header_like_content_counts_as_edits_inside_hunk(self):
        (file,) = parse_unified_diff(
            "--- a/notes.md\n+++ b/notes.md\n"
            "@@ -7,2 +9,2 @@ heading\n--- old\n+++ new\n same\n"
            "@@ -30 +40 @@\n-before\n\\ No newline at end of file\n+after\n"
            "\\ No newline at end of file\n-- \n2.47.0\n"
        )
        self.assertEqual(file.path, "notes.md")
        self.assertEqual(
            [(c.content, c.new_lineno) for c in file.added_lines], [("++ new", 9), ("after", 40)]
        )
        self.assertEqual(
            [(c.content, c.old_lineno) for c in file.removed_lines],
            [("-- old", 7), ("before", 30)],
        )

    def test_quoted_git_paths_and_mixed_rename_headers(self):
        renamed, binary = parse_unified_diff(
            r'diff --git a/old name.txt "b/\346\226\207\344\273\266.txt"'
            "\n"
            "similarity index 100%\nrename from old name.txt\n"
            r'rename to "\346\226\207\344\273\266.txt"'
            "\n"
            r'diff --git "a/dir/with\t\"q\".bin" "b/dir/with\t\"q\".bin"'
            "\n"
            "GIT binary patch\nliteral 0\nHcmV?d00001\n"
        )
        self.assertEqual((renamed.old_path, renamed.path), ("old name.txt", "文件.txt"))
        self.assertTrue(renamed.is_rename)
        self.assertEqual(binary.path, 'dir/with\t"q".bin')
        self.assertFalse(binary.is_rename)
        self.assertTrue(binary.is_binary)

    def test_quoted_text_headers_preserve_spaces_and_invalid_bytes(self):
        (file,) = parse_unified_diff(
            r'diff --git "a/\377 old.py" b/new.py'
            "\n"
            r'--- "a/\377 old.py"'
            "\n"
            "+++ b/new.py \t\n"
            "@@ -1 +1 @@\n-a\n+b\n"
        )
        self.assertEqual((file.old_path, file.path), ("\ufffd old.py", "new.py "))

    def test_unicode_line_separators_are_source_text(self):
        (file,) = parse_unified_diff(
            "--- a/a.py\r\n+++ b/a.py\r\n@@ -0,0 +1,2 @@\r\n"
            "+value = 'a\u2028+b\x0c'\r\n+next_line\r\n"
        )
        self.assertEqual(
            [(c.content, c.new_lineno) for c in file.added_lines],
            [("value = 'a\u2028+b\x0c'", 1), ("next_line", 2)],
        )

    def test_git_preamble_mode_only_and_truncated_hunk(self):
        files = parse_unified_diff(
            "From: Person\n---\n"
            "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1,9 +1,9 @@\n+x\n"
            "diff --git a/a b/tool.sh b/a b/tool.sh\nold mode 100644\nnew mode 100755\n"
        )
        self.assertEqual([f.path for f in files], ["a.py", "a b/tool.sh"])
        self.assertFalse(files[1].is_rename)
        self.assertEqual(files[0].additions, 1)

    def test_copy_is_a_new_file_not_a_rename(self):
        (file,) = parse_unified_diff(
            "diff --git a/src/base.py b/src/copy.py\nsimilarity index 100%\n"
            "copy from src/base.py\ncopy to src/copy.py\n"
        )
        self.assertTrue(file.is_new)
        self.assertFalse(file.is_rename)
        self.assertEqual((file.old_path, file.path), ("src/base.py", "src/copy.py"))

    def test_unsupported_ranges_are_reported_without_echoing_input(self):
        for header in ("@@ -1 +" + "9" * 5000 + " @@", "@@ malformed @@", "@@@ -1 -1 +1 @@@"):
            with self.assertRaisesRegex(DiffError, "^invalid or unsupported unified diff hunk$"):
                parse_unified_diff(f"--- a/test.py\n+++ b/test.py\n{header}\n+bad\n")


if __name__ == "__main__":
    unittest.main()
