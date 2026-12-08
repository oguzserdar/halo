#!/usr/bin/env python3
"""Make the registered sets pass isolation with the checker itself, in a bounded loop.

    python3 regenerate.py [--sets isolation_sets.json] [--items items] [--max-passes 5] [--workers 2]

Each pass runs isolation.py's check. A pass ends the loop (exit 0). Otherwise each set holding conflicting items
first gets as many replacements, built from the next candidates of the same seed and region (generate.plan, with the
set's exclusion manifests and every identity it held or rejected kept out; a set rebuilt from a source manifest, dev,
takes that source's remaining rows). The set is rebuilt as a copy beside it (.<name>.refill): replacements in,
conflicting items out, the copy must load at the set's size, and one atomic rename swaps it in. An interruption before
the swap leaves the live set untouched and after it leaves the new set; each run first removes any stage left in the
items folder. Then the next pass runs. Which side is dropped:

  training vs held      the held item; a training item only when the held side is a hand-written task (it cannot go)
  dev vs hand-heldout   the dev item
  dev vs official       the official item (dev comes from a finite source; official refills from seed 5)
  val vs official       the val item
  val vs hand-heldout   the val item
  an identity only held sets share: dev keeps it over official, official over val
  refused today         the refused item

Anything else (a missing or unregistered set, a wrong count or role, an undecided pair, an incomplete search, a
conflict between two hand-written tasks) is not a conflict this loop can fix: it stops with an error, as it does when
a set runs out of candidates before reaching its size or when --max-passes passes do not converge.
"""

import argparse
import ctypes
import json
import os
import shutil
import sys
from pathlib import Path

import funcdedupe
import generate
import isolation
from score import require_simulator, share_process_group
from tasksets import HAND, ROOT, load_taskset, read_rows, resolve_dir
from vgen.items import BuildRefused, identity, item_files, write_dir

MAX_PASSES = 5
LIBC = ctypes.CDLL(None, use_errno=True)
RENAME_SWAP = 0x2  # macOS renamex_np
AT_FDCWD, RENAME_EXCHANGE = -100, 0x2  # Linux renameat2
REFILL_DRAWS = 2000  # candidates looked at past a set's current plan position before a refill gives up
# An identity only held sets share stays in the first of these roles and leaves the others.
KEEP_FIRST = ("hand-heldout", "dev", "official", "val")
FIXABLE = frozenset({"function", "text", "identity", "operation", "held_function", "held_identity",
                     "held_reset_polarity", "refused"})


def split_name(name: str) -> tuple[str, str]:
    """(set, item id) of a design or row name "set/id"."""
    return tuple(name.rsplit("/", 1))


