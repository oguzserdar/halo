#!/usr/bin/env python3
"""GRPO groups for the IN-DISTRIBUTION model only (owner, 9 Dec): fresh-seed items of the test families (items-id/*,
item-level funcdedupe against dev and official). train_intake refuses held-out families by design, to protect the
family-transfer result, so this builder scores directly with score.py and is never used for that result.
Same rules as build_grpo_thinking.py --length-reward: canonical answers only, a pass is reward 1.0 with endmodule,
passes longer than the cap left out, cut-offs are max_tokens ids decoded, Kimi k1.5 length term per group,
declaration-only failures -0.5, groups kept when their rewards differ.
    python3 build_grpo_indist.py --vllm-run <annotated.jsonl>... --nebius-tokenizer T --max-pass-tokens 16384 \
        --seed S --out rows.jsonl --manifest rows.manifest.json"""
import argparse, hashlib, json, random, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_grpo_thinking as B
import score
from eval import answers
from eval.answers import request_seed
from prompts import task_messages
from tasksets import load_taskset


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vllm-run", type=Path, action="append", required=True)
    ap.add_argument("--nebius-tokenizer", type=Path, required=True)
    ap.add_argument("--max-pass-tokens", type=int, required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--score-cache", type=Path)
    ap.add_argument("--truncate-long-passes", action="store_true",
                    help="keep a verified pass over the cap as its budget-truncated copy (build_grpo_thinking.truncated_pass)")
    a = ap.parse_args()
    tok = B.load_tokenizer(a.nebius_tokenizer)
    cache = B.install_score_cache(a.score_cache) if a.score_cache else None
    sc = B.train_intake.score.score  # the cached scorer when installed
    pool, tasksets, problems, runs = {}, {}, Counter(), []
    for path in a.vllm_run:
        settings = json.loads(Path(str(path) + ".settings.json").read_text())
        if any(k in settings for k in B.train_intake.SYSTEM_PROMPT_KEYS):
            raise SystemExit(f"{path}: sampled with a system prompt")
        ts = tasksets.setdefault(settings["taskset"], load_taskset(settings["taskset"]))
        if not settings["taskset"].startswith("items-id/") or settings.get("taskset_digest") != ts.digest:
            raise SystemExit(f"{path}: not an items-id set at its current digest")
        rec = json.loads(Path(f"{settings['taskset']}.funcdedupe.json").read_text())
        if rec.get("digest") != ts.digest or not rec.get("passed"):
            raise SystemExit(f"{settings['taskset']}: no passing funcdedupe record at this digest")
        n = 0
        for _, c in answers.records(path):
            ids = c.get("completion_token_ids")
            if c.get("task") not in settings["tasks"] or c.get("source") != f"model:{settings['model']}" \
                    or c.get("request_seed") != request_seed(settings["seed"], c["task"], c["sample_index"]):
                problems["not this run's record"] += 1
                continue
            if c.get("finish_reason") == "stop":
                if c.get("emitted_canonical") is not True:
                    problems["not canonical"] += 1
                    continue
                text = c["emitted_text"]
                content = text.rsplit("</think>", 1)[-1]
                v = sc(c["task_dir"], content)
                reward = 1.0 if (v.get("reward") == 1.0 and "endmodule" in content) else 0.0
                x = {"task": c["task"], "completion_id": c["completion_id"], "kind": "scored", "token_check": "ids",
                     "reward": reward, "tokens": len(ids) - 1, "text": text,
                     "decl": reward == 0.0 and B.declaration_fail(c["task_dir"], text)}
            elif c.get("finish_reason") in B.train_intake.CUT_FINISH_REASONS:
                if not (isinstance(ids, list) and len(ids) == settings["max_tokens"]):
                    problems["cut ids are not max_tokens"] += 1
                    continue
                text = tok.decode(ids, skip_special_tokens=False)
                if B.THINK_OPEN.strip() in text or tok.encode(text, add_special_tokens=False).ids != ids:
                    problems["cut not canonical"] += 1
                    continue
                x = {"task": c["task"], "completion_id": c["completion_id"], "kind": "cutoff", "token_check": "ids",
                     "reward": 0.0, "tokens": len(ids), "text": text, "decl": False}
            else:
                problems[f"finish_reason {c.get('finish_reason')}"] += 1
                continue
            x["taskset"] = settings["taskset"]
            x["task_dir"] = c["task_dir"]
            x["completion_id"] = f"{c['completion_id']}@seed{settings['seed']}"  # each try is its own n=1 run
            pool.setdefault((settings["taskset"], c["task"]), []).append(x)
            n += 1
        runs.append({"vllm_run": str(path), "sha256": answers.file_sha256(path), "taskset": settings["taskset"],
                     "seed": settings["seed"], "records_used": n})
    rows, lines, long_passes = [], [], 0
    rng = random.Random(a.seed)
    for (tsname, task_id), items in sorted(pool.items()):
        kept = []
        for x in items:
            if x["reward"] == 1.0 and x["tokens"] + B.PASS_OVERHEAD > a.max_pass_tokens:
                long_passes += 1
                t = B.truncated_pass(x, tok, a.max_pass_tokens, a.seed) if a.truncate_long_passes else None
                if t:
                    kept.append(t)
                continue
            kept.append(x)
        if len(kept) < 2:
            continue
        shaped = B.length_rewards(kept)
        if len(set(shaped)) < 2:
            continue
        kept = [dict(x, binary=x["reward"], reward=r) for x, r in zip(kept, shaped)]
        kept = sorted(kept, key=lambda x: x["completion_id"])
        rng.shuffle(kept)
        t = tasksets[tsname].get(task_id)
        rows.append({"prompt": task_messages(t),
                     "completions": [[{"role": "assistant", "content": B.THINK_OPEN + x["text"]}] for x in kept],
                     "rewards": [x["reward"] for x in kept]})
        lines.append({"row": len(lines), "taskset": tsname, "task_id": task_id, "family": t.family,
                      "completion_ids": [x["completion_id"] for x in kept], "kinds": [x["kind"] for x in kept],
                      "tokens": [x["tokens"] for x in kept], "rewards": [x["reward"] for x in kept],
                      "token_checks": [x["token_check"] for x in kept], "binary": [x["binary"] for x in kept],
                      "decl": [bool(x["decl"]) for x in kept]})
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    summary = {"model": "in-distribution (test families, fresh instances)", "runs": runs, "problems": dict(problems),
               "groups_written": len(rows), "completions_written": sum(len(l["rewards"]) for l in lines),
               "passes": sum(b == 1.0 for l in lines for b in l["binary"]),
               "declaration_fails": sum(d for l in lines for d in l["decl"]),
               "cutoffs": sum(k == "cutoff" for l in lines for k in l["kinds"]),
               "passes_left_out_over_cap": long_passes,
               "truncated_passes_added": sum(k == "truncated" for l in lines for k in l["kinds"]),
               "groups_per_family": dict(Counter(l["family"] for l in lines)),
               "rows_sha256": hashlib.sha256(text.encode()).hexdigest(), "seed": a.seed}
    if cache is not None:
        a.score_cache.write_text(json.dumps(cache))
    a.out.write_text(text)
    a.manifest.write_text(json.dumps({"summary": summary, "rows": lines}, indent=1) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "runs"}, indent=1))


if __name__ == "__main__":
    main()
