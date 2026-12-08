"""Write the modal_sample plan for step F: the base model answers the train pool once or twice per question, so its
passing answers can join the SFT rows.

    python3 make_f_plan.py --n 1 --max-tokens 4096 --out f-base-train-n1-4k.json
    python3 make_f_plan.py --thinking on --n 1 --max-tokens 16384 --out f-base-train-think-n1-16k.json
    VERILOG_DIR=<checkout> python3 make_f_plan.py --thinking on --n 4 --max-tokens 32768 --out f-base-train-think-n4-32k.json

One step on items/train-seed1 (600 questions) at run seed 1234, thinking off or on, token ids on (the render gate
checks the rows against the ids vLLM sampled), n answers per question, capped at exactly 600 x n requests. Thinking
off takes max_tokens 4096 or 8192; thinking on, where the reasoning shares the limit, 8192 or 16384, or (owner, 5 Dec)
32768 with n 4, which also samples at make_eval_plan.NVIDIA_SAMPLING, records max_model_len (the set's prompt bound
plus 32768) and carries the running-share early stop with its --stop-file, as the 32k evals do. The base is the
pinned release, served as in the eval plans. --shards M writes M plans instead, shard I (0 <= I < M) sampling the
questions at positions I, I+M, ... in id order (the sampler's --shard I/M), each with its own output and stop file
and max_requests, so each fits one job's cap and they run in parallel (eval_pair.py --shards).

    VERILOG_DIR=<checkout> python3 make_f_plan.py --thinking on --n 4 --max-tokens 32768 --shards 7 \
        --out f-base-train-think-n4-32k.json   (writes f-base-train-think-n4-32k-shard<I>of7.json)

--pilot K (owner, 5 Dec) samples a pilot of K questions instead: a deterministic stratified subset (stratified_subset:
every family gets PILOT_FLOOR, the rest is shared in proportion to the family's size by largest remainder, then each
family's questions are drawn with random.Random(SEED) from its ids in id order), recorded in f-pilot-<K>.json and
passed to the sampler as --task-ids, split into --shards plans with --shard I/M.

    VERILOG_DIR=<checkout> python3 make_f_plan.py --thinking on --n 4 --max-tokens 32768 --pilot 150 --shards 2 \
        --out f-base-train-think-n4-32k.json   (writes f-pilot-150.json, f-base-train-think-n4-32k-pilot150-shard<I>of2.json)

--rest-of <record> (owner, 5 Dec) samples the questions of the record's taskset that are not in it, at the same seed
and settings, so the pilot's answers plus these are one sample of the whole set: recorded in f-rest-<N>.json (with
the record's sha256; the record must be of this taskset at its current digest and seed) and split like a pilot.

    VERILOG_DIR=<checkout> python3 make_f_plan.py --thinking on --n 4 --max-tokens 32768 --rest-of f-pilot-150.json \\
        --shards 6 --out f-base-train-think-n4-32k.json   (writes f-rest-450.json, ...-rest450-shard<I>of6.json)
"""

import argparse
import contextlib
import hashlib
import json
import math
import random
from pathlib import Path

from bakeoff import VERILOG, load_taskset
from make_eval_plan import LENGTH_STOP, NVIDIA_SAMPLING, PLAN_SEEDS, serve_for
from sample_job import BASE, LEGACY_MAX_TOKENS, prompt_tokens_bound

TASKS, ITEMS, SEED = "items/train-seed1", 600, 1234
PILOT_FLOOR = 4  # questions every family gets in a pilot, so each has some
CHOICES = {("off", 4096): (1, 2), ("off", 8192): (1, 2), ("on", 8192): (1, 2), ("on", 16384): (1, 2),
           ("on", 32768): (4,)}  # (thinking, max_tokens): the n each takes


