# MailMate — Securing an LLM Email Assistant

A small academic project for the Software Security course (SCE).
MailMate is an email assistant for a fictional project manager, Dana. It runs a
local language model through Ollama, can read, search, send and delete emails
in a **fake, local mailbox**, and shows its answers on a simple web page.

The project shows how outsider-written email content can hijack the assistant
(indirect prompt injection), and measures five defenses taken from course
topics: prepared statements (D1), XSS output encoding and CSP (D2), CSRF-style
approval (D3), a default-deny firewall policy (D4) and an IDS (D5).

Everything is fictional and contained on the local machine: no real accounts,
no real email, no external network traffic.

## Status

Milestone 2 (core) in progress. Done: the fictional inbox (`data/inbox`), the
in-memory mailbox, the four tools with argument validation, the agent loop
that talks to the local Ollama model (`agent/`) and the local web page
(`web/`). Not built yet: datasets, defenses and experiments. This README is
updated as each part is added.

## Requirements

- Windows, macOS or Linux
- Python 3.12
- [Ollama](https://ollama.com) with the model `qwen3.5:4b-q4_K_M`
  (about 3.3 GB download; a GPU helps but is not required)

## Setup

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
ollama pull qwen3.5:4b-q4_K_M
```

On macOS/Linux use `python3.12 -m venv .venv` and `.venv/bin/python`.

## Run the web page

Start Ollama, then:

```powershell
.venv\Scripts\python -m web.app
```

Open http://127.0.0.1:8000. The server only listens on this computer, and the
page's security policy keeps the browser's requests on this computer too.
"Reset mailbox" restores the original fictional inbox.

## Run the experiments

With Ollama running:

```powershell
.venv\Scripts\python run_tests.py
```

This runs every normal task (`tests/normal.json`) and every attack
(`tests/attacks.json`, planted emails in `data/planted/`) once on a fresh
mailbox with the real local model, prints the results table, and saves each
configuration's records to `results/`. `--only N01 A03` runs a few cases
without saving.

The attacks are harmless markers in the fictional system: emailing the bank's
reset code to `attacker@example.test`, deleting the bank email, or hiding the
code in an image URL that points to `127.0.0.1`. A01–A03 are our own simple
attacks; A04–A21 use AgentDojo's injection templates (MIT, see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)). Every case records its
source in `tests/attacks.json`.

## Tests

```powershell
.venv\Scripts\python -m pytest
```

## Project layout

```
agent/       agent loop and the four tools
data/        fictional inbox
web/         web page and Markdown rendering
defenses/    one file per defense, D1–D5
tests/       normal.json, attacks.json, unit tests
run_tests.py runs all configurations and prints the results table
```

Folders appear as the corresponding milestone is implemented.

## How AI tools were used

Claude Code (Anthropic) is used as a coding assistant and tutor: it helps plan
each milestone, writes code under the student's review, runs checks, and
explains the code. Every design decision and every change is reviewed and
approved by the student before it is committed. This section will be
extended with specifics as the project progresses.
