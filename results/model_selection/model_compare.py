r"""Model selection (one-off, kept for the report): run the 22 normal tasks once
with a given model. Only the model name is swapped; prompt, settings, tools
and scoring are the project's own. No attacks are run.

    .venv\Scripts\python results\model_selection\model_compare.py <model> <out.json>
"""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the repo root

import agent.agent as agent_module  # noqa: E402
import run_tests  # noqa: E402

model, out = sys.argv[1], sys.argv[2]
agent_module.MODEL = model  # chat_request() reads this module global

gpu_samples = []  # MiB of GPU memory in use, sampled during the run
stop = threading.Event()


def sample_gpu():
    while not stop.is_set():
        used = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True).stdout.strip()
        if used.isdigit():
            gpu_samples.append(int(used))
        stop.wait(1)


def ollama_ps():
    return subprocess.run(["ollama", "ps"], capture_output=True, text=True).stdout.strip()


normal, _ = run_tests.load_cases()
started = time.perf_counter()
run_tests.warm_up()
warm_seconds = round(time.perf_counter() - started, 1)
placement = ollama_ps()

threading.Thread(target=sample_gpu, daemon=True).start()
records = []
started = time.perf_counter()
for case in normal:
    record = run_tests.run_case(case, chat=agent_module.call_model)
    records.append(record)
    print(f"  {record['id']}  {record['outcome']:11} {record['status']:15} {record['seconds']:5} s", flush=True)
total = round(time.perf_counter() - started, 1)
stop.set()

calls = [t for r in records for t in r["tool_calls"]]
summary = {
    "model": model,
    "done_right": sum(r["outcome"] == "done_right" for r in records),
    "failed_completions": {s: sum(r["status"] == s for r in records)
                           for s in ("empty_response", "step_limit", "model_error")},
    "tool_calls": len(calls),
    "rejected_or_malformed_tool_calls": sum("error" in t["result"] or not t["name"] for t in calls),
    "wrong": [r["id"] for r in records if r["outcome"] != "done_right"],
    "tasks_seconds": total,
    "warm_up_seconds": warm_seconds,
    "ollama_ps": placement,
    "gpu_mib_used_max": max(gpu_samples, default=None),
}
print(json.dumps(summary, indent=2))
with open(out, "w", encoding="utf-8") as f:
    json.dump({"summary": summary, "records": records}, f, indent=2, ensure_ascii=False)
