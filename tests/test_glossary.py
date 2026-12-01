import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import glossary  # noqa: E402


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "demo.txt"
HEADER = "english_term,korean_translation,context\n"


class GlossaryCliTests(unittest.TestCase):
    def run_main(self, argv):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = glossary.main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def assert_single_error(self, stderr, text):
        lines = stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, stderr)
        self.assertIn(text, lines[0])
        self.assertNotIn("Traceback", stderr)

    def test_help_exits_zero(self):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as raised:
                glossary.main(["--help"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("usage:", stdout.getvalue())

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing.txt"
            code, _, stderr = self.run_main([str(path)])
        self.assertEqual(code, 2)
        self.assert_single_error(stderr, "file not found")

    def test_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, stderr = self.run_main([tmp])
        self.assertEqual(code, 2)
        self.assert_single_error(stderr, "not a file")

    def test_empty_and_whitespace_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, content in (("empty.txt", ""), ("blank.txt", " \n\t")):
                path = Path(tmp) / name
                path.write_text(content, encoding="utf-8")
                code, _, stderr = self.run_main([str(path)])
                self.assertEqual(code, 2)
                self.assert_single_error(stderr, "file is empty")

    def test_invalid_utf8_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.txt"
            path.write_bytes(b"\xff\xfe\x00")
            code, _, stderr = self.run_main([str(path)])
        self.assertEqual(code, 2)
        self.assert_single_error(stderr, "not valid UTF-8")

    def test_stdout_has_header_only_without_bom(self):
        code, stdout, stderr = self.run_main([str(FIXTURE)])
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertEqual(stdout, HEADER)
        self.assertFalse(stdout.startswith("\ufeff"))

    def test_output_file_has_bom_and_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out.csv"
            output.write_text("old contents", encoding="utf-8")
            code, stdout, stderr = self.run_main([str(FIXTURE), "-o", str(output)])
            raw = output.read_bytes()
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "")
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(raw.decode("utf-8-sig"), HEADER)


class WriteCsvTests(unittest.TestCase):
    def test_rows_use_exact_columns_and_quote_context(self):
        stdout = io.StringIO()
        rows = [
            {
                "english_term": "tariff",
                "korean_translation": "관세",
                "context": "The new tariff, which starts today, applies to steel.",
            }
        ]
        with redirect_stdout(stdout):
            glossary.write_csv(rows, None)
        self.assertEqual(
            stdout.getvalue(),
            "english_term,korean_translation,context\n"
            'tariff,관세,"The new tariff, which starts today, applies to steel."\n',
        )


if __name__ == "__main__":
    unittest.main()
