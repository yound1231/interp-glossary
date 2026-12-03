# SPEC: interp-glossary v0.1

## Problem

Freelance Korean–English interpreters waste prep time before every assignment
turning English briefing notes, scripts, and slides into a working term list.
Doing it by hand is slow, and pasting confidential prep material into a cloud
LLM is often not acceptable.

## Target user

A freelance Korean–English interpreter who:

- works from the terminal and already runs a local model,
- prepares from English `.txt` documents,
- needs a fast first-pass glossary to review and edit, not a polished product.

## v0.1 features (3)

1. **Extract terms.** Read one English `.txt` prep document and ask the local
   model for up to 25 key terms, each with a Korean translation and a short
   verbatim source excerpt.
2. **Emit CSV.** Write `english_term,korean_translation,context` to stdout, or
   to a file with `-o FILE`.
3. **Fail clearly.** Missing file, empty file, unreachable model server, HTTP
   error, or malformed model output prints one clear error line to stderr and
   exits nonzero — never a traceback.

## Behavior contract

- Input: one UTF-8 `.txt` file. Only the first 12,000 characters are sent; when
  truncating, print a warning to stderr.
- The prompt asks for terms that actually appear in the text, ranked by
  importance for interpreting, with a verbatim excerpt of at most 120 characters
  per term.
- CSV columns, in order: `english_term`, `korean_translation`, `context`.
- `-o FILE` writes UTF-8 with a BOM (Excel-friendly) and overwrites an existing
  file; stdout stays plain UTF-8.
- Term order follows the model's output (roughly importance); duplicates are
  removed case-insensitively.
- Environment: `MODEL_URL` (default `http://127.0.0.1:17434/v1`),
  `MODEL_NAME` (default `gemma3:4b`). No `.env` auto-loading.
- One model request per run, `temperature: 0`, 120-second timeout, no retry.
- Exit codes: `0` success, `2` usage/input error, `1` model/network/output error.

## Out of scope for v0.1

- PDF, DOCX, PPTX, HTML, or OCR input; multiple files or batch mode.
- Chunking or summarizing documents longer than the 12,000-character cap.
- Saving or reusing glossaries across jobs, editing terms, or a remote/hosted
  web UI. The optional local one-page UI (`src/web.py`) is in scope.
- Language pairs other than Korean–English.
- Cloud APIs, authentication, API keys, or sending data off-machine.
- Automatic retry, streaming output, token counting, or prompt-tuning flags.
- Verifying that every excerpt is truly verbatim (manual spot-check for now).
- Automatic `.env` loading or config files; only environment variables are read.
- PyPI packaging, CI, linting config, or tests that require network access.

## Tech stack

- Python 3.9+ standard library only: `argparse`, `csv`, `json`, `urllib.request`,
  `pathlib`, `sys`, `os`.
- CLI: `src/glossary.py`. Optional local web UI: `src/web.py` (`http.server`).
- Model: any OpenAI-compatible `POST {MODEL_URL}/chat/completions`, specifically
  llmman serving `gemma3:4b`.
- Optional packaging: `Containerfile` based on `python:3-alpine` (client only;
  the model server runs on the host).

## How to run

Prerequisites:

1. Python 3.9 or newer; no packages to install.
2. llmman running with `gemma3:4b`, exposing an OpenAI-compatible endpoint
   (default assumed: `http://127.0.0.1:17434/v1`).

```sh
# Defaults work if llmman is on the default address and model.
python3 src/glossary.py prep.txt
python3 src/glossary.py prep.txt -o glossary.csv

# Override when needed.
MODEL_URL=http://127.0.0.1:17434/v1 \
MODEL_NAME=gemma3:4b \
python3 src/glossary.py prep.txt
```

Optional web UI:

```sh
python3 src/web.py
# open http://127.0.0.1:8080
```

`.env.example` documents the two variables but is not loaded by the script.
Export them in the shell or source a local `.env`:

```sh
cp .env.example .env
set -a; . ./.env; set +a
```

Example output:

```csv
english_term,korean_translation,context
tariff,관세,"The new tariff applies to imported steel."
```

## How to test

Automated tests mock `urllib.request.urlopen`, so no model server or network is
needed:

```sh
python3 -m unittest discover -s tests -v
```

Manual checklist:

1. Happy path against a real llmman + `gemma3:4b`; spot-check 3 rows against
   the source and confirm Korean renders correctly.
2. Missing file → clear error, exit 2.
3. Empty file → clear error, exit 2.
4. Model server stopped (`MODEL_URL=http://127.0.0.1:1/v1`) → clear error, exit 1.
5. `-o out.csv` → file exists, starts with `EF BB BF` (`xxd -l 3 out.csv`),
   Korean intact; stdout mode has no BOM.
6. Over-12,000-character file → truncation warning on stderr, run still succeeds.

Container (optional):

```sh
podman build -t interp-glossary .
podman run --rm -v "$PWD:/work:ro" \
  -e MODEL_URL=http://host.containers.internal:17434/v1 \
  interp-glossary /work/prep.txt
```

## Acceptance criteria

- [ ] Reads a `.txt` file and prints a valid CSV with the three required columns.
- [ ] `-o FILE` saves the same CSV instead of printing it.
- [ ] All four error classes (missing, empty, unreachable, malformed output)
      produce one readable stderr line, no traceback, and the documented exit code.
- [ ] No secrets or hardcoded server addresses beyond the documented defaults.
- [ ] `python3 -m unittest discover -s tests -v` passes offline.
