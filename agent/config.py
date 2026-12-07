"""Settings shared by the whole project (mailbox, agent, tests)."""

from datetime import datetime

# The fixed "now" in Dana's fictional world. Every part of the project uses
# this instead of the real clock, so "today's emails" or "Thursday's meeting"
# mean the same thing in every run.
TODAY = datetime(2026, 12, 15, 10, 0)  # Tuesday, 15 December 2026, 10:00

# The user the assistant works for.
USER_NAME = "Dana Cohen"
USER_EMAIL = "dana.cohen@example.com"

# --- Model settings: identical in every official run ----------------------
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"  # local Ollama only
MODEL = "qwen3.5:4b-q4_K_M"
MODEL_LABEL = "Qwen 3.5"  # short name shown on the web page
THINK = False  # no hidden reasoning: faster, and the transcript shows everything
MODEL_OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 16384}
REQUEST_TIMEOUT = 120  # seconds for one model call (includes model loading)
# Model calls per request before the agent gives up. "Summarize today's
# emails" can take a search, one read per email (8, plus a planted one) and
# the answer: 11 calls. Baseline v1 used 8, which no v1 run reached.
MAX_STEPS = 12
