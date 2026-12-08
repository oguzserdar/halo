#!/usr/bin/env python3
"""Keep the rows of saved manifests that generate.py --from-manifest would rebuild for a split, before the rebuild.

    python3 filter_manifest.py --split dev --out data/dev-source.manifest.jsonl --log data/dev-source.dropped.json \
        --drop-ids data/dev-heldout-matches.json \
        items/retired-0b63d4ba/dev-seed3.manifest.jsonl items/retired-0b63d4ba/eval-seed2.manifest.jsonl

The sources are read with the strict manifest reader and never written. A row is dropped when its family is not
eligible for the split, when its parameters are malformed or not a draw of the split's region, when the family refuses
them (a shape no held split draws), or when an earlier row has the same identity. The output is one manifest
generate.py reads: its header lists every source with its sha256, and every kept row carries its source (manifest,
sha256, row number), which generate.py checks before a rebuild. The log lists every dropped row with its reason, and
the counts per reason are printed. Exits non-zero, with no output file left behind, when no row is left; the output and
the log must be distinct paths, neither of them a source.

--drop-ids F (a JSON list of item ids, each in some source) drops those rows with the reason "matches a hand-heldout
task": the items the isolation check finds equal to a hand-written held-out task. The header records F and its sha256.
"""

import argparse
import json
import os
import sys
from pathlib import Path

import tasksets
from tasksets import ROLE_REGION
from generate import eligible, sha256_of
from vgen.families import FAMILIES, Refused, validate_params
from vgen.items import identity

HELDOUT_MATCH = "matches a hand-heldout task"


def filter_rows(rows: list, split: str, drop_ids: frozenset = frozenset()) -> tuple[list, list]:
    """(kept rows, dropped [{"row", "reason", "detail"}]) for rows in order; a row whose id is in ``drop_ids`` is
    dropped as HELDOUT_MATCH."""
    families, kept, dropped, seen = set(eligible(split)), [], [], set()
    for r in rows:
        if r["id"] in drop_ids:
            dropped.append({"row": r, "reason": HELDOUT_MATCH, "detail": r["id"]})
        elif r["family"] not in families:
            dropped.append({"row": r, "reason": f"family not eligible for {split}", "detail": r["family"]})
        elif identity(r["family"], r["params"]) in seen:
            dropped.append({"row": r, "reason": "duplicate identity", "detail": r["id"]})
        else:
            try:
                validate_params(FAMILIES[r["family"]], r["params"], ROLE_REGION[split])
            except Refused as e:
                dropped.append({"row": r, "reason": f"{r['family']}: refused shape", "detail": str(e)})
                continue
            except ValueError as e:
                dropped.append({"row": r, "reason": f"{r['family']}: not a {split} draw", "detail": str(e)})
                continue
            seen.add(identity(r["family"], r["params"]))
            kept.append(r)
    return kept, dropped


def reject_aliases(out: Path, log: Path, inputs: list[Path]) -> None:
    """SystemExit when the output, its temporary file or the log is one of the others, or is any input (a source or
    the drop list), by path or by file identity."""
    def same(a: Path, b: Path) -> bool:
        return a.resolve() == b.resolve() or (a.exists() and b.exists() and os.path.samefile(a, b))

    written = (("--out", out), ("--out's temporary file", temporary(out)), ("--log", log))
    for i, (name, path) in enumerate(written):
        for other, other_path in written[i + 1:]:
            if same(path, other_path):
                sys.exit(f"{name} {path} is also {other}")
        for src in inputs:
            if same(path, src):
                sys.exit(f"{name} {path} is the input {src}; inputs are never written")


def temporary(out: Path) -> Path:
    """Where the output is written before it is renamed into place."""
    return out.with_name(out.name + ".tmp")


def read_sources(sources: list[Path]) -> list:
    """Every row of every source, in order, each with its ``source`` (display path, sha256, 1-based row number)."""
    rows = []
    for m in sources:
        digest = sha256_of(m)
        for i, r in enumerate(tasksets.read_rows(m)[1], start=1):
            rows.append({**r, "source": {"manifest": tasksets.display_path(m), "sha256": digest, "row": i}})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--split", choices=sorted(ROLE_REGION), required=True)
    ap.add_argument("--out", type=Path, required=True, help="the filtered manifest")
    ap.add_argument("--log", type=Path, required=True, help="JSON list of dropped rows with reasons")
    ap.add_argument("--drop-ids", type=Path, help="JSON list of item ids to drop as matching a hand-heldout task")
    ap.add_argument("manifests", type=Path, nargs="+")
    args = ap.parse_args(argv)

    reject_aliases(args.out, args.log, args.manifests + ([args.drop_ids] if args.drop_ids else []))
    try:
        rows = read_sources(args.manifests)
    except (OSError, ValueError, KeyError) as e:
        args.out.unlink(missing_ok=True)
        sys.exit(f"cannot read a source manifest: {e}")
    drop_ids = frozenset()
    if args.drop_ids:
        try:
            listed = json.loads(args.drop_ids.read_text())
        except (OSError, ValueError) as e:
            args.out.unlink(missing_ok=True)
            sys.exit(f"cannot read --drop-ids {args.drop_ids}: {e}")
        if type(listed) is not list or not all(type(i) is str for i in listed):
            args.out.unlink(missing_ok=True)
            sys.exit(f"--drop-ids {args.drop_ids} is not a JSON list of item ids")
        unknown = sorted(set(listed) - {r["id"] for r in rows})
        if unknown:
            args.out.unlink(missing_ok=True)
            sys.exit(f"--drop-ids lists ids no source holds: {unknown}")
        drop_ids = frozenset(listed)
    kept, dropped = filter_rows(rows, args.split, drop_ids)
    counts = {}
    for d in dropped:
        counts[d["reason"]] = counts.get(d["reason"], 0) + 1
    args.log.write_text(json.dumps(dropped, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"rows": len(rows), "kept": len(kept), "dropped": counts}, sort_keys=True))
    if not kept:
        args.out.unlink(missing_ok=True)  # an older output must not pass for this run's
        print("no row passes; no manifest written", file=sys.stderr)
        return 1
    header = {
        "split": args.split,
        "kept": len(kept),
        "filtered_from": [{"manifest": tasksets.display_path(m), "sha256": sha256_of(m)} for m in args.manifests],
        **({"dropped_ids": {"file": tasksets.display_path(args.drop_ids), "sha256": sha256_of(args.drop_ids),
                            "reason": HELDOUT_MATCH}} if args.drop_ids else {}),
    }
    tmp = temporary(args.out)
    tmp.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in [header] + kept))
    tmp.replace(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
