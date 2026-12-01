# AGENTS.md

## Project

`interp-glossary` is one small Python script that turns an English prep document
into a Korean–English term CSV using a local OpenAI-compatible model.

## Non-negotiables

- Python 3 standard library only. Do not add pip packages, `requirements.txt`,
  virtualenvs, or frameworks.
- Keep one runtime script: `src/glossary.py`. Tests may live in `tests/` and
  use `unittest` only.
- No secrets in the repo: no API keys, tokens, credentials, `.env` files, or
  private documents. Configuration comes from `MODEL_URL` / `MODEL_NAME`.
- `.env` is local only and gitignored. Commit only `.env.example`, with
  placeholder values and no secrets.
- Do not hardcode a model address other than the documented defaults.
- Keep changes inside the current issue. No drive-by refactors, renames, or
  formatting of unrelated code.
- Explain every command before running it: what it does, whether it touches the
  network or files, and what output to expect. Ask before destructive commands.
- Ask before changing: the CSV schema, exit codes, CLI flags, scope, or
  dependencies.
- Never commit generated `.csv` files, `__pycache__/`, virtualenvs, or model files.

## Behavior rules

- Print one clear error line to stderr for user-facing failures. Never expose a
  traceback for expected errors (missing file, empty file, network failure, bad
  model output).
- Exit codes: `0` success, `2` usage/input, `1` model/network/output failure.
- Use the `csv` module for output; never hand-roll quoting. Preserve UTF-8 Korean.
- Read input with an explicit UTF-8 decode and a clear error on failure.
- Model calls must go through `MODEL_URL` / `MODEL_NAME` and must set a timeout.
  Do not send an API key or other credentials.
- Do not add `.env` auto-loading; read environment variables only.
- Prefer small named functions (`read_document`, `build_prompt`, `request_terms`,
  `parse_terms`, `write_csv`, `main`) so tests can exercise them directly.

## Workflow

- One issue per PR; keep each PR reviewable in one sitting.
- Run `python3 -m unittest discover -s tests -v` before committing.
- Add or update tests whenever behavior changes. Tests must mock
  `urllib.request.urlopen`; they must not call a real model or require network.
- If implementation must diverge from `SPEC.md`, update `SPEC.md` in the same PR.
- Read files before overwriting them, and check `git status` before deleting
  anything you did not create.
