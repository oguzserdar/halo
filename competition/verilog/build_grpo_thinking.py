#!/usr/bin/env python3
"""Halo offline-GRPO rows from Lightning's own thinking-on answers (owner, 8 Dec: LoRA offline GRPO aimed at
overthinking).

    python3 build_grpo_thinking.py --tasks items/train-seed1 --nebius-tokenizer <tokenizer.json> \
        --run <dir of chip/nebius_lightning.py output> [--run <dir> ...] --max-pass-tokens 12288 \
        --target-completions 1200 --seed 20261213 --out rows.jsonl --manifest manifest.json

Each --run is one sampler output folder: its accepted.jsonl (exact turns, with .settings.json) is read through
train_intake.load (every train-only, held-out, reference and exact-turn guard), and its lightning.jsonl gives the
answers cut at max_tokens (rebuild status "truncated"), checked here: the same item checks, the run's own settings,
seed and model, the Nebius exact-turn fields except the end of turn, and the sampled ids decoding to the saved text
under the pinned tokenizer (canonical encodings only). Runs sampled with a system prompt are refused: GRPO trains on
the eval's own prompt.

Reward is strict and binary: 1.0 for a full pass (score.py reward 1.0 with an explicit endmodule), 0.0 for anything
else, cut-offs and loops included (owner rule: they are the negatives that teach the model to stop). A pass longer
than --max-pass-tokens is left out of its group, never truncated and rewarded; a failure of any length stays (Halo
cuts it at max_completion_length with no EOS, so it is taught as a bad prefix, never as a place to stop).

Every completion is the model's own turn exactly: "<think>\\n" + emitted_text (the decoded sampled ids), so the
rendered assistant turn is the served prefill and then the sampled tokens. A group needs at least one pass and one
failure. Groups are drawn in a seeded order until --target-completions is reached, with --max-family-share capping any
family's share of the groups.
"""

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import train_intake  # noqa: E402
from eval import answers  # noqa: E402
from eval.answers import request_seed  # noqa: E402
from prompts import task_messages  # noqa: E402
from tasksets import hand_splits, heldout_families  # noqa: E402

THINK_OPEN = train_intake.THINK_OPEN
# Tokens Halo counts around a pass's sampled ids (without its <|im_end|>): the served header
# "<|im_start|>assistant\n<think>\n" (6), the <|im_end|> and the template's newline after it. A pass is kept only if the
# whole turn fits max_completion_length, so none is cut and still rewarded.
PASS_OVERHEAD = 8


def install_score_cache(path: Path) -> dict:
    """score.score is deterministic for a task folder and an answer: verdicts are kept in ``path`` (JSON) so a rebuild
    re-scores only answers it has not seen. Returns the cache, saved by the caller."""
    cache = json.loads(path.read_text()) if path.exists() else {}
    real = train_intake.score.score

    def cached(task_dir, content, **kw):
        key = hashlib.sha256(json.dumps([str(task_dir), content, sorted(kw.items())]).encode()).hexdigest()
        if key not in cache:
            cache[key] = real(task_dir, content, **kw)
        return cache[key]
    train_intake.score.score = cached
    return cache


def load_tokenizer(path: Path):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != train_intake.NEBIUS_TOKENIZER_SHA256:
        raise SystemExit(f"{path} is not the pinned Lightning tokenizer")
    from tokenizers import Tokenizer  # noqa: PLC0415
    return Tokenizer.from_str(data.decode())


