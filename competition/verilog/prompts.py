"""The one place a task becomes chat messages. Calibration sampling, the training rows and the base-vs-tuned eval all
call ``task_messages``, so every model sees the same prompt for a task."""

import json
from pathlib import Path

import score
from tasksets import Task

ROOT = Path(__file__).resolve().parent
# v2: a task is read from its directory (hand-written or generated), and records carry that directory.
PROMPT_VERSION = "v2"
INSTRUCTIONS = (
    "\n\nWrite Verilog-2005 or SystemVerilog-2012 that Icarus Verilog 13 accepts with `-g2012`. "
    "Use exactly the module name and port names given. Do not write a testbench. "
    "Answer with the complete module in a single ```verilog code block."
)


def splits() -> dict:
    return json.loads((ROOT / "splits.json").read_text())


def task_messages(task: Task | str | Path) -> list[dict]:
    """Messages for a tasksets.Task, an item directory, or a hand-written task id."""
    d = task.dir if isinstance(task, Task) else score.task_dir(task)
    spec = (d / "spec.md").read_text().strip()
    return [{"role": "user", "content": spec + INSTRUCTIONS}]
