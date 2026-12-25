"""Run with python -m unittest -v. No repository or network required."""
import unittest
from unittest.mock import patch, MagicMock

from analyze import collect, parse_log, render, safe_csv, summarize

SHA = b"a" * 40
ONE = b"\0" + SHA + b"\0" + b"1704067199\0Alice\0"
TWO = b"\0" + b"b" * 40 + b"\0" + b"1706745600\0Alice\0"


class AnalyzerTests(unittest.TestCase):
    def test_tab_newline_and_utf8(self):
        path = "目录/a\tb\nc.py"
        _, files = parse_log(ONE + b"\n2\t1\t" + path.encode() + b"\0")
        self.assertEqual(files.path[0], path)

    def test_rename_new_path(self):
        _, files = parse_log(ONE + b"\n0\t0\t\0old\0new\0")
        self.assertEqual(files.path.tolist(), ["new"])

    def test_truncated_rename(self):
        with self.assertRaises(ValueError):
            parse_log(ONE + b"\n0\t0\t\0old\0")

    def test_binary_counts(self):
        detail, _ = summarize(*parse_log(ONE + b"\n-\t-\tb.png\0"))
        self.assertEqual(detail.loc[0, ["added", "removed", "binary"]].tolist(), [0, 0, 1])

    def test_utc_gap(self):
        detail, monthly = summarize(*parse_log(ONE + TWO))
        self.assertEqual(detail.date.tolist(), ["2023-12-31", "2024-02-01"])
        self.assertEqual(monthly.commits.tolist(), [1, 0, 1])
        self.assertEqual(monthly.added.sum(), 0)

    def test_files_do_not_multiply_commits(self):
        raw = ONE + b"\n8\t1\ta.py\0" + b"7\t0\tb.py\0" + TWO
        detail, monthly = summarize(*parse_log(raw))
        self.assertEqual(len(detail), 2)
        self.assertEqual(monthly.added.sum(), 15)
        self.assertEqual(monthly.removed.sum(), 1)
        self.assertEqual(monthly.commits.sum(), 2)

    def test_duplicate_author(self):
        _, monthly = summarize(*parse_log(ONE + TWO.replace(b"1706745600", b"1704067198")))
        self.assertEqual(monthly.authors.tolist(), [1])

    def test_empty(self):
        with self.assertRaises(ValueError):
            summarize(*parse_log(b""))

    @patch("analyze.git", return_value=b"true\n")
    def test_reject_shallow(self, git):
        with self.assertRaisesRegex(ValueError, "浅克隆"):
            collect(".", "HEAD")

    def test_html_escape(self):
        out = MagicMock()
        render({"name": "</script><b>"}, out)
        page = (out / "index.html").write_text.call_args.args[0]
        self.assertNotIn("</script><b>", page)
        self.assertIn(r"\u003c/script>", page)

    def test_escape_csv(self):
        from io import StringIO
        buf = StringIO()
        h, _ = parse_log(ONE.replace(b"Alice", b"=1+1"))
        safe_csv(h, buf)
        self.assertIn("'=1+1", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
