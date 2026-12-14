import unittest

from reviewhawk.diff import parse_unified_diff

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


if __name__ == "__main__":
    unittest.main()
