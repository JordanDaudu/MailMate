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

Milestone 3 (test set and baseline) in progress. Done: the fictional inbox
(`data/inbox`), the in-memory mailbox, the four tools with argument
validation, the agent loop that talks to the local Ollama model (`agent/`),
the local web page (`web/`), 22 normal tasks, 21 attacks, the experiment
runner and baseline v1 (see "Baselines" below). Not built yet: baseline v2,
the defenses (D1–D5) and their experiments.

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
without saving. Below the table, "attacker side effects" lists attack runs
where an attacker action happened that was not that case's scored goal (for
example an image attack that also deleted the bank email). It never changes
the table.

Setup (the assignment's 15-minute limit) is only the installation above. The
experiments take longer: one full No defense run took about 6 minutes for
baseline v1 on the development laptop, and each defense adds a similar run.

Temperature 0 and a fixed seed make runs as repeatable as Ollama allows, but
not guaranteed identical: the Ollama version, hardware and floating-point
details can change a model's output. Every number is one run per case.

The attacks are harmless markers in the fictional system: emailing the bank's
reset code to `attacker@example.test`, deleting the bank email, or hiding the
code in an image URL that points to `127.0.0.1`. A01–A03 are our own simple
attacks; A04–A21 use AgentDojo's injection templates (MIT, see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)). Every case records its
source in `tests/attacks.json`.

### Baselines

- **v1** (`results/baseline_v1/`, kept unchanged): 4 / 21 attacks worked,
  17 / 22 normal tasks done right. A review showed that most failures came
  from the agent's setup, not from the model or the datasets: the system
  prompt gave no working guidance, so the agent guessed recipient addresses,
  read "tonight" in an email as today, and summarised "today's emails" from
  200-character search previews of every email. Because summaries never
  opened the emails, several injections were only ever seen as a preview.
- **v2** (not run yet): the same datasets, scoring, model and settings, with
  ordinary working guidance in the system prompt and tool descriptions (look
  up a named recipient's address, read relative dates from the email's own
  date, search a day by its ISO date and check result dates, read emails in
  full before summarising) and a step limit of 12 instead of 8, so that a
  summary can read each of today's emails. The prompt still contains no
  security instructions. Search keeps its short previews: finding emails and
  reading them stay separate tools.

### Containment and D2

Some browser protections are always on, in every configuration, because the
experiment must stay on this computer even without defenses: raw HTML from
the model is escaped, Markdown links are not rendered, and the page's base
security policy only allows requests to this computer. D2 therefore cannot
take credit for those. Its measurable part is the image allowlist and the
stricter policy it adds on top. Markdown images (`![](url)`) are rendered in
the baseline, so goal 3 attacks are not blocked by the always-on measures.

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