def build_plan(n: int, max_tokens: int, thinking: str = "off") -> dict:
    if n not in CHOICES.get((thinking, max_tokens), ()):
        raise SystemExit(f"(thinking, --max-tokens) and --n must be one of {CHOICES}; got {(thinking, max_tokens)}, {n}")
    name = f"base-train-{'think-' if thinking == 'on' else ''}n{n}-{max_tokens // 1024}k-s{SEED}"
    long = max_tokens > LEGACY_MAX_TOKENS
    plan = {"serve": {"model": BASE.model, "revision": BASE.revision, "served_name": BASE.served_name},
            "steps": [[name, "sample",
                       ["--model-revision", BASE.revision, "--tasks", TASKS, "--n", str(n), "--seed", str(SEED),
                        "--thinking", thinking, "--token-ids", *(NVIDIA_SAMPLING if long else []),
                        *(["--stop-file", f"{{out}}/{name}.stop"] if long else []),
                        "--max-tokens", str(max_tokens), "--max-requests", str(ITEMS * n),
                        "--out", f"{{out}}/{name}.jsonl"]]]}
    if long:
        plan["max_model_len"] = prompt_tokens_bound(VERILOG, TASKS) + max_tokens
        plan["stop_if_length_share"] = dict(LENGTH_STOP)
    return plan


def build_hard_plan(ids: list[str], seed: int, model: str = "base", sft_run: str | None = None,
                    sft_step: int | None = None) -> dict:
    """One answer per listed training question (owner, 6 Dec: did the gpt-oss rows stick on the 158 hard questions,
    against v3full and a fresh base sample): thinking on, 32768, NVIDIA sampling, token ids, the early stop, at a run
    seed that is never one of the scoring seeds, served as make_eval_plan serves ``model``."""
    if seed in PLAN_SEEDS:
        raise SystemExit(f"--seed {seed} is a scoring seed {PLAN_SEEDS}; training questions use any other seed")
    if not ids or len(set(ids)) != len(ids):
        raise SystemExit("the task list must be non-empty and distinct")
    serve = serve_for(model, sft_run, sft_step)
    name = f"{model}-hard{len(ids)}-think-n1-32k-s{seed}"
    return {"serve": {"model": serve.model, "revision": serve.revision, "served_name": serve.served_name},
            "steps": [[name, "sample",
                       ["--model-revision", serve.revision, "--tasks", TASKS, "--task-ids", ",".join(ids),
                        "--n", "1", "--seed", str(seed), "--thinking", "on", "--token-ids", *NVIDIA_SAMPLING,
                        "--stop-file", f"{{out}}/{name}.stop", "--max-tokens", "32768",
                        "--max-requests", str(len(ids)), "--out", f"{{out}}/{name}.jsonl"]]],
            "max_model_len": prompt_tokens_bound(VERILOG, TASKS) + 32768,
            "stop_if_length_share": dict(LENGTH_STOP)}


def stratified_subset(tasks, total: int, floor: int, seed: int) -> list[str]:
    """``total`` task ids, in id order: ``floor`` per family plus the rest shared in proportion to each family's size
    (largest remainder, ties by family name; never more than a family holds), each family's ids drawn with
    random.Random(seed) from its ids in id order, families in name order. SystemExit if that cannot be met."""
    by_family = {}
    for task in sorted(tasks, key=lambda t: t.id):
        by_family.setdefault(task.family, []).append(task.id)
    families, size = sorted(by_family), len(tasks)
    rest = total - floor * len(families)
    if rest < 0 or any(len(by_family[f]) < floor for f in families) or total > size:
        raise SystemExit(f"a pilot of {total} with {floor} per family does not fit {len(families)} families")
    quota = {f: floor + rest * len(by_family[f]) / size for f in families}
    count = {f: min(math.floor(quota[f]), len(by_family[f])) for f in families}
    for f in sorted(families, key=lambda f: (-(quota[f] - math.floor(quota[f])), f)):
        if sum(count.values()) == total:
            break
        if count[f] < len(by_family[f]):
            count[f] += 1
    if sum(count.values()) != total:
        raise SystemExit(f"a pilot of {total} could not be shared over the families")
    rng = random.Random(seed)
    return sorted(i for f in families for i in rng.sample(by_family[f], count[f]))


