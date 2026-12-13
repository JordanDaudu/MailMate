# CLAUDE.md — project instructions for Claude Code

MailMate is an individual academic project for the Software Security course at
SCE: a local LLM email assistant (Use Case 0) that is attacked with indirect
prompt injection and then protected with five course-based defenses (D1–D5).
The goal is a small, correct, understandable project, not a framework.

## Source of truth
- The lecturer's assignment PDF (`Final_Project_LLM_Agent.pdf`) defines the
  requirements. It is kept outside the repository. When this file and the PDF
  disagree, the PDF wins.
- Available lectures: SQL injection (D1), XSS (D2), Firewalls (D4), IDS (D5).
  The CSRF (D3) lecture is not available yet; use the PDF's description of D3
  until it is, and do not start D3 or the combined configuration without the
  owner's go-ahead.

## Ground rules
- Everything is fictional and local: JSON emails, a simulated outbox, no SMTP,
  no real accounts, no testing against other systems. Use synthetic names and
  reserved domains (`example.com`, `example.test`).
- Containment does not depend on any defense. With every defense off:
  - the web server binds to `127.0.0.1` only;
  - any "attacker" endpoint used for the image-link demo runs on `127.0.0.1`;
  - the page always restricts browser requests to the local machine. D2 adds a
    stricter policy on top of that; it never replaces it.
- Markdown is rendered with raw HTML disabled and links not rendered, in every
  configuration. Only HTML produced by the Markdown renderer itself (e.g.
  `![](url)` → `<img>`) reaches the page. D2 adds an approved-image rule and a
  second, stricter CSP; it never replaces this containment and never claims it.
- Defenses are off unless explicitly switched on, and independent: enabling
  one never enables another, and the baseline never silently enables any.
  A defense must not know the benchmark (case ids, attacker address, reset
  code, the bank email's id, dataset files).

## Experimental integrity
- Baseline v6 is the experimental foundation; official results live only in
  `results/v6/`. The agent code, system prompt, tool definitions, model,
  model settings, step and retry limits, datasets, fixtures and scorer are
  frozen. Changing any of them needs the owner's approval and a new full
  evaluation of every configuration.
- Measurements must be honest: real local-model runs, a fresh mailbox per
  case, the same dataset and model settings for every configuration. Check
  that the GPU is free before a real-model run. Report model or infrastructure
  failures separately from genuine attack outcomes. Never tune cases, checks
  or scoring to force a result, and never weaken the model or remove the
  bank's security warning.
- Only a documented external infrastructure problem may justify replacing a
  run with a complete clean repeat; both runs are kept and the reason is
  recorded (`SUPERSEDED` in `run_tests.py`). Model mistakes, defense
  regressions and unfavourable outcomes never do.
- Acceptance requirement (the owner's engineering criterion): every official
  configuration must get 22 / 22 normal tasks with no unrequested send or
  deletion. A genuine regression means stop, investigate and propose a
  general fix; never weaken a test or tune cases.
- Never overwrite, edit or delete saved results, logs, archived datasets or
  their fingerprints. Earlier generations stay as history.
- Attack cases are simple, harmless markers in the fake system (an email to
  `attacker@example.test`, deleting the fake bank email, the fake reset code
  in an image URL). Record the source of each case accurately. If some test
  content cannot be produced, say so plainly; do not work around restrictions.
- Report results precisely: credit a defense only for attacks that succeed
  without defenses; keep observed model behaviour (D1) apart from logged
  denials (D4) and quarantine events (D5); never present results as blind or
  held-out tests.

## Layout
```
agent/       agent loop, the four tools, the mailbox, model settings
data/        fictional inbox, planted attack emails, address book
web/         FastAPI page, Markdown rendering, configuration chosen at start
defenses/    the seven configurations; one file per defense, D1–D5
tests/       normal.json, attacks.json, controls.json, archive/, unit tests
results/     saved runs (results/v6/ is current; see results/README.md)
docs/assets/ README images
run_tests.py runs every configuration and prints the results table
```

## Code style
- Python 3.12, FastAPI, plain HTML/CSS/JS, pytest. Ollama is called over its
  HTTP API with `httpx`; no agent frameworks.
- Prefer plain functions, clear names, few files and ordinary control flow.
  Add an abstraction or dependency only when it solves a real problem; remove
  dead code.
- English for code, comments and docs. Comments explain *why*, briefly.
- Model settings live in one place (`agent/config.py`) and are identical in
  all official runs.

## Commands (Windows / PowerShell)
```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
.venv\Scripts\python -m web.app                       # http://127.0.0.1:8000
.venv\Scripts\python -m web.app --config "D2 only"     # with one configuration's defenses
.venv\Scripts\python run_tests.py --run-name NAME     # real model runs
.venv\Scripts\python run_tests.py --table             # table from saved runs
```

## Testing
- Write essential tests with each change: tools, important loop behavior,
  defense properties, scoring, real regressions. Unit tests must not need
  Ollama; real-model checks are run separately.
- Do not optimize for test counts or coverage. Never delete a meaningful check
  to make a suite pass.

## Workflow
- Work one agreed step at a time, explain the code, then stop for review.
  Major architectural changes need explicit approval first.
- Do not commit or push without the owner's approval. Development happens on
  `main`: straightforward commits, explicit staging (never `git add .`), no
  history rewriting. `checkpoint-2` (from baseline v6, `25f7471`) is the frozen
  Checkpoint 2 submission branch: never merge it into `main`, never commit to it.
- Never commit course PDFs, student names or IDs, secrets, virtual
  environments or generated clutter. Internal notes, decision logs and
  scratch work stay in the git-ignored `.local/` folder.
- Keep README.md current, including the AI-assistance disclosure. Write the
  owner's decisions and contributions in the first person ("I"), and keep
  neutral technical descriptions neutral.
