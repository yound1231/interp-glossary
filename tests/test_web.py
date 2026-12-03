import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import glossary  # noqa: E402
import web  # noqa: E402


ROWS = [
    {
        "english_term": "tariff",
        "korean_translation": "관세",
        "context": "The minister will discuss the new tariff.",
    }
]


class WebHelperTests(unittest.TestCase):
    def test_csv_text_has_bom_and_reuses_cli_format(self):
        data = web.csv_text(ROWS)
        self.assertTrue(data.startswith("\ufeff"))
        self.assertEqual(
            data[1:],
            "english_term,korean_translation,context\n"
            "tariff,관세,The minister will discuss the new tariff.\n",
        )

    def test_empty_text_returns_a_clear_error(self):
        status, payload = web.glossary_payload("  \n\t")
        self.assertEqual(status, 400)
        self.assertIn("paste", payload["error"].lower())

    def test_model_error_returns_a_clear_error(self):
        with mock.patch.object(
            glossary,
            "extract_terms",
            side_effect=glossary.ModelError(
                "cannot reach model server at http://127.0.0.1:17434/v1"
            ),
        ):
            status, payload = web.glossary_payload("Some English text.")
        self.assertEqual(status, 502)
        self.assertIn("cannot reach model server", payload["error"])

    def test_success_returns_rows_and_csv(self):
        with mock.patch.object(glossary, "extract_terms", return_value=ROWS):
            status, payload = web.glossary_payload("Some English text.")
        self.assertEqual(status, 200)
        self.assertEqual(payload["rows"], ROWS)
        self.assertTrue(payload["csv"].startswith("\ufeff"))

    def test_page_has_required_controls(self):
        for marker in (
            'id="prep"',
            "Make glossary",
            "Download CSV",
            "english_term",
            "korean_translation",
            "context",
            "/api/glossary",
        ):
            self.assertIn(marker, web.PAGE)


if __name__ == "__main__":
    unittest.main()
