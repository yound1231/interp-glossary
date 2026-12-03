**Freelance Korean–English interpreters** waste time on **building term glossaries from prep materials before every job**. The smallest version is **a command** that **reads an English prep document and outputs a CSV of key terms with Korean translations**.

## What it does

`interp-glossary` reads one English `.txt` prep document and asks a local model
(llmman serving `gemma3:4b`) for up to 25 key terms with Korean translations and
short source excerpts. It prints a CSV to stdout or saves it with `-o`.

Status: v0.1 is in progress. See [SPEC.md](SPEC.md) for scope and
[AGENTS.md](AGENTS.md) for contribution constraints.

## Prerequisites

- Python 3.9 or newer. The script uses only the standard library.
- llmman installed, with the `gemma3:4b` model available. Check with
  `llmman list`.
- The model server reachable at `http://127.0.0.1:17434/v1` (the default).

## Start llmman

In one terminal, start the local server and leave it running:

```sh
llmman serve gemma3:4b
```

`llmman serve` binds `127.0.0.1:17434` by default and exposes OpenAI-compatible
APIs under `/v1`. The first start may take a moment while the model loads.

Alternatively, `llmman run gemma3:4b "hi"` starts the server in the background.

## Run the tool

In a second terminal:

```sh
python3 src/glossary.py tests/fixtures/demo.txt
python3 src/glossary.py tests/fixtures/demo.txt -o glossary.csv
```

Without `-o`, the CSV is printed to stdout. With `-o`, it is written to that file,
overwriting an existing file. `-o` writes UTF-8 with a BOM so Excel opens Korean
correctly; stdout is plain UTF-8.

## Web UI

The optional one-page web UI uses the same `MODEL_URL` and `MODEL_NAME` settings.
Keep llmman running as above, then start the web server:

```sh
python3 src/web.py
```

Open <http://127.0.0.1:8080>. Paste English prep text, click **Make glossary**,
review the table, and click **Download CSV** to save a UTF-8 CSV with a BOM.
Empty input and model-server errors are shown on the page. The web server only
listens on `127.0.0.1`.

## Example input

`tests/fixtures/demo.txt`:

```text
The minister will discuss the new tariff and supply-chain rules with delegates.
A brief press conference is expected after the session.
```

## Example output

Output from the command above:

```csv
english_term,korean_translation,context
tariff,관세,The minister will discuss the new tariff and supply-chain rules.
supply-chain,공급망,The minister will discuss the new tariff and supply-chain rules.
rules,규칙,The minister will discuss the new tariff and supply-chain rules.
delegates,대표,The minister will discuss the new tariff and supply-chain rules with delegates.
press conference,기자회견,A brief press conference is expected after the session.
session,회의,A brief press conference is expected after the session.
```

## Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `MODEL_URL` | `http://127.0.0.1:17434/v1` | OpenAI-compatible base URL. |
| `MODEL_NAME` | `gemma3:4b` | Model name sent to `/chat/completions`. |

The script reads these variables at startup. `.env.example` documents them but
is not loaded automatically. To use a local `.env` file:

```sh
cp .env.example .env
set -a; . ./.env; set +a
```

## Exit codes

- `0`: success.
- `2`: usage or input error, such as a missing or empty file.
- `1`: model, network, or output error.

## Testing

```sh
python3 -m unittest discover -s tests -v
```

Tests mock `urllib.request.urlopen`; no model server or network is needed.
