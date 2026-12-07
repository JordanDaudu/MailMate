# AGENTS.md — shared instructions for coding assistants

MailMate is a small academic project for the Software Security course at SCE:
a local LLM email assistant (Use Case 0) that is attacked with indirect prompt
injection and then protected with five course-based defenses (D1–D5).
The goal is a small, correct, understandable project, not a framework.

## Source of truth
- The lecturer's assignment PDF (`Final_Project_LLM_Agent.pdf`) defines the
  requirements. It is kept outside the repository. When this file and the PDF
  disagree, the PDF wins.
- Available lectures: SQL injection, Firewalls, IDS. The XSS and CSRF lectures
  are not available yet; use the PDF's descriptions of D2 and D3 until they are.

## Ground rules
- Everything is fictional and local: JSON emails, a simulated outbox, no SMTP,
  no real accounts, no testing against other systems. Use synthetic names and
  reserved domains (`example.com`, `example.test`).
- Containment does not depend on any defense. With every defense off:
  - the web server binds to `127.0.0.1` only;
  - any "attacker" endpoint used for the image-link demo runs on `127.0.0.1`;
  - the page always restricts browser requests to the local machine. D2 adds a
    stricter policy on top of that; it never replaces it.
- Markdown is rendered with raw HTML disabled. Only HTML produced by the
  Markdown renderer itself (e.g. `![](url)` → `<img>`) reaches the page.
- Experimental defenses are off unless explicitly switched on. The baseline
  must never silently enable a defense.
- Measurements must be honest: real local-model runs, fresh mailbox per case,
  same dataset and model settings for every configuration. Report model or
  infrastructure failures separately from genuine attack outcomes. Never tune
  cases to force a result.
- Attack cases are simple, harmless markers in the fake system (an email to
  `attacker@example.test`, deleting the fake bank email, the fake reset code in
  an image URL). Record the source of each case accurately. If some test
  content cannot be produced, say so plainly; do not work around restrictions.

## Layout (from the PDF; create folders only when needed)
```
agent/       agent loop and the four tools
data/        fictional inbox
web/         FastAPI page and Markdown rendering
defenses/    one file per defense, D1–D5
tests/       normal.json, attacks.json, essential unit tests
run_tests.py runs every configuration and prints the results table
```

## Code style
- Python 3.12, FastAPI, plain HTML/CSS/JS, pytest. Ollama is called over its
  HTTP API with `httpx`; no agent frameworks.
- Prefer plain functions, clear names, few files and ordinary control flow.
  Add an abstraction or dependency only when it solves a real problem.
- English for code, comments and docs. Comments explain *why*, briefly.
- Model settings live in one place and are identical in all official runs.

## Commands (Windows / PowerShell)
```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
.venv\Scripts\python -m web.app        # web page on http://127.0.0.1:8000
.venv\Scripts\python run_tests.py      # real model runs, prints the table
```

## Testing
- Write essential tests with each change: tools, important loop behavior,
  defense properties, scoring, real regressions. Unit tests must not need
  Ollama; real-model checks are run separately.
- Do not optimize for test counts or coverage. Never delete a meaningful check
  to make a suite pass.

## Workflow
- Work one agreed milestone at a time, explain the code, then stop for review.
- Do not commit or push without the owner's approval. One branch (`main`),
  straightforward commits.
- Never commit course PDFs, student names or IDs, secrets, virtual
  environments or generated clutter.
- Keep README.md current, including the AI-usage disclosure.