def truncated_problem(c: dict, settings: dict, tok, allow_non_canonical: bool = False) -> str | None:
    """Why a lightning.jsonl record is not a usable cut-off: a turn of this run cut at max_tokens, every Nebius field
    of an exact turn but the end of turn, ids that decode to the saved text and are its canonical encoding."""
    ids = c.get("completion_token_ids")
    checks = (
        ((c.get("rebuild") or {}).get("status") == "truncated", "rebuild status is not truncated"),
        (c.get("finish_reason") in train_intake.CUT_FINISH_REASONS, "finish_reason is not length"),
        (c.get("served_model") == train_intake.NEBIUS_MODEL, "served_model"),
        (c.get("provider") == "nebius", "provider"),
        (c.get("emitted_tokenizer_sha256") == train_intake.NEBIUS_TOKENIZER_SHA256, "tokenizer pin"),
        (isinstance(ids, list) and len(ids) == settings.get("max_tokens")
         and all(isinstance(t, int) and not isinstance(t, bool) for t in ids), "ids are not max_tokens integers"),
        (c.get("source") == f"model:{settings.get('model')}", "source is not the run's model"),
        (c.get("task") in settings.get("tasks", []), "task not in the run"),
        (isinstance(c.get("sample_index"), int) and 0 <= c["sample_index"] < settings.get("n", 0), "sample_index"),
        (c.get("request_seed") == request_seed(settings.get("seed"), c.get("task"), c.get("sample_index")),
         "request_seed is not the run's"),
        (isinstance(c.get("emitted_text"), str) and THINK_OPEN.strip() not in c.get("emitted_text", "x"),
         "no emitted_text, or one holding <think>"))
    bad = next((why for ok, why in checks if not ok), None)
    if bad:
        return bad
    if tok.decode(ids, skip_special_tokens=False) != c["emitted_text"]:
        return "ids do not decode to emitted_text"
    if not allow_non_canonical and tok.encode(c["emitted_text"], add_special_tokens=False).ids != ids:
        return "ids are not the text's canonical encoding"
    return None


def read_run(run: Path, tasks: str, tok, allow_non_canonical: bool = False):
    """(scored passes and failures from accepted.jsonl, usable cut-offs from lightning.jsonl, intake, problems)."""
    accepted = run / "accepted.jsonl"
    settings = json.loads((run / "accepted.jsonl.settings.json").read_text())
    if any(k in settings for k in train_intake.SYSTEM_PROMPT_KEYS):
        raise SystemExit(f"{run}: sampled with a system prompt; GRPO groups come from the eval's own prompt")
    if settings.get("origin") != "base-nebius":
        raise SystemExit(f"{run}: origin {settings.get('origin')!r}; this builder reads base-nebius runs")
    if json.loads((run / "lightning.jsonl.settings.json").read_text()) != settings:
        raise SystemExit(f"{run}: lightning.jsonl and accepted.jsonl hold different settings")
    intake = train_intake.load(accepted, False, tasks, None, None, True)
    records = {}
    for _, c in answers.records(accepted):
        records[c["completion_id"]] = c
    scored = []
    for x in intake.scored:
        c = records[x["completion_id"]]
        canonical = c.get("emitted_canonical") is True and not x.get("no_base_row")
        if not canonical and not allow_non_canonical:
            continue
        scored.append({"task": x["task"], "completion_id": x["completion_id"], "kind": "scored",
                       "token_check": "ids" if canonical else "text",
                       "reward": 1.0 if (x["reward"] == 1.0 and x["endmodule"]) else 0.0,
                       "tokens": len(c["completion_token_ids"]) - 1, "text": c["emitted_text"]})
    taskset = intake.taskset
    hand_heldout, held_families = set(hand_splits()["heldout"]), heldout_families()
    cut, problems = [], Counter()
    seen = set(records)
    for n, c in answers.records(run / "lightning.jsonl"):
        if (c.get("rebuild") or {}).get("status") != "truncated":
            continue
        train_intake.check_item(n, c, taskset, hand_heldout, held_families)  # SystemExit on a held-out item
        why = truncated_problem(c, settings, tok, allow_non_canonical)
        if why or c["completion_id"] in seen:
            problems[why or "duplicate completion_id"] += 1
            continue
        seen.add(c["completion_id"])
        canonical = tok.encode(c["emitted_text"], add_special_tokens=False).ids == c["completion_token_ids"]
        cut.append({"task": c["task"], "completion_id": c["completion_id"], "kind": "cutoff", "reward": 0.0,
                    "token_check": "ids" if canonical else "text",
                    "tokens": len(c["completion_token_ids"]), "text": c["emitted_text"]})
    return scored, cut, intake, dict(problems), settings


def declaration_fail(task_dir: str, emitted_text: str) -> bool:
    """Whether a failing answer fails only by the declaration habit: the mechanical fix (train_intake.repaired_answer,
    as results/rescore.py applies it) turns it into a full pass."""
    content = emitted_text.rsplit("</think>", 1)[-1]
    if train_intake.score.score(task_dir, content).get("status") != "compile_fail":
        return False
    full = train_intake.score.score(task_dir, content, full_log=True)
    fixed, _, _ = train_intake.repaired_answer(content, full["module"], full.get("compile_log") or full.get("reason") or "")
    return fixed is not None and train_intake.score.score(task_dir, fixed).get("reward") == 1.0


