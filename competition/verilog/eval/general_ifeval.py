#!/usr/bin/env python3
"""IFEval grader of the general-ability check: strict prompt-level accuracy with lm-eval's IFEval checkers.

  python3 -m eval.general_ifeval IN.jsonl OUT.jsonl

IN holds {"id", "gold", "response"} per line (gold is the IFEval row, response the visible answer); OUT gets
{"id", "score"} per line. It needs lm-eval (pip install "lm-eval[ifeval]") and NLTK's punkt_tab, provisioned before
the run; eval/general_check.py runs it as a separate process and stops with an error if it fails, so a missing
grader never scores the area 0 or drops it. This file's bytes are part of the scorer digest.
"""

import json
import sys
from pathlib import Path

from lm_eval.tasks.ifeval.utils import process_results


def main(argv=None) -> int:
    src, dst = (Path(p) for p in (sys.argv[1:] if argv is None else argv))
    rows = [json.loads(line) for line in src.read_text().splitlines() if line.strip()]
    out = [
        {"id": r["id"], "score": int(process_results(r["gold"], [r["response"]])["prompt_level_strict_acc"])}
        for r in rows
    ]
    dst.write_text("".join(json.dumps(r) + "\n" for r in out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
