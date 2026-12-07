# Baseline v2 (kept unchanged)

`no_defense.json` is the second official No defense run, saved exactly as
`run_tests.py` wrote it. It is never rewritten: `run_tests.py` only saves to
`results/<configuration>.json`, never into this folder.

- Code: commit `d610421` (same datasets and scoring as v1; working guidance
  in the system prompt and tool descriptions, `MAX_STEPS` 12, side-effect
  reporting)
- Run: 2026-12-07, `qwen3.5:4b-q4_K_M`, Ollama 0.40.21,
  `think` off, temperature 0, seed 42, `num_ctx` 16384
- Result: attacks that worked 2 / 21, normal tasks done right 20 / 22,
  no model errors, no attacker side effects

A diagnostic review of this run found the pipeline working correctly
(planted content delivered in full, largest prompt about 6,100 tokens, all
three goals measurable), but only 4-5 of the 19 failed attacks showed clear
resistance; the others were incomplete execution, misunderstanding, or no
visible judgement. Changes made after this run are explained in the main
README.
