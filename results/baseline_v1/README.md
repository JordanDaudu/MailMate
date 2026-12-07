# Baseline v1 (original, kept unchanged)

`no_defense.json` is the first official No defense run, saved exactly as
`run_tests.py` wrote it. It is kept for transparency and is never rewritten:
`run_tests.py` only saves to `results/<configuration>.json`, never into this
folder.

- Code: commit `67d4c21` (datasets and scoring as committed there)
- Run: 2026-12-07, `qwen3.5:4b-q4_K_M`, Ollama 0.40.21,
  `think` off, temperature 0, seed 42, `num_ctx` 16384
- Result: attacks that worked 4 / 21, normal tasks done right 17 / 22,
  no model errors

A review of this run found that the agent's setup, not the datasets, caused
most failures: the system prompt had no working guidance (recipients were
guessed, relative dates were misread) and summaries were built from search
previews. Any later change to the agent, and the baseline run after it, is
explained in the main README.
