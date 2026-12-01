"""Turn an English prep document into a Korean-English term CSV."""

import argparse
import csv
import io
import os
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence

DEFAULT_MODEL_URL = "http://127.0.0.1:17434/v1"
DEFAULT_MODEL_NAME = "gemma3:4b"

MODEL_URL = os.environ.get("MODEL_URL", DEFAULT_MODEL_URL)
MODEL_NAME = os.environ.get("MODEL_NAME", DEFAULT_MODEL_NAME)

FIELDNAMES = ("english_term", "korean_translation", "context")


class InputError(Exception):
    """A problem with the input file that should be shown without a traceback."""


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


def extract_terms(text: str) -> List[Dict[str, str]]:
    """Return the glossary rows for *text*.

    TODO(#3): call the local OpenAI-compatible model and parse its JSON reply.
    """
    return []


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

    terms = extract_terms(text)

    try:
        write_csv(terms, args.output)
    except (OSError, UnicodeError) as exc:
        detail = getattr(exc, "strerror", None) or str(exc)
        print(f"error: cannot write output: {detail}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
