import io
import json
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import glossary  # noqa: E402


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "demo.txt"
HEADER = "english_term,korean_translation,context\n"
MODEL_ENDPOINT = "http://model.test/v1/chat/completions"

ROWS = [
    {
        "english_term": "tariff",
        "korean_translation": "관세",
        "context": "The minister will discuss the new tariff.",
    }
]


class FakeResponse(io.BytesIO):
    def __init__(self, body: bytes, status: int = 200):
        super().__init__(body)
        self.status = status


def model_response(content: str, status: int = 200) -> FakeResponse:
    body = json.dumps(
        {"choices": [{"message": {"role": "assistant", "content": content}}]}
    ).encode("utf-8")
    return FakeResponse(body, status=status)


def raw_model_response(payload: dict, status: int = 200) -> FakeResponse:
    return FakeResponse(json.dumps(payload).encode("utf-8"), status=status)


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
        with mock.patch(
            "urllib.request.urlopen", return_value=model_response("[]")
        ):
            code, stdout, stderr = self.run_main([str(FIXTURE)])
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertEqual(stdout, HEADER)
        self.assertFalse(stdout.startswith("\ufeff"))

    def test_output_file_has_bom_and_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out.csv"
            output.write_text("old contents", encoding="utf-8")
            with mock.patch(
                "urllib.request.urlopen", return_value=model_response("[]")
            ):
                code, stdout, stderr = self.run_main(
                    [str(FIXTURE), "-o", str(output)]
                )
            raw = output.read_bytes()
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "")
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(raw.decode("utf-8-sig"), HEADER)

    def test_model_failure_is_reported_once(self):
        error = urllib.error.HTTPError(
            MODEL_ENDPOINT, 500, "Server Error", None, None
        )
        with mock.patch("urllib.request.urlopen", side_effect=error):
            code, stdout, stderr = self.run_main([str(FIXTURE)])
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assert_single_error(stderr, "HTTP 500")


class GlossaryModelTests(unittest.TestCase):
    def test_request_and_successful_parse(self):
        with mock.patch.object(
            glossary, "MODEL_URL", "http://model.test/v1"
        ), mock.patch.object(
            glossary, "MODEL_NAME", "test-model"
        ), mock.patch(
            "urllib.request.urlopen",
            return_value=model_response(json.dumps(ROWS)),
        ) as urlopen:
            terms = glossary.extract_terms(
                "The minister will discuss the new tariff."
            )

        self.assertEqual(terms, ROWS)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, MODEL_ENDPOINT)
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 120)

        body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(body["model"], "test-model")
        self.assertEqual(body["temperature"], 0)
        self.assertEqual(body["messages"][0]["role"], "system")
        self.assertIn(
            "The minister will discuss the new tariff.",
            body["messages"][1]["content"],
        )
        self.assertIsNone(request.get_header("Authorization"))

    def test_build_prompt_includes_rules_and_document(self):
        prompt = glossary.build_prompt(
            "The minister will discuss the new tariff."
        )
        self.assertIn("The minister will discuss the new tariff.", prompt)
        self.assertIn("25", prompt)
        self.assertIn("120", prompt)
        self.assertIn("JSON array", prompt)

    def test_fenced_json_is_accepted(self):
        content = "```json\n" + json.dumps(ROWS) + "\n```"
        with mock.patch(
            "urllib.request.urlopen", return_value=model_response(content)
        ):
            self.assertEqual(glossary.extract_terms("text"), ROWS)

    def test_empty_array_is_allowed(self):
        with mock.patch(
            "urllib.request.urlopen", return_value=model_response("[]")
        ):
            self.assertEqual(glossary.extract_terms("text"), [])

    def test_http_error(self):
        error = urllib.error.HTTPError(
            MODEL_ENDPOINT, 503, "Unavailable", None, None
        )
        with mock.patch("urllib.request.urlopen", side_effect=error):
            with self.assertRaises(glossary.ModelError) as raised:
                glossary.extract_terms("text")
        self.assertIn("HTTP 503", str(raised.exception))

    def test_non_200_status_without_exception(self):
        with mock.patch(
            "urllib.request.urlopen",
            return_value=raw_model_response({"choices": []}, status=500),
        ):
            with self.assertRaises(glossary.ModelError) as raised:
                glossary.extract_terms("text")
        self.assertIn("HTTP 500", str(raised.exception))

    def test_connection_refused(self):
        error = urllib.error.URLError(
            ConnectionRefusedError(61, "Connection refused")
        )
        with mock.patch("urllib.request.urlopen", side_effect=error):
            with self.assertRaises(glossary.ModelError) as raised:
                glossary.extract_terms("text")
        self.assertIn("cannot reach model server", str(raised.exception))

    def test_timeout(self):
        with mock.patch(
            "urllib.request.urlopen", side_effect=TimeoutError("timed out")
        ):
            with self.assertRaises(glossary.ModelError) as raised:
                glossary.extract_terms("text")
        self.assertIn("timed out after 120 seconds", str(raised.exception))

    def test_timeout_wrapped_in_url_error(self):
        error = urllib.error.URLError(TimeoutError("timed out"))
        with mock.patch("urllib.request.urlopen", side_effect=error):
            with self.assertRaises(glossary.ModelError) as raised:
                glossary.extract_terms("text")
        self.assertIn("timed out after 120 seconds", str(raised.exception))

    def test_empty_choices(self):
        with mock.patch(
            "urllib.request.urlopen",
            return_value=raw_model_response({"choices": []}),
        ):
            with self.assertRaises(glossary.ModelError) as raised:
                glossary.extract_terms("text")
        self.assertIn("missing choices", str(raised.exception))

    def test_missing_content(self):
        with mock.patch(
            "urllib.request.urlopen",
            return_value=raw_model_response(
                {"choices": [{"message": {"role": "assistant"}}]}
            ),
        ):
            with self.assertRaises(glossary.ModelError) as raised:
                glossary.extract_terms("text")
        self.assertIn("missing content", str(raised.exception))

    def test_empty_content(self):
        with mock.patch(
            "urllib.request.urlopen", return_value=model_response("")
        ):
            with self.assertRaises(glossary.ModelError) as raised:
                glossary.extract_terms("text")
        self.assertIn("empty response", str(raised.exception))

    def test_invalid_model_json(self):
        with mock.patch(
            "urllib.request.urlopen", return_value=model_response("not json")
        ):
            with self.assertRaises(glossary.ModelError) as raised:
                glossary.extract_terms("text")
        self.assertIn("invalid JSON", str(raised.exception))

    def test_invalid_server_json(self):
        with mock.patch(
            "urllib.request.urlopen",
            return_value=FakeResponse(b"not json"),
        ):
            with self.assertRaises(glossary.ModelError) as raised:
                glossary.extract_terms("text")
        self.assertIn("model server returned invalid JSON", str(raised.exception))

    def test_wrong_shape(self):
        contents = (
            '{"english_term": "tariff"}',
            '[{"english_term": "tariff"}]',
            '[{"english_term": 1, "korean_translation": "관세", "context": "x"}]',
        )
        for content in contents:
            with self.subTest(content=content):
                with mock.patch(
                    "urllib.request.urlopen",
                    return_value=model_response(content),
                ):
                    with self.assertRaises(glossary.ModelError) as raised:
                        glossary.extract_terms("text")
                self.assertIn("unexpected term list", str(raised.exception))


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