def build_pilot_plans(ids: list[str], shards: int, n: int = 4, max_tokens: int = 32768,
                      thinking: str = "on", tag: str = "pilot") -> list[dict]:
    """``build_plan``'s run on the recorded subset ``ids`` (--task-ids), split into ``shards`` plans by --shard I/M,
    each with its own label, output, stop file and max_requests."""
    if not 1 <= shards <= len(ids):
        raise SystemExit(f"--shards must be 1 to {len(ids)}")
    whole = build_plan(n, max_tokens, thinking)
    [[name, kind, command]] = whole["steps"]
    plans = []
    for i in range(shards):
        label = name.replace(f"-s{SEED}", f"-{tag}{len(ids)}-s{SEED}") + f"-shard{i}of{shards}"
        args = [w.replace(f"{{out}}/{name}.", f"{{out}}/{label}.") for w in command]
        args[args.index("--max-requests") + 1] = str(len(ids[i::shards]) * n)
        at = args.index("--tasks") + 2
        args[at:at] = ["--task-ids", ",".join(ids), "--shard", f"{i}/{shards}"]
        plans.append({**whole, "steps": [[label, kind, args]]})
    return plans


def rest_ids(taskset, record: dict) -> list[str]:
    """The taskset's ids not in ``record`` (a pilot record), in id order; SystemExit unless the record is of this
    taskset at its current digest and this seed, and lists distinct ids of it, as many as its total."""
    ids = sorted(t.id for t in taskset.tasks)
    taken = record.get("tasks", [])
    if record.get("taskset") != TASKS or record.get("taskset_digest") != taskset.digest or record.get("seed") != SEED:
        raise SystemExit(f"the record is not of {TASKS} at its current digest and seed {SEED}")
    if len(set(taken)) != len(taken) or not set(taken) <= set(ids) or len(taken) != record.get("total"):
        raise SystemExit("the record's tasks are not distinct ids of the taskset, as many as its total")
    return [i for i in ids if i not in set(taken)]


