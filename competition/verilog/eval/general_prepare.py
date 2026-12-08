#!/usr/bin/env python3
"""Prepare the general-ability check's items from pinned dataset revisions (needs pyarrow; downloads once).

  python3 -m eval.general_prepare --out data/general [--selection eval/general_selection.json]

Writes <out>/items.jsonl (area, id, stratum, prompt, gold) and <out>/selection.json (seed, sources, sizes, every
selected id and stratum, and the selection digest that `general_check run`, `score` and `gate` check). Raw files are
cached under <out>/raw and fetched only when missing. A requested size larger than the source stops the command.
--selection also writes the manifest to that path (the committed copy is eval/general_selection.json).
"""

import argparse
import json
import random
import sys
import urllib.request
from pathlib import Path

import pyarrow.parquet as pq

from eval.general_check import SIZES, selection_digest

HF = "https://huggingface.co/datasets/{repo}/resolve/{rev}/{path}"
SOURCES = {
    "ifeval": ("google/IFEval", "966cd89545d6b6acfd7638bc708b98261ca58e84", ["ifeval_input_data.jsonl"]),
    "mmlupro": (
        "TIGER-Lab/MMLU-Pro",
        "b189ec765aa7ed75c8acfea42df31fdae71f97be",
        ["data/test-00000-of-00001.parquet"],
    ),
    "gsm8k": ("openai/gsm8k", "740312add88f781978c0658806c59bc2815b9866", ["main/test-00000-of-00001.parquet"]),
    "bfcl": (
        "gorilla-llm/Berkeley-Function-Calling-Leaderboard",
        "61fc0608cfd831fcfbbaa676ebdfef0ed963eeda",
        [
            "BFCL_v3_simple.json",
            "possible_answer/BFCL_v3_simple.json",
            "BFCL_v3_multiple.json",
            "possible_answer/BFCL_v3_multiple.json",
        ],
    ),
}
SELECTION_SEED = 20261204
LETTERS = "ABCDEFGHIJ"


def _fetch(repo: str, rev: str, path: str, dest: Path) -> Path:
    """The raw file, cached under dest/raw/<repo>/<revision>/<path> so a changed pin never reuses a stale file."""
    target = dest / "raw" / repo.replace("/", "__") / rev / path
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(HF.format(repo=repo, rev=rev, path=path), timeout=120) as r:
            target.write_bytes(r.read())
    return target


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _sample(rows: list, n: int, rng: random.Random, name: str) -> list:
    if n > len(rows):
        raise SystemExit(f"{name}: {n} requested, the source holds {len(rows)}")
    return rng.sample(rows, n)


def _stratified(rows: list[dict], key: str, n: int, rng: random.Random) -> list[dict]:
    """n rows, each group of `key` represented in proportion (largest remainder), ordered by group then index."""
    if n > len(rows):
        raise SystemExit(f"stratified by {key}: {n} requested, the source holds {len(rows)}")
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(row[key], []).append(row)
    names = sorted(groups)
    quota = {g: n * len(groups[g]) / len(rows) for g in names}
    counts = {g: int(quota[g]) for g in names}
    for g in sorted(names, key=lambda g: quota[g] - counts[g], reverse=True)[: n - sum(counts.values())]:
        counts[g] += 1
    return [row for g in names for row in rng.sample(groups[g], counts[g])]


def bfcl_prompt(row: dict) -> str:
    question = row["question"][0][-1]["content"]
    return (
        "You can call the functions described below (JSON schema).\n\n"
        f"{json.dumps(row['function'], indent=1)}\n\n"
        f"Request: {question}\n\n"
        "Answer with exactly one function call in Python syntax and nothing else, for example "
        "[func_name(arg1=value1, arg2=value2)]. Use keyword arguments only."
    )


def prepare(out: Path) -> dict:
    rng = random.Random(SELECTION_SEED)
    raw = {area: [_fetch(repo, rev, p, out) for p in paths] for area, (repo, rev, paths) in SOURCES.items()}
    items = []
    for row in _sample(_jsonl(raw["ifeval"][0]), SIZES["ifeval"], rng, "ifeval"):
        items.append(
            {"area": "ifeval", "id": f"ifeval/{row['key']}", "stratum": "all", "prompt": row["prompt"], "gold": row}
        )
    for row in _stratified(pq.read_table(raw["mmlupro"][0]).to_pylist(), "category", SIZES["mmlupro"], rng):
        options = "\n".join(f"({LETTERS[i]}) {o}" for i, o in enumerate(row["options"]))
        prompt = (
            f"The following is a multiple choice question about {row['category']}.\n\n{row['question']}\n\n"
            f'{options}\n\nThink step by step, then finish with "The answer is (X)" where X is the letter '
            "of the correct option."
        )
        items.append({"area": "mmlupro", "id": f"mmlupro/{row['question_id']}", "stratum": row["category"],
                      "prompt": prompt, "gold": row["answer"]})
    gsm = pq.read_table(raw["gsm8k"][0]).to_pylist()
    for i in sorted(_sample(range(len(gsm)), SIZES["gsm8k"], rng, "gsm8k")):
        prompt = (
            f"{gsm[i]['question']}\n\nSolve the problem step by step, then finish with "
            '"The final answer is N" where N is a number.'
        )
        gold = gsm[i]["answer"].split("####")[-1].strip().replace(",", "")
        items.append({"area": "gsm8k", "id": f"gsm8k/{i}", "stratum": "all", "prompt": prompt, "gold": gold})
    for kind, q, a in (("simple", raw["bfcl"][0], raw["bfcl"][1]), ("multiple", raw["bfcl"][2], raw["bfcl"][3])):
        answers = {r["id"]: r["ground_truth"] for r in _jsonl(a)}
        for row in _sample(_jsonl(q), SIZES[f"bfcl_{kind}"], rng, f"bfcl_{kind}"):
            items.append({"area": "bfcl", "id": f"bfcl/{row['id']}", "stratum": kind, "prompt": bfcl_prompt(row),
                          "gold": answers[row["id"]]})
    manifest = {
        "selection_seed": SELECTION_SEED,
        "sources": SOURCES,
        "sizes": SIZES,
        "selection_digest": selection_digest(items),
        "items": [{"area": it["area"], "id": it["id"], "stratum": it["stratum"]} for it in items],
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "items.jsonl").write_text("".join(json.dumps(it, ensure_ascii=False) + "\n" for it in items))
    (out / "selection.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--selection", type=Path, help="also write the selection manifest here")
    args = ap.parse_args(argv)
    manifest = prepare(args.out)
    if args.selection:
        args.selection.write_text((args.out / "selection.json").read_text())
    counts = {a: sum(1 for it in manifest["items"] if it["area"] == a) for a in sorted(SOURCES)}
    print(f"{len(manifest['items'])} items {counts} written to {args.out}, digest {manifest['selection_digest']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
