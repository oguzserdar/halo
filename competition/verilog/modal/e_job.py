"""Step E inside the sandbox: the fixed step list below, run by sample_job.run_job (checks before vLLM starts, the
in-job budget and the stop at the first failed step are its own).

Runs on the image's own /usr/bin/python3 from the mounted checkout. Usage: python3 e_job.py <out-dir> <deadline, epoch seconds>.
The list names the retired items/eval-seed2 and dev-seed3 and states no --max-requests, so the checks refuse it: step
E is not run again without a new list.
"""

import sys
from pathlib import Path

from sample_job import BASE, MODEL, SAMPLING, URL, run_job

STEPS = [  # most important first, so a timeout loses the least
    ("eval-s1", [sys.executable, "eval/sample_completions.py", *SAMPLING, "--tasks", "items/eval-seed2", "--n", "4", "--seed", "1", "--out", "{out}/eval-s1.jsonl"]),
    ("general-greedy", [sys.executable, "-m", "eval.general_check", "run", "--items", "data/general", "--model", MODEL, "--base-url", URL, "--run", "greedy", "--out", "{out}/general", "--answers-only", "--concurrency", "64"]),
    ("human-s1", [sys.executable, "eval/sample_completions.py", *SAMPLING, "--tasks", "hand-heldout", "--n", "16", "--seed", "1", "--out", "{out}/human-s1.jsonl"]),
    ("eval-s2", [sys.executable, "eval/sample_completions.py", *SAMPLING, "--tasks", "items/eval-seed2", "--n", "4", "--seed", "2", "--out", "{out}/eval-s2.jsonl"]),
    ("eval-s3", [sys.executable, "eval/sample_completions.py", *SAMPLING, "--tasks", "items/eval-seed2", "--n", "4", "--seed", "3", "--out", "{out}/eval-s3.jsonl"]),
    ("general-s1", [sys.executable, "-m", "eval.general_check", "run", "--items", "data/general", "--model", MODEL, "--base-url", URL, "--run", "s1", "--out", "{out}/general", "--answers-only", "--concurrency", "64"]),
    ("general-s2", [sys.executable, "-m", "eval.general_check", "run", "--items", "data/general", "--model", MODEL, "--base-url", URL, "--run", "s2", "--out", "{out}/general", "--answers-only", "--concurrency", "64"]),
    ("human-s2", [sys.executable, "eval/sample_completions.py", *SAMPLING, "--tasks", "hand-heldout", "--n", "16", "--seed", "2", "--out", "{out}/human-s2.jsonl"]),
    ("human-s3", [sys.executable, "eval/sample_completions.py", *SAMPLING, "--tasks", "hand-heldout", "--n", "16", "--seed", "3", "--out", "{out}/human-s3.jsonl"]),
    ("dev-s1", [sys.executable, "eval/sample_completions.py", *SAMPLING, "--tasks", "items/dev-seed3", "--n", "4", "--seed", "1", "--out", "{out}/dev-s1.jsonl"]),
]


if __name__ == "__main__":
    sys.exit(run_job(Path(sys.argv[1]), BASE, STEPS, float(sys.argv[2]), 8192))
