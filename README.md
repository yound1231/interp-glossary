**Freelance Korean–English interpreters** waste time on **building term glossaries from prep materials before every job**. The smallest version is **a command** that **reads an English prep document and outputs a CSV of key terms with Korean translations**.

## What it does

`interp-glossary` reads one English `.txt` prep document and asks a local model
(llmman serving `gemma3:4b`) for up to 25 key terms with Korean translations and
short source excerpts. It prints a CSV to stdout or saves it with `-o`.

Status: v0.1 is in progress. See [SPEC.md](SPEC.md) for scope and
[AGENTS.md](AGENTS.md) for contribution constraints.

## Quick start

Requires Python 3.9+ (standard library only) and a running OpenAI-compatible
model endpoint.

```sh
export MODEL_URL=http://127.0.0.1:17434/v1   # default
export MODEL_NAME=gemma3:4b                  # default

python3 src/glossary.py prep.txt
python3 src/glossary.py prep.txt -o glossary.csv
```

`.env.example` documents the two variables but is not loaded automatically.
Copy it to `.env` and source it, or export the variables directly:

```sh
cp .env.example .env
set -a; . ./.env; set +a
```

## Output

```csv
english_term,korean_translation,context
tariff,관세,"The new tariff applies to imported steel."
```

`-o FILE` writes UTF-8 with a BOM so Excel opens Korean correctly. stdout is
plain UTF-8. An existing output file is overwritten.

Exit codes: `0` success, `2` usage/input error, `1` model/network/output error.

## Testing

```sh
python3 -m unittest discover -s tests -v
```

Tests mock `urllib.request.urlopen`; no model server or network is needed.