def truncated_pass(x: dict, tok, cap: int, seed: int) -> dict | None:
    """A budget-truncated copy of a verified pass longer than the cap (owner, 10 Dec; Nemotron 3 Nano's truncated-trace
    SFT): its thinking cut at the last paragraph break before a seeded 8,000-12,000-token target, the think block
    closed, and the model's own final answer kept unchanged (the scorer re-checks it). None when no break fits or the
    result would still not fit the cap. Own-model text only; its manifest kind is "truncated"."""
    text = x["text"]
    if "</think>" not in text:
        return None
    think, tail = text.split("</think>", 1)
    rng = random.Random(f"{seed}/{x['completion_id']}")
    ids = tok.encode(think, add_special_tokens=False).ids
    target = rng.randrange(8000, 12001)
    if len(ids) <= target:
        return None
    head = tok.decode(ids[:target], skip_special_tokens=False)
    cut = head.rfind("\n\n")
    if cut < len(head) // 2:
        return None
    new = think[:cut].rstrip("\n") + "\n</think>" + tail
    if not new.startswith(think[:cut]):
        return None
    n = len(tok.encode(new, add_special_tokens=False).ids)
    if n + PASS_OVERHEAD > cap:
        return None
    answer = new.rsplit("</think>", 1)[-1]
    if x.get("task_dir") and train_intake.score.score(x["task_dir"], answer).get("reward") != 1.0:
        return None
    return dict(x, kind="truncated", token_check="truncated", tokens=n, text=new,
                completion_id=x["completion_id"] + "#trunc", cut_chars=cut)


def length_rewards(items: list) -> list:
    """Kimi k1.5 length term over one group: lambda = 0.5 - (L - L_min) / (L_max - L_min) (0 when every length is
    equal); a pass scores 1 + lambda, a failure min(0, lambda) (a cut-off is the longest, so -0.5), and a failure the
    declaration fix would pass scores -0.5."""
    lengths = [x["tokens"] for x in items]
    lo, hi = min(lengths), max(lengths)
    out = []
    for x in items:
        lam = 0.5 - (x["tokens"] - lo) / (hi - lo) if hi > lo else 0.0
        out.append(round(1.0 + lam, 4) if x["reward"] == 1.0 else (-0.5 if x.get("decl") else round(min(0.0, lam), 4)))
    return out


