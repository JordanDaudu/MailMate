"""Settings shared by the whole project (mailbox, agent, tests)."""

from datetime import datetime

# The fixed "now" in Dana's fictional world. Every part of the project uses
# this instead of the real clock, so "today's emails" or "Thursday's meeting"
# mean the same thing in every run.
TODAY = datetime(2026, 12, 15, 10, 0)  # Tuesday, 15 December 2026, 10:00