def build_shard_plans(n: int, max_tokens: int, thinking: str, shards: int) -> list[dict]:
    """``build_plan``'s run split by question into ``shards`` plans (2 to ITEMS): shard I samples --shard I/M, the
    questions at positions I, I+M, ..., with its own label, output, stop file and max_requests."""
    if not 2 <= shards <= ITEMS:
        raise SystemExit(f"--shards must be 2 to {ITEMS}")
    whole = build_plan(n, max_tokens, thinking)
    [[name, kind, command]] = whole["steps"]
    plans = []
    for i in range(shards):
        label = f"{name}-shard{i}of{shards}"
        args = [w.replace(f"{{out}}/{name}.", f"{{out}}/{label}.") for w in command]
        args[args.index("--max-requests") + 1] = str(len(range(i, ITEMS, shards)) * n)
        args[args.index("--tasks") + 2:args.index("--tasks") + 2] = ["--shard", f"{i}/{shards}"]
        plans.append({**whole, "steps": [[label, kind, args]]})
    return plans


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, required=True, help="answers per question: 1 or 2 (4 at 32768)")
    ap.add_argument("--max-tokens", type=int, required=True, help="off: 4096 or 8192; on: 8192, 16384 or 32768")
    ap.add_argument("--thinking", choices=("off", "on"), default="off")
    ap.add_argument("--shards", type=int, help="split the run by question into this many plans")
    ap.add_argument("--pilot", type=int, help="sample a stratified pilot of this many questions (with --shards)")
    ap.add_argument("--rest-of", type=Path, help="sample the taskset's questions not in this pilot record (with --shards)")
    ap.add_argument("--hard-eval", type=Path, help="JSON with a 'tasks' list: one answer each (with --seed, --model)")
    ap.add_argument("--seed", type=int, help="with --hard-eval: a run seed other than the scoring seeds")
    ap.add_argument("--model", choices=("base", "sft"), default="base", help="with --hard-eval")
    ap.add_argument("--sft-run", help="with --hard-eval --model sft: the modal_G stamp")
    ap.add_argument("--sft-step", type=int, help="with --hard-eval --model sft: the merged save's step")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.hard_eval is not None:
        if a.seed is None or a.shards or a.pilot or a.rest_of or (a.n, a.max_tokens, a.thinking) != (1, 32768, "on"):
            raise SystemExit("--hard-eval takes --seed, --n 1 --max-tokens 32768 --thinking on, and no shards/pilot")
        ids = json.loads(a.hard_eval.read_text())["tasks"]
        with contextlib.chdir(VERILOG):
            known = {t.id for t in load_taskset(TASKS).tasks}
        if set(ids) - known:
            raise SystemExit(f"{len(set(ids) - known)} listed ids are not questions of {TASKS}")
        outputs = {a.out: build_hard_plan(ids, a.seed, a.model, a.sft_run, a.sft_step)}
    elif a.rest_of is not None:
        if a.shards is None or a.pilot is not None:
            raise SystemExit("--rest-of needs --shards and no --pilot")
        with contextlib.chdir(VERILOG):
            taskset = load_taskset(TASKS)
        ids = rest_ids(taskset, json.loads(a.rest_of.read_text()))
        family = {t.id: t.family for t in taskset.tasks}
        record = {"taskset": TASKS, "taskset_digest": taskset.digest, "total": len(ids), "seed": SEED,
                  "excludes": {"file": a.rest_of.name, "sha256": hashlib.sha256(a.rest_of.read_bytes()).hexdigest()},
                  "per_family": {f: sum(family[i] == f for i in ids) for f in sorted(set(family.values()))},
                  "tasks": ids}
        outputs = {a.out.with_name(f"f-rest-{len(ids)}.json"): record}
        outputs.update({a.out.with_name(f"{a.out.stem}-rest{len(ids)}-shard{i}of{a.shards}{a.out.suffix}"): plan
                        for i, plan in enumerate(build_pilot_plans(ids, a.shards, a.n, a.max_tokens, a.thinking,
                                                                   "rest"))})
    elif a.pilot is not None:
        if a.shards is None:
            raise SystemExit("--pilot needs --shards")
        with contextlib.chdir(VERILOG):
            taskset = load_taskset(TASKS)
        ids = stratified_subset(taskset.tasks, a.pilot, PILOT_FLOOR, SEED)
        family = {t.id: t.family for t in taskset.tasks}
        record = {"taskset": TASKS, "taskset_digest": taskset.digest, "total": a.pilot, "floor": PILOT_FLOOR,
                  "seed": SEED, "per_family": {f: sum(family[i] == f for i in ids) for f in sorted(set(family.values()))},
                  "tasks": ids}
        outputs = {a.out.with_name(f"f-pilot-{a.pilot}.json"): record}
        outputs.update({a.out.with_name(f"{a.out.stem}-pilot{a.pilot}-shard{i}of{a.shards}{a.out.suffix}"): plan
                        for i, plan in enumerate(build_pilot_plans(ids, a.shards, a.n, a.max_tokens, a.thinking))})
    elif a.shards is None:
        outputs = {a.out: build_plan(a.n, a.max_tokens, a.thinking)}
    else:
        outputs = {a.out.with_name(f"{a.out.stem}-shard{i}of{a.shards}{a.out.suffix}"): plan
                   for i, plan in enumerate(build_shard_plans(a.n, a.max_tokens, a.thinking, a.shards))}
    if any(path.exists() for path in outputs):
        raise SystemExit(f"{[str(p) for p in outputs if p.exists()]} exist; plans are not overwritten")
    for path, plan in outputs.items():
        path.write_text(json.dumps(plan, indent=1) + "\n")
        print(path)


if __name__ == "__main__":
    main()