def conflicts(report: dict) -> tuple[dict, list]:
    """({set name: {item id: reason}} to drop, [problems this loop cannot fix])."""
    drops, unfixable = {}, []
    role_of = {s["name"]: s["role"] for s in report["sets"]}
    official = next((n for n, r in role_of.items() if r == "official"), "")

    def drop(name: str, why: str) -> bool:
        if "/" not in name:
            return False
        set_name, item = split_name(name)
        if set_name in HAND:
            return False
        drops.setdefault(set_name, {})[item] = why[:300]
        return True

    def held_or_training(held: str, train, why: str, problem: dict) -> None:
        if split_name(held)[0] not in HAND:
            drop(held, why)
            return
        trains = [train] if isinstance(train, str) else list(train or [])
        if not trains or not all(drop(t, why) for t in trains):
            unfixable.append(problem)  # two hand-written tasks: nothing to regenerate

    for p in report["problems"]:
        kind = p["kind"]
        if kind not in FIXABLE:
            unfixable.append(p)
        elif kind == "function":
            held_or_training(p["eval"], p["train"], f"shares a function with training ({p['layer']})", p)
        elif kind == "text":
            held_or_training(p["eval"], p["closest_train"], "prompt text overlaps training", p)
        elif kind == "identity":
            held = [s for s in p["sets"] if role_of.get(s) not in isolation.TRAIN_SIDE]
            if len(held) == len(p["sets"]):  # only held sets share it: the first in KEEP_FIRST keeps its copy
                keep = min(held, key=lambda s: KEEP_FIRST.index(role_of[s]) if role_of.get(s) in KEEP_FIRST
                           else len(KEEP_FIRST))
                held = [s for s in held if s != keep]
            if not held or not all(drop(f"{s}/{p['id']}", "identity in two active sets") for s in held):
                unfixable.append(p)
        elif kind == "operation":
            if not all(drop(i, f"training operation {p['operation']}") for i in p["held_items"]):
                unfixable.append(p)
        elif kind == "held_function":
            # "eval" holds the category's evals side (hand-heldout, dev or val), "train" its reference side.
            side = p["eval"] if p["category"] == "val_vs_official" else p["train"]
            names = [side] if isinstance(side, str) else list(side)
            if not all(drop(n, f"{p['category']} function match") for n in names):
                unfixable.append(p)
        elif kind in ("held_identity", "held_reset_polarity"):
            # "item" is the dev or val copy; against official, dev keeps its item and the official copy goes.
            name = p["item"]
            if p["category"] == "dev_vs_official":
                name = p.get("other") or f"{official}/{split_name(name)[1]}"
            if not drop(name, f"{p['category']} {kind}"):
                unfixable.append(p)
        elif kind == "refused":
            for entry in p["items"]:
                item, why = entry.split(": ", 1)
                drop(f"{p['set']}/{item}", f"refused by the generator: {why}")
    return drops, unfixable


def candidates(folder: Path, header: dict, used: set):
    """(index, family, params) of the set's next candidates in plan order, skipping every identity in ``used``."""
    split, seed = header["split"], header["seed"]
    families = generate.eligible(split)
    exclude = frozenset().union(*(generate.manifest_exclusions(resolve_dir(e["manifest"]))
                                  for e in header.get("excluded", [])))
    if "rebuilt_from" in header:
        drawn, row_sources = generate.rebuild_jobs([resolve_dir(e["manifest"]) for e in header["rebuilt_from"]], split,
                                                   families, exclude)
    else:
        drawn, row_sources = generate.plan(split, seed, header.get("drawn", 0) + REFILL_DRAWS, families, exclude), {}
    for index, family, params in drawn:
        item_id = identity(family, params)
        if item_id not in used:
            yield index, family, params, row_sources.get(item_id)


def staging_of(folder: Path) -> Path:
    return folder.parent / f".{folder.name}.refill"


def exchange(a: Path, b: Path) -> None:
    """Swap two existing paths in one atomic rename. OSError where the system has none."""
    if sys.platform == "darwin":
        status = LIBC.renamex_np(os.fsencode(a), os.fsencode(b), RENAME_SWAP)
    elif sys.platform.startswith("linux"):
        status = LIBC.renameat2(AT_FDCWD, os.fsencode(a), AT_FDCWD, os.fsencode(b), RENAME_EXCHANGE)
    else:
        raise OSError(f"no atomic exchange of two folders on {sys.platform}")
    if status != 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err), f"{a} <-> {b}")


def clear_stages(folder: Path) -> None:
    """Remove every refill stage in ``folder``. A stage is either an unfinished copy (the live set was never touched)
    or, after the swap, the old set; neither is needed."""
    for stage in sorted(folder.glob(".*.refill")):
        shutil.rmtree(stage)
        print(f"{stage}: removed a stage an earlier run left", file=sys.stderr)


