"""Turn an English prep document into a Korean-English term CSV."""

import argparse
import csv
import io
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence

DEFAULT_MODEL_URL = "http://127.0.0.1:17434/v1"
DEFAULT_MODEL_NAME = "gemma3:4b"

MODEL_URL = os.environ.get("MODEL_URL", DEFAULT_MODEL_URL)
MODEL_NAME = os.environ.get("MODEL_NAME", DEFAULT_MODEL_NAME)
MODEL_TIMEOUT = 120

FIELDNAMES = ("english_term", "korean_translation", "context")

SYSTEM_PROMPT = (
    "You are a glossary assistant for Korean-English conference interpreters. "
    "Follow the requested output format exactly."
)

UNEXPECTED_TERM_LIST = (
    "model returned an unexpected term list "
    "(expected a JSON array of objects with string fields)"
)


class InputError(Exception):
    """A problem with the input file that should be shown without a traceback."""


class ModelError(Exception):
    """A model-server failure that should be shown without a traceback."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="glossary.py",
        description=(
            "Read an English prep document and print a CSV of key terms "
            "with Korean translations."
        ),
    )
    parser.add_argument("input", type=Path, help="path to an English .txt file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="write the CSV to this file instead of stdout",
    )
    return parser


def read_document(path: Path) -> str:
    if not path.exists():
        raise InputError(f"file not found: {path}")
    if not path.is_file():
        raise InputError(f"not a file: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise InputError(f"file is not valid UTF-8: {path}") from None
    except OSError as exc:
        detail = exc.strerror or str(exc)
        raise InputError(f"cannot read file: {path}: {detail}") from None
    if not text.strip():
        raise InputError(f"file is empty: {path}")
    return text


def build_prompt(text: str) -> str:
    return (
        "Extract up to 25 key terms from the English document below. "
        "Choose terms that matter most for Korean-English interpreting, and "
        "only include terms that appear in the document. For each term, give a "
        "natural Korean translation and a verbatim source excerpt of at most "
        "120 characters. Rank the terms by importance. Return only a JSON "
        "array of objects with exactly these string keys: "
        '"english_term", "korean_translation", "context". '
        "Do not include prose or Markdown fences.\n\n"
        "Document:\n"
        f"{text}"
    )


def _strip_code_fences(content: str) -> str:
    text = content.strip()
    if not text.startswith("```"):
        return text
    lines = text.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip().startswith("```"):
        lines = lines[:-1]
    return "\n".join(lines).strip()


def parse_terms(content: str) -> List[Dict[str, str]]:
    text = _strip_code_fences(content)
    if not text:
        raise ModelError("model returned an empty response")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise ModelError("model returned invalid JSON") from None
    if not isinstance(data, list):
        raise ModelError(UNEXPECTED_TERM_LIST)

    rows: List[Dict[str, str]] = []
    for item in data:
        if not isinstance(item, dict):
            raise ModelError(UNEXPECTED_TERM_LIST)
        row: Dict[str, str] = {}
        for name in FIELDNAMES:
            value = item.get(name)
            if not isinstance(value, str):
                raise ModelError(UNEXPECTED_TERM_LIST)
            row[name] = value
        rows.append(row)
    return rows


def request_terms(text: str) -> List[Dict[str, str]]:
    url = MODEL_URL.rstrip("/") + "/chat/completions"
    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(text)},
        ],
        "temperature": 0,
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=MODEL_TIMEOUT) as response:
            status = getattr(response, "status", 200)
            body = response.read()
    except urllib.error.HTTPError as exc:
        raise ModelError(
            f"model server returned HTTP {exc.code} for {url}"
        ) from None
    except TimeoutError:
        raise ModelError(
            f"model server timed out after {MODEL_TIMEOUT} seconds: {url}"
        ) from None
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise ModelError(
                f"model server timed out after {MODEL_TIMEOUT} seconds: {url}"
            ) from None
        raise ModelError(
            f"cannot reach model server at {url}: {exc.reason}"
        ) from None

    if status != 200:
        raise ModelError(f"model server returned HTTP {status} for {url}")

    try:
        response_data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ModelError("model server returned invalid JSON") from None
    if not isinstance(response_data, dict):
        raise ModelError("model server returned an unexpected response")

    choices = response_data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ModelError("model server response is missing choices")
    first = choices[0]
    if not isinstance(first, dict):
        raise ModelError("model server returned an unexpected response")
    message = first.get("message")
    if not isinstance(message, dict):
        raise ModelError("model server returned an unexpected response")
    content = message.get("content")
    if not isinstance(content, str):
        raise ModelError("model server response is missing content")

    return parse_terms(content)


def extract_terms(text: str) -> List[Dict[str, str]]:
    """Return glossary rows for *text* from the local OpenAI-compatible model."""
    return request_terms(text)


def write_csv(
    rows: Iterable[Mapping[str, str]], output: Optional[Path] = None
) -> None:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=FIELDNAMES, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({name: row.get(name, "") for name in FIELDNAMES})

    data = buffer.getvalue()
    if output is None:
        sys.stdout.write(data)
        return
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        handle.write(data)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        text = read_document(args.input)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        terms = extract_terms(text)
    except ModelError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    try:
        write_csv(terms, args.output)
    except (OSError, UnicodeError) as exc:
        detail = getattr(exc, "strerror", None) or str(exc)
        print(f"error: cannot write output: {detail}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