def read_vllm_run(path: Path, tasks: str, tok, model_revision: str, decl: bool = False):
    """(scored passes and failures, usable cut-offs, intake, problems, settings) from one annotated vLLM
    sample_completions file (annotate_emitted.py): the trained model's own thinking-on answers at the eval settings.
    Scored answers go through train_intake.load like every SFT row; a cut-off must be max_tokens integer ids from this
    run, and its text is those ids decoded. Canonical answers only."""
    settings = json.loads(Path(str(path) + ".settings.json").read_text())
    if any(k in settings for k in train_intake.SYSTEM_PROMPT_KEYS):
        raise SystemExit(f"{path}: sampled with a system prompt; GRPO groups come from the eval's own prompt")
    intake = train_intake.load(path, False, tasks, model_revision, None, True)
    records = {c["completion_id"]: c for _, c in answers.records(path)}
    scored = []
    for x in intake.scored:
        c = records[x["completion_id"]]
        if c.get("emitted_canonical") is not True or x.get("no_base_row"):
            continue
        reward = 1.0 if (x["reward"] == 1.0 and x["endmodule"]) else 0.0
        scored.append({"task": x["task"], "completion_id": x["completion_id"], "kind": "scored", "token_check": "ids",
                       "reward": reward, "tokens": len(c["completion_token_ids"]) - 1, "text": c["emitted_text"],
                       "task_dir": c["task_dir"],
                       "decl": decl and reward == 0.0 and declaration_fail(c["task_dir"], c["emitted_text"])})
    taskset = intake.taskset
    hand_heldout, held_families = set(hand_splits()["heldout"]), heldout_families()
    cut, problems = [], Counter()
    for n, c in answers.records(path):
        if c.get("finish_reason") not in train_intake.CUT_FINISH_REASONS:
            continue
        train_intake.check_item(n, c, taskset, hand_heldout, held_families)  # SystemExit on a held-out item
        ids = c.get("completion_token_ids")
        why = None
        if not (isinstance(ids, list) and len(ids) == settings.get("max_tokens")
                and all(isinstance(t, int) and not isinstance(t, bool) for t in ids)):
            why = "ids are not max_tokens integers"
        elif c.get("task") not in settings.get("tasks", []) or c.get("source") != f"model:{settings.get('model')}":
            why = "task or source not the run's"
        elif c.get("request_seed") != request_seed(settings.get("seed"), c.get("task"), c.get("sample_index")):
            why = "request_seed is not the run's"
        if why:
            problems[why] += 1
            continue
        text = tok.decode(ids, skip_special_tokens=False)
        if THINK_OPEN.strip() in text or tok.encode(text, add_special_tokens=False).ids != ids:
            problems["not canonical or holds <think>"] += 1
            continue
        cut.append({"task": c["task"], "completion_id": c["completion_id"], "kind": "cutoff", "reward": 0.0,
                    "token_check": "ids", "tokens": len(ids), "text": text})
    return scored, cut, intake, dict(problems), settings


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--run", type=Path, action="append", default=[])
    ap.add_argument("--vllm-run", type=Path, action="append", default=[],
                    help="an annotated vLLM sample_completions file of the trained model (annotate_emitted.py)")
    ap.add_argument("--truncate-long-passes", action="store_true",
                    help="a verified pass over the cap is kept as its budget-truncated copy (truncated_pass)")
    ap.add_argument("--length-reward", action="store_true",
                    help="round 3: Kimi k1.5 length term in each group (length_rewards); all-pass groups count")
    ap.add_argument("--model-revision", help="the served revision of --vllm-run files (their settings' model_revision)")
    ap.add_argument("--nebius-tokenizer", type=Path, required=True)
    ap.add_argument("--max-pass-tokens", type=int, required=True)
    ap.add_argument("--target-completions", type=int, required=True)
    ap.add_argument("--max-family-share", type=float, default=0.2)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--score-cache", type=Path, help="JSON file of verdicts kept between builds")
    ap.add_argument("--allow-non-canonical", action="store_true",
                    help="owner, 9 Dec, only if cut-offs < ~60: also take answers whose sampled ids are not their text's "
                         "canonical encoding; Halo trains the canonical re-tokenization (manifest token_check text)")
    a = ap.parse_args()
    if a.seed in (1234, 2234, 3234):
        raise SystemExit("evaluation seeds are for scoring only")
    if not a.run and not a.vllm_run:
        raise SystemExit("give --run or --vllm-run")
    if a.vllm_run and not a.model_revision:
        raise SystemExit("--vllm-run needs --model-revision")
    train_intake.verify_outputs_apart([a.out, a.manifest], [p / f for p in a.run for f in
                                                            ("accepted.jsonl", "lightning.jsonl")] + a.vllm_run)
    train_intake.nebius_tokenizer_path = a.nebius_tokenizer
    tok = load_tokenizer(a.nebius_tokenizer)
    cache = install_score_cache(a.score_cache) if a.score_cache else None
    pool, runs, taskset = {}, [], None
    for run in a.run:
        scored, cut, intake, problems, settings = read_run(run, a.tasks, tok, a.allow_non_canonical)
        taskset = intake.taskset
        runs.append({"run": str(run), "accepted_sha256": answers.file_sha256(run / "accepted.jsonl"),
                     "lightning_sha256": answers.file_sha256(run / "lightning.jsonl"),
                     "settings_sha256": answers.file_sha256(run / "accepted.jsonl.settings.json"),
                     "seed": settings["seed"], "n": settings["n"], "scored": len(scored), "cutoffs": len(cut),
                     "cutoffs_refused": problems})
        for x in scored + cut:
            pool.setdefault(x["task"], []).append(x)
    for path in a.vllm_run:
        scored, cut, intake, problems, settings = read_vllm_run(path, a.tasks, tok, a.model_revision, a.length_reward)
        taskset = intake.taskset
        runs.append({"vllm_run": str(path), "sha256": answers.file_sha256(path), "seed": settings["seed"],
                     "n": settings["n"], "scored": len(scored), "cutoffs": len(cut), "cutoffs_refused": problems})
        for x in scored + cut:
            pool.setdefault(x["task"], []).append(x)
    groups, long_passes = [], 0
    for task_id, items in sorted(pool.items()):
        kept = []
        for x in items:
            if x["reward"] == 1.0 and x["tokens"] + PASS_OVERHEAD > a.max_pass_tokens:
                long_passes += 1
                t = truncated_pass(x, tok, a.max_pass_tokens, a.seed) if a.truncate_long_passes else None
                if t:
                    kept.append(t)
                continue
            kept.append(x)
        rewards = [x["reward"] for x in kept]
        if a.length_reward and len(kept) >= 2:
            shaped = length_rewards(kept)
            kept = [dict(x, binary=x["reward"], reward=r) for x, r in zip(kept, shaped)]
            if len(set(shaped)) > 1:
                groups.append((task_id, kept))
        elif 1.0 in rewards and 0.0 in rewards:
            groups.append((task_id, kept))
    # Groups holding a cut-off first (the overthinking negatives this run is for), each part in a seeded order.
    order = sorted(groups, key=lambda g: (not any(x["kind"] == "cutoff" for x in g[1]),
                                          hashlib.sha256(f"{a.seed}/{g[0]}".encode()).hexdigest()))
    mean_size = (sum(len(k) for _, k in order) / len(order)) if order else 1.0
    family_limit = max(1, round(a.max_family_share * a.target_completions / mean_size)) if a.max_family_share else None
    per_family, chosen, total = Counter(), [], 0
    for task_id, kept in order:
        fam = taskset.get(task_id).family
        if total >= a.target_completions:
            break
        if family_limit and per_family[fam] >= family_limit:
            continue
        per_family[fam] += 1
        chosen.append((task_id, kept))
        total += len(kept)
    rows, lines = [], []
    rng = random.Random(a.seed)
    for i, (task_id, kept) in enumerate(chosen):
        kept = sorted(kept, key=lambda x: x["completion_id"])
        rng.shuffle(kept)
        rows.append({"prompt": task_messages(taskset.get(task_id)),
                     "completions": [[{"role": "assistant", "content": THINK_OPEN + x["text"]}] for x in kept],
                     "rewards": [x["reward"] for x in kept]})
        lines.append({"row": i, "task_id": task_id, "family": taskset.get(task_id).family,
                      "completion_ids": [x["completion_id"] for x in kept], "kinds": [x["kind"] for x in kept],
                      "tokens": [x["tokens"] for x in kept], "rewards": [x["reward"] for x in kept],
                      "token_checks": [x["token_check"] for x in kept],
                      "binary": [x.get("binary", x["reward"]) for x in kept], "decl": [bool(x.get("decl")) for x in kept]})
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    flat = [t for line in lines for t in line["tokens"]]
    summary = {
        "taskset": taskset.name, "taskset_digest": taskset.digest, "runs": runs, "reward": "binary: 1.0 full pass, else 0.0",
        "max_pass_tokens": a.max_pass_tokens, "passes_left_out_over_cap": long_passes,
        "truncated_passes_added": sum(k == "truncated" for line in lines for k in line["kinds"]),
        "mixed_groups_available": len(groups), "family_limit_groups": family_limit,
        "groups_with_a_cutoff_available": sum(any(x["kind"] == "cutoff" for x in k) for _, k in groups),
        "cutoffs_available_in_mixed_groups": sum(x["kind"] == "cutoff" for _, k in groups for x in k), "groups_written": len(rows), "completions_written": len(flat),
        "passes": sum(b == 1.0 for line in lines for b in line["binary"]),
        "declaration_fails": sum(bool(d) for line in lines for d in line["decl"]),
        "cutoffs": sum(k == "cutoff" for line in lines for k in line["kinds"]),
        "groups_per_family": dict(sorted(Counter(line["family"] for line in lines).items())),
        "tokens_in_completions": sum(flat), "tokens_counted_at_cap": sum(min(t, a.max_pass_tokens) for t in flat),
        "allow_non_canonical": a.allow_non_canonical,
        "text_checked_completions": sum(t == "text" for line in lines for t in line["token_checks"]),
        "seed": a.seed, "rows_sha256": hashlib.sha256(text.encode()).hexdigest()}
    if cache is not None:
        a.score_cache.write_text(json.dumps(cache))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(text)
    a.manifest.write_text(json.dumps({"summary": summary, "rows": lines}, indent=1) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "runs"}, indent=1))


if __name__ == "__main__":
    main()