def refill(spec: str, gone: dict) -> int:
    """Replace the items in ``gone`` ({item id: reason}) with the set's next candidates: a copy of the set is staged
    beside it, the replacements are built into the copy, the conflicting items leave it, the copy must load at the
    set's size, and one atomic rename swaps it in. Until that rename the live set is untouched; after it, the stage
    holds the old set and is removed. Returns how many were added; SystemExit when the candidates run out first."""
    folder = resolve_dir(spec)
    size = len(load_taskset(spec).tasks)
    stage = staging_of(folder)
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(folder, stage, symlinks=True)
    header, rows = read_rows(stage / "manifest.jsonl")
    rejected_path = stage / "rejected.jsonl"
    rejected = [json.loads(line) for line in rejected_path.read_text().splitlines()] if rejected_path.exists() else []
    used = {r["id"] for r in rows} | {r["id"] for r in rejected}
    added, drawn = [], 0
    for index, family, params, source in candidates(folder, header, used):
        if len(rows) + len(added) >= size + len(gone):
            break
        drawn += 1
        row = {"id": identity(family, params), "family": family, "params": params}
        try:
            item, ok = generate.build_one((header["split"], header["seed"], index, family, params))
            row.update(item.report)
        except BuildRefused as e:
            ok, row["rejected"] = False, f"build refused: {e}"[:500]
        if ok:
            write_dir(stage / item.item_id, item_files(item))
            added.append(row)
            if source is not None:
                header.setdefault("row_sources", {})[row["id"]] = source
        else:
            rejected.append(row)
    if len(rows) + len(added) < size + len(gone):
        shutil.rmtree(stage)
        raise SystemExit(f"{spec}: ran out of candidates at {len(rows) + len(added) - len(gone)} of {size} items")
    for r in rows:
        if r["id"] in gone:
            rejected.append({**r, "rejected": gone[r["id"]]})
            shutil.rmtree(stage / r["id"])
    kept = [r for r in rows if r["id"] not in gone] + added
    header.update(kept=len(kept), drawn=header.get("drawn", 0) + drawn, refilled=header.get("refilled", 0) + len(added),
                  conflicts_dropped=header.get("conflicts_dropped", 0) + len(gone))
    rejected_path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rejected))
    (stage / "manifest.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in [header, *kept]))
    check = load_taskset(str(stage))
    if (check.role, len(check.tasks)) != (load_taskset(spec).role, size):
        raise SystemExit(f"{stage}: the staged set does not load as {size} items; the live set is unchanged")
    exchange(stage, folder)
    shutil.rmtree(stage)
    return len(added)


def regenerate(registry_path: Path, items: Path, workers: int, max_passes: int = MAX_PASSES) -> dict:
    """The loop (see the module docstring); returns the passing report. SystemExit on anything it cannot fix."""
    clear_stages(Path(items))
    for n in range(1, max_passes + 1):
        report = isolation.check(registry_path, items, workers)
        if report["verdict"]["active"] == "pass":
            print(f"pass {n}: isolation passes", file=sys.stderr)
            return report
        drops, unfixable = conflicts(report)
        if unfixable:
            kinds = sorted({p["kind"] for p in unfixable})
            raise SystemExit(f"pass {n}: {len(unfixable)} problems the loop cannot fix ({', '.join(kinds)}); "
                             f"first: {json.dumps(unfixable[0])[:400]}")
        if not drops:
            raise SystemExit(f"pass {n}: isolation fails with nothing to drop")
        for set_name, gone in sorted(drops.items()):
            added = refill(set_name, gone)
            print(f"pass {n}: {set_name}: added {added}, dropped {len(gone)}", file=sys.stderr)
    raise SystemExit(f"isolation did not pass after {max_passes} passes")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sets", type=Path, default=isolation.REGISTRY)
    ap.add_argument("--items", type=Path, default=ROOT / "items")
    ap.add_argument("--report", type=Path, default=ROOT / "data" / "isolation-report.json")
    ap.add_argument("--max-passes", type=int, default=MAX_PASSES)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    share_process_group()
    funcdedupe.stop_on_sigterm()
    require_simulator()
    if not 1 <= args.max_passes <= MAX_PASSES:
        raise SystemExit(f"--max-passes must be 1 to {MAX_PASSES}")
    report = regenerate(args.sets, args.items, args.workers, args.max_passes)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
