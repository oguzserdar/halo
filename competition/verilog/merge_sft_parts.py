#!/usr/bin/env python3
"""Merge SFT row files built per task set (build_sft_rows.py, one run per set) into the one rows file and one manifest
the training config and the render gate take.

    python3 merge_sft_parts.py --part <rows.jsonl> <manifest.json> <isolation-report.json> [--part ...] \\
        --out <merged.jsonl> --manifest <merged_manifest.json>

Each part is a builder's rows and manifest (its rows_sha256 must be its file's) and the isolation report its task set
verifies against (the main registry's report for items/train-*, a pool's own report for items-pool/*); the render
gate verifies each part against its own task set, sources and report. The rows file is the parts' files concatenated
byte for byte, in the order given. The manifest: {"summary": {"rows_sha256", "thinking", "parts": [{"taskset",
"taskset_digest", "rows_from", "rows_to", "rows_sha256", "manifest_sha256", "isolation_report"}], "rows_written",
"rows_per_origin", "generated_with", "sizing_epochs", "train_overrides"}, "parts": [each part's manifest as built]}.
Task sets differ between parts, and all parts were built with the same thinking mode."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import build_sft_rows  # noqa: E402
import train_intake  # noqa: E402


def canonical_sha256(value) -> str:
    """sha256 of ``value`` as canonical JSON (sorted keys, no spaces): the gate recomputes it from the embedded part."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def merge(parts: list) -> tuple[bytes, dict]:
    """(rows bytes, manifest) for parts given as (rows path, manifest path, isolation report path)."""
    if not parts:
        raise SystemExit("give at least one --part")
    blobs, entries, manifests, at = [], [], [], 0
    for rows_path, manifest_path, report in parts:
        blob = Path(rows_path).read_bytes()
        manifest = json.loads(Path(manifest_path).read_text())
        summary = manifest.get("summary") or {}
        if "parts" in manifest:
            raise SystemExit(f"{manifest_path} is already a merged manifest; merge the builders' parts")
        if summary.get("rows_sha256") != hashlib.sha256(blob).hexdigest():
            raise SystemExit(f"{rows_path}: its sha256 is not {manifest_path}'s rows_sha256")
        lines = blob.count(b"\n")
        if not blob.endswith(b"\n") or lines != len(manifest["rows"]):
            raise SystemExit(f"{rows_path}: {lines} lines for {len(manifest['rows'])} manifest rows")
        if not Path(report).is_file():
            raise SystemExit(f"{report}: no isolation report")
        n = len(manifest["rows"])
        entries.append({"taskset": summary.get("taskset"), "taskset_digest": summary.get("taskset_digest"),
                        "rows_from": at, "rows_to": at + n, "rows_sha256": summary["rows_sha256"],
                        "manifest_sha256": canonical_sha256(manifest),
                        "isolation_report": str(report)})
        blobs.append(blob)
        manifests.append(manifest)
        at += n
    names = [e["taskset"] for e in entries]
    if len(set(names)) != len(names):
        raise SystemExit(f"task sets {names}: each set is one part (build a set's sources together)")
    seen_tasks = {}
    for k, m in enumerate(manifests):
        for t in {r["task"] for r in m.get("rows") or []}:
            if t in seen_tasks:
                raise SystemExit(f"question {t} has rows in parts {seen_tasks[t]} and {k}: parts must not share a question "
                                 "(the per-question cap and the unsolved rule hold within one part)")
            seen_tasks[t] = k
    thinking = {bool(m["summary"].get("thinking")) for m in manifests}
    if len(thinking) != 1:
        raise SystemExit("the parts were built with different thinking modes")
    data = b"".join(blobs)
    sizing = train_intake.sizing(at, build_sft_rows.ROWS_PER_STEP)
    origins = Counter()
    for m in manifests:
        origins.update(m["summary"].get("rows_per_origin") or {})
    summary = {"rows_sha256": hashlib.sha256(data).hexdigest(), "thinking": thinking.pop(), "parts": entries,
               "rows_written": at, "rows_per_origin": dict(sorted(origins.items())),
               "generated_with": list(dict.fromkeys(g for m in manifests for g in m["summary"].get("generated_with")
                                                    or [])),
               "sizing_epochs": sizing, "train_overrides": build_sft_rows.train_overrides(sizing)}
    return data, {"summary": summary, "parts": manifests}


def main():
    ap = argparse.ArgumentParser(description="Merge per-task-set SFT rows into one rows file and one manifest.")
    ap.add_argument("--part", nargs=3, action="append", required=True, metavar=("ROWS", "MANIFEST", "ISOLATION_REPORT"))
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--manifest", required=True, type=Path)
    a = ap.parse_args()
    train_intake.verify_outputs_apart([a.out, a.manifest, build_sft_rows.temporary(a.out),
                                       build_sft_rows.temporary(a.manifest)],
                                      [Path(p) for part in a.part for p in part])
    data, manifest = merge(a.part)
    build_sft_rows.publish(a.out, data.decode(), a.manifest, json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest["summary"], indent=2))


if __name__ == "__main__":
    main()
