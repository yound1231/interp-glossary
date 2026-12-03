#!/usr/bin/env python3
"""Local one-page web UI for interp-glossary."""

import json
import sys
import tempfile
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Tuple

import glossary

HOST = "127.0.0.1"
PORT = 8080

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Interp Glossary</title>
<style>
  :root { color-scheme: light dark; }
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }
  main { max-width: 960px; margin: 0 auto; padding: 2rem 1rem 3rem; }
  h1 { margin: 0 0 0.25rem; }
  .subtitle { margin: 0 0 1.5rem; color: #666; }
  label { display: block; font-weight: 600; margin-bottom: 0.5rem; }
  textarea {
    width: 100%;
    box-sizing: border-box;
    min-height: 12rem;
    padding: 0.75rem;
    font: inherit;
    border: 1px solid #bbb;
    border-radius: 6px;
    resize: vertical;
  }
  .actions { display: flex; gap: 0.75rem; margin: 1rem 0; flex-wrap: wrap; }
  button {
    font: inherit;
    padding: 0.55rem 1rem;
    border-radius: 6px;
    border: 1px solid #333;
    background: #333;
    color: #fff;
    cursor: pointer;
  }
  button.secondary { background: transparent; color: inherit; }
  button:disabled { opacity: 0.6; cursor: wait; }
  #message { min-height: 1.5rem; margin: 0.5rem 0; }
  #message.error { color: #b00020; }
  #message.success { color: #1b6b3a; }
  table { width: 100%; border-collapse: collapse; margin-top: 1rem; }
  th, td {
    border: 1px solid #ccc;
    padding: 0.5rem 0.6rem;
    text-align: left;
    vertical-align: top;
  }
  th { background: rgba(127, 127, 127, 0.12); }
  td:last-child { width: 45%; }
  @media (prefers-color-scheme: dark) {
    body { background: #111; color: #eee; }
    .subtitle { color: #aaa; }
    textarea { background: #1b1b1b; color: #eee; border-color: #555; }
    button { background: #eee; color: #111; border-color: #eee; }
    button.secondary { background: transparent; color: #eee; border-color: #888; }
    th, td { border-color: #444; }
    #message.error { color: #ff8a9a; }
    #message.success { color: #7bdba0; }
  }
</style>
</head>
<body>
<main>
  <h1>Interp Glossary</h1>
  <p class="subtitle">Paste English prep text to extract key terms with Korean translations.</p>

  <label for="prep">English prep text</label>
  <textarea id="prep" placeholder="Paste the English prep document or notes here..."></textarea>

  <div class="actions">
    <button id="make" type="button">Make glossary</button>
    <button id="download" type="button" class="secondary" hidden>Download CSV</button>
  </div>

  <p id="message" role="status" aria-live="polite"></p>

  <table id="results" hidden>
    <thead>
      <tr>
        <th>English term</th>
        <th>Korean translation</th>
        <th>Context</th>
      </tr>
    </thead>
    <tbody></tbody>
  </table>
</main>
<script>
(() => {
  const textarea = document.getElementById("prep");
  const makeButton = document.getElementById("make");
  const downloadButton = document.getElementById("download");
  const message = document.getElementById("message");
  const results = document.getElementById("results");
  const tbody = results.querySelector("tbody");
  let csvText = "";

  function setMessage(text, kind) {
    message.textContent = text;
    message.className = kind || "";
  }

  function renderRows(rows) {
    tbody.replaceChildren();
    for (const row of rows) {
      const tr = document.createElement("tr");
      for (const key of ["english_term", "korean_translation", "context"]) {
        const td = document.createElement("td");
        td.textContent = typeof row[key] === "string" ? row[key] : "";
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    }
  }

  async function makeGlossary() {
    const text = textarea.value.trim();
    if (!text) {
      setMessage("Please paste some English prep text.", "error");
      return;
    }

    setMessage("Working...", "");
    makeButton.disabled = true;
    makeButton.textContent = "Working...";
    downloadButton.hidden = true;
    results.hidden = true;
    csvText = "";

    try {
      const response = await fetch("/api/glossary", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });

      let data;
      try {
        data = await response.json();
      } catch {
        throw new Error("The local server returned an unreadable response.");
      }

      if (!response.ok) {
        throw new Error(data.error || "The glossary request failed.");
      }

      const rows = Array.isArray(data.rows) ? data.rows : [];
      renderRows(rows);
      results.hidden = rows.length === 0;
      csvText = data.csv || "";

      if (rows.length === 0) {
        setMessage("No terms were extracted.", "error");
        return;
      }

      downloadButton.hidden = !csvText;
      setMessage(
        `${rows.length} term${rows.length === 1 ? "" : "s"} extracted.`,
        "success"
      );
    } catch (error) {
      setMessage(error.message || "The glossary request failed.", "error");
    } finally {
      makeButton.disabled = false;
      makeButton.textContent = "Make glossary";
    }
  }

  function downloadCsv() {
    if (!csvText) {
      return;
    }
    const blob = new Blob([csvText], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "glossary.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  makeButton.addEventListener("click", makeGlossary);
  downloadButton.addEventListener("click", downloadCsv);
})();
</script>
</body>
</html>
"""


def csv_text(rows: List[Dict[str, str]]) -> str:
    """Return the same BOM CSV as the CLI, as text for the browser."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "glossary.csv"
        glossary.write_csv(rows, path)
        return path.read_bytes().decode("utf-8")


def glossary_payload(text: object) -> Tuple[int, Dict[str, object]]:
    if not isinstance(text, str) or not text.strip():
        return 400, {"error": "Please paste some English prep text."}

    try:
        rows = glossary.extract_terms(text)
    except glossary.ModelError as exc:
        return 502, {"error": str(exc)}
    except Exception:
        traceback.print_exc()
        return 500, {"error": "Unexpected server error. Check the terminal."}

    try:
        data = csv_text(rows)
    except Exception:
        traceback.print_exc()
        return 500, {"error": "Could not build the CSV."}

    return 200, {"rows": rows, "csv": data}


class GlossaryHandler(BaseHTTPRequestHandler):
    server_version = "interp-glossary/0.1"

    def do_GET(self) -> None:
        if self.path == "/":
            self._send(200, "text/html; charset=utf-8", PAGE.encode("utf-8"))
        elif self.path == "/favicon.ico":
            self._send(204, "image/x-icon", b"")
        else:
            self._send(404, "text/plain; charset=utf-8", b"Not found\n")

    def do_POST(self) -> None:
        if self.path != "/api/glossary":
            self._send(404, "text/plain; charset=utf-8", b"Not found\n")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "Invalid request."})
            return

        if length <= 0:
            self._send_json(400, {"error": "Please paste some English prep text."})
            return

        try:
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Invalid request."})
            return

        text = payload.get("text") if isinstance(payload, dict) else None
        status, response = glossary_payload(text)
        self._send_json(status, response)

    def _send_json(self, status: int, payload: Dict[str, object]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, "application/json; charset=utf-8", body)

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> int:
    try:
        server = ThreadingHTTPServer((HOST, PORT), GlossaryHandler)
    except OSError as exc:
        print(
            f"error: cannot start web UI on {HOST}:{PORT}: {exc}",
            file=sys.stderr,
        )
        return 1

    print(f"interp-glossary web UI: http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
