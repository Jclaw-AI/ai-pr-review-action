import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import review  # noqa: E402

DIFF = """diff --git a/.github/app.py b/.github/app.py
index 111..222 100644
--- a/.github/app.py
+++ b/.github/app.py
@@ -1,4 +1,5 @@ def main():
 import os
-print("old")
+print("new")
+print("added")
 x = 1
 y = 2
diff --git a/gone.txt b/gone.txt
deleted file mode 100644
--- a/gone.txt
+++ /dev/null
@@ -1 +0,0 @@
-bye
diff --git a/new.md b/new.md
new file mode 100644
--- /dev/null
+++ b/new.md
@@ -0,0 +1,2 @@
+# Title
+text
\\ No newline at end of file
"""


class ParseDiff(unittest.TestCase):
    def test_files_and_line_numbers(self):
        files = review.parse_diff(DIFF)
        self.assertEqual([f.path for f in files], [".github/app.py", "new.md"])
        self.assertEqual(files[0].commentable, {1, 2, 3, 4, 5})
        self.assertEqual(files[1].commentable, {1, 2})
        self.assertIn("    2 + print(\"new\")", files[0].lines)
        self.assertIn("      - print(\"old\")", files[0].lines)

    def test_exclude(self):
        self.assertTrue(review.excluded("web/package-lock.json", ["package-lock.json"]))
        self.assertTrue(review.excluded("dist/app.js", ["dist/*"]))
        self.assertTrue(review.excluded("dist/js/app.js", ["dist/*"]))
        self.assertTrue(review.excluded("api/poetry.lock", ["*.lock"]))
        self.assertTrue(review.excluded("docs/guide/intro.md", ["docs/**"]))
        self.assertFalse(review.excluded("src/app.js", ["dist/*", "*.lock"]))
        self.assertFalse(review.excluded("src/dist/app.js", ["dist/*"]))

    def test_prompt_truncates_at_file_boundary(self):
        files = review.parse_diff(DIFF)
        text, skipped, partial = review.build_prompt(files, max_chars=150)
        self.assertIn("### .github/app.py", text)
        self.assertEqual((skipped, partial), (["new.md"], []))

    def test_prompt_cuts_an_oversized_first_file(self):
        files = review.parse_diff(DIFF)
        text, skipped, partial = review.build_prompt(files, max_chars=60)
        self.assertLessEqual(len(text), 60 + len("...\n"))
        self.assertTrue(text.startswith("### .github/app.py\n"))
        self.assertEqual((skipped, partial), (["new.md"], [".github/app.py"]))

    def test_everything_fits(self):
        text, skipped, partial = review.build_prompt(review.parse_diff(DIFF), max_chars=10000)
        self.assertIn("### new.md", text)
        self.assertEqual((skipped, partial), ([], []))

    def test_added_line_that_looks_like_a_header(self):
        diff = ("diff --git a/notes.md b/notes.md\n--- a/notes.md\n+++ b/notes.md\n"
                "@@ -1,1 +1,3 @@\n keep\n+++ not a header\n+--- nor this\n")
        files = review.parse_diff(diff)
        self.assertEqual([f.path for f in files], ["notes.md"])
        self.assertEqual(files[0].commentable, {1, 2, 3})

    def test_quoted_non_ascii_path(self):
        diff = ('diff --git "a/\\346\\227\\245\\346\\234\\254.md" "b/\\346\\227\\245\\346\\234\\254.md"\n'
                '--- "a/\\346\\227\\245\\346\\234\\254.md"\n+++ "b/\\346\\227\\245\\346\\234\\254.md"\n'
                "@@ -0,0 +1 @@\n+x\n"
                "diff --git a/my file.txt b/my file.txt\n--- a/my file.txt\t\n+++ b/my file.txt\t\n@@ -0,0 +1 @@\n+y\n")
        self.assertEqual([f.path for f in review.parse_diff(diff)], ["日本.md", "my file.txt"])


class Answer(unittest.TestCase):
    def test_fenced_json(self):
        data = review.parse_answer('Here you go:\n```json\n{"findings": [], "summary": "ok"}\n```')
        self.assertEqual(data["summary"], "ok")

    def test_not_json(self):
        with self.assertRaises(ValueError):
            review.parse_answer("no json here")

    def test_clean_findings(self):
        files = review.parse_diff(DIFF)
        data = {"findings": [
            {"path": "./.github/app.py", "start_line": 3, "end_line": 2, "priority": 1, "title": "t", "body": "b"},
            {"path": "unknown.py", "start_line": 1, "end_line": 1, "priority": 0, "title": "t", "body": "b"},
            {"path": "new.md", "start_line": 1, "end_line": 1, "priority": 2, "title": "s", "body": "b"},
            {"path": "new.md", "start_line": "x", "priority": 0, "title": "bad", "body": "b"},
            {"path": "new.md", "start_line": 2, "priority": 0, "title": "crit", "body": "b"},
            {"path": "new.md", "start_line": 1, "priority": "P1", "title": "p-prefixed", "body": "b"},
        ]}
        found = review.clean_findings(data, files, max_priority=1)
        self.assertEqual([(f.path, f.start, f.end, f.priority) for f in found],
                         [("new.md", 2, 2, 0), (".github/app.py", 2, 3, 1), ("new.md", 1, 1, 1)])

    def test_place(self):
        files = review.parse_diff(DIFF)
        multi = review.Finding(".github/app.py", 2, 3, 1, "t", "b")
        self.assertEqual(review.place(multi, files),
                         {"path": ".github/app.py", "line": 3, "side": "RIGHT", "start_line": 2, "start_side": "RIGHT"})
        outside = review.Finding(".github/app.py", 40, 41, 1, "t", "b")
        self.assertIsNone(review.place(outside, files))


class Body(unittest.TestCase):
    def test_marker_and_languages(self):
        f = review.Finding("a.py", 1, 1, 0, "Bug", "detail")
        for lang, t in review.TEXT.items():
            body = review.review_body(t, "sum", [f], [f], ["big.py"], "abc123")
            self.assertIn("<!-- ai-pr-review head:abc123 -->", body)
            self.assertIn("`big.py`", body)
            self.assertEqual(review.p0_count(body), 1)
        self.assertEqual(review.p0_count(review.review_body(review.TEXT["ja"], "", [], [], [], "abc")), 0)
        self.assertEqual(review.p0_count("written by an older version"), 0)


class Fork(unittest.TestCase):
    def test_is_fork(self):
        same = {"head": {"repo": {"full_name": "o/r"}}, "base": {"repo": {"full_name": "o/r"}}}
        fork = {"head": {"repo": {"full_name": "someone/r"}}, "base": {"repo": {"full_name": "o/r"}}}
        deleted = {"head": {"repo": None}, "base": {"repo": {"full_name": "o/r"}}}
        self.assertFalse(review.is_fork(same))
        self.assertTrue(review.is_fork(fork))
        self.assertTrue(review.is_fork(deleted))


class Config(unittest.TestCase):
    def test_defaults(self):
        env = {"INPUT_API_FORMAT": "anthropic", "INPUT_EXCLUDE": "a,b\nc"}
        old = dict(os.environ)
        try:
            os.environ.update(env)
            cfg = review.config()
        finally:
            os.environ.clear()
            os.environ.update(old)
        self.assertEqual(cfg["base_url"], "https://api.anthropic.com")
        self.assertEqual(cfg["exclude"], ["a", "b", "c"])
        self.assertEqual(cfg["language"], "ja")


if __name__ == "__main__":
    unittest.main()
