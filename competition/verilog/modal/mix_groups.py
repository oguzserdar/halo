#!/usr/bin/env python3
"""Mix built GRPO row files into one training set by group shares (owner, 9 Dec, all-families model): each source is a
rows file with its builder manifest; a share takes groups from its sources in a seeded order until its target count.
    mix_groups.py --out-a A.jsonl --out-b B.jsonl --manifest M.json --seed S \
        --part a:seqdetect:290:rows1.jsonl,rows2.jsonl --part ...
A part is slot (a or b, the training job's two files), a name, a group count, and comma-separated rows files (each
with <rows>.manifest.json beside it as the builder writes it: <name>.manifest.json for <name>.jsonl). A part with
fewer groups available than asked takes them all and says so."""
import argparse, hashlib, json, random
from pathlib import Path


def manifest_of(rows: Path) -> Path:
    return rows.with_name(rows.name[:-len(".jsonl")] + ".manifest.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-a", type=Path, required=True)
    ap.add_argument("--out-b", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--part", action="append", required=True)
    ap.add_argument("--family-filter", action="append", default=[],
                    help="name:fam1,fam2 keep only these families' groups in that part")
    a = ap.parse_args()
    filters = {f.split(":")[0]: set(f.split(":")[1].split(",")) for f in a.family_filter}
    out = {"a": [], "b": []}
    report = []
    for spec in a.part:
        slot, name, count, files = spec.split(":", 3)
        pool = []
        for f in files.split(","):
            rows = Path(f).read_text().splitlines()
            lines = json.loads(manifest_of(Path(f)).read_text())["rows"]
            assert len(rows) == len(lines), f"{f}: rows and manifest differ"
            for r, m in zip(rows, lines):
                if name in filters and m["family"] not in filters[name]:
                    continue
                pool.append((hashlib.sha256(f"{a.seed}/{name}/{f}/{m['row']}".encode()).hexdigest(), r, m, f))
        pool.sort()
        take = pool[:int(count)]
        out[slot] += [(r, dict(m, source=f, part=name)) for _, r, m, f in take]
        fams = {}
        for _, _, m, _ in take:
            fams[m["family"]] = fams.get(m["family"], 0) + 1
        report.append({"part": name, "slot": slot, "asked": int(count), "available": len(pool), "taken": len(take),
                       "completions": sum(len(m["rewards"]) for _, _, m, _ in take), "families": fams})
    rng = random.Random(a.seed)
    files = {"a": a.out_a, "b": a.out_b}
    shas = {}
    for slot in "ab":
        rng.shuffle(out[slot])
        text = "".join(r + "\n" for r, _ in out[slot])
        files[slot].write_text(text)
        shas[slot] = hashlib.sha256(text.encode()).hexdigest()
    total = sum(p["taken"] for p in report)
    for p in report:
        p["share_of_groups"] = round(p["taken"] / total, 3)
    a.manifest.write_text(json.dumps({"parts": report, "groups": total,
                                      "completions": sum(p["completions"] for p in report), "rows_sha256": shas,
                                      "rows": {s: [m for _, m in out[s]] for s in "ab"}}, indent=1) + "\n")
    print(json.dumps({"parts": report, "groups": total, "completions": sum(p["completions"] for p in report)}, indent=1))


if __name__ == "__main__":
    main()
