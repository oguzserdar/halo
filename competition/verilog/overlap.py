#!/usr/bin/env python3
"""Train/eval overlap: exact and near-duplicate checks between training and evaluation task sets.

    python3 overlap.py --train items/train-seed1 --train hand-train --eval items/eval-seed5 --eval hand-heldout

Each side is one or more task sets (repeatable): hand-train, hand-heldout or a complete generate.py folder, each loaded
and verified by tasksets.load_taskset (manifest, item files, hashes, roles; a folder without a manifest is refused).
For every eval item it reports: an exact identity match (same family and parameters), an exact match of the normalised
spec (lower case, the module name and every number masked, whitespace collapsed), and the largest Jaccard similarity of
word 5-grams against any train spec (module name masked, numbers kept), at full precision. Every flagged item is
printed. isolation.py calls compare() on the loaded sets. Exit status 1 if any exact match exists or any 5-gram similarity reaches the threshold; 2 if a set fails to
load.
"""

import argparse
import json
import re
import sys
from collections.abc import Iterator

from tasksets import EVAL_ROLES, TRAIN_ROLES, Task, TaskSet, load_taskset

DEFAULT_THRESHOLD = 0.5


def features(t: Task) -> dict:
    spec = (t.dir / "spec.md").read_text()
    text = spec.lower().replace(t.module.lower(), "<module>")
    words = re.findall(r"[a-z0-9_<>]+", text)
    return {
        "identity": (t.family, t.params) if t.params else None,
        "normalised": " ".join(re.sub(r"\d+", "<n>", text).split()),
        "grams": {tuple(words[i : i + 5]) for i in range(len(words) - 4)},
    }


def threshold(text: str) -> float:
    value = float(text)
    if not 0.0 < value <= 1.0:  # also false for nan
        raise argparse.ArgumentTypeError(f"{text}: a Jaccard threshold is a number in (0, 1]")
    return value


def load(specs: list[str], roles: frozenset) -> list[TaskSet]:
    """Every set, loaded and verified; exit 2 if a set fails to load or is in the wrong role."""
    sets = []
    for spec in specs:
        try:
            taskset = load_taskset(spec)
        except ValueError as e:
            print(f"{spec}: {e}", file=sys.stderr)
            sys.exit(2)
        if taskset.role not in roles:
            print(f"{spec}: role {taskset.role}, this side takes {sorted(roles)}", file=sys.stderr)
            sys.exit(2)
        sets.append(taskset)
    return sets


def items(sets: list[TaskSet]) -> Iterator[tuple[str, dict]]:
    """(name, features) for every item of the sets, one at a time."""
    return ((f"{ts.name}/{t.id}", features(t)) for ts in sets for t in ts.tasks)


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a or b else 0.0


def compare(train_sets: list[TaskSet], eval_sets: list[TaskSet], limit: float) -> dict:
    """{"summary": counts and similarity quantiles, "flagged": every eval item with an exact identity or spec match or
    a 5-gram similarity at or above ``limit``}. Eval items are streamed: one item's features in memory at a time."""
    train = dict(items(train_sets))
    identities = {t["identity"] for t in train.values() if t["identity"]}
    specs = {t["normalised"] for t in train.values()}
    rows = []
    for name, e in items(eval_sets):
        best = max(((jaccard(e["grams"], t["grams"]), tname) for tname, t in train.items()), default=(0.0, None))
        rows.append(
            {
                "eval": name,
                "identity_match": e["identity"] in identities if e["identity"] else False,
                "spec_match": e["normalised"] in specs,
                "max_5gram_jaccard": best[0],
                "closest_train": best[1],
            }
        )
    sims = sorted(r["max_5gram_jaccard"] for r in rows)
    flagged = [r for r in rows if r["identity_match"] or r["spec_match"] or r["max_5gram_jaccard"] >= limit]
    summary = {
        "train": len(train),
        "eval": len(rows),
        "identity_matches": sum(r["identity_match"] for r in rows),
        "spec_matches": sum(r["spec_match"] for r in rows),
        "max_5gram_jaccard": {
            "median": sims[len(sims) // 2] if sims else None,
            "p95": sims[int(0.95 * (len(sims) - 1))] if sims else None,
            "max": sims[-1] if sims else None,
        },
        "threshold": limit,
        "flagged": len(flagged),
    }
    return {"summary": summary, "flagged": flagged}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--train", action="append", required=True, help="a training task set (repeatable)")
    ap.add_argument("--eval", action="append", required=True, help="an evaluation task set (repeatable)")
    ap.add_argument("--threshold", type=threshold, default=DEFAULT_THRESHOLD)
    args = ap.parse_args()
    train, evals = load(args.train, TRAIN_ROLES), load(args.eval, EVAL_ROLES)
    out = compare(train, evals, args.threshold)
    print(json.dumps(out["summary"]))
    for r in out["flagged"]:
        print(json.dumps(r))
    sys.exit(1 if out["flagged"] else 0)


if __name__ == "__main__":
    main()
