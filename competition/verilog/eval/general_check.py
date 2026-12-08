#!/usr/bin/env python3
"""General-ability check: does a tuned checkpoint keep the base model's instruction following, knowledge, math and
tool use? Run it on the base model first, then on the candidate, with identical serving and sampling settings.

  python3 -m eval.general_prepare --out data/general                       # pinned sets -> items (needs pyarrow)
  python3 -m eval.general_check run --items data/general --model M --model-revision REV --run greedy \\
      --out runs/base --used-for gate                                     # or --base-url; then --run s1, --run s2
  python3 -m eval.general_check score --items data/general --out runs/base --run greedy --used-for gate
  python3 -m eval.general_check gate --items data/general --base runs/base --tuned runs/tuned

Areas and scoring (one prompt-level score per item, 0 or 1; graders in eval/general_graders.py and
eval/general_ifeval.py):
  ifeval   google/IFEval, all 541 prompts     strict prompt-level accuracy, lm-eval's IFEval checkers
  mmlupro  TIGER-Lab/MMLU-Pro test, 1,500     the option letter after "answer is"; strata: the 14 categories
  gsm8k    openai/gsm8k main test, all 1,319  the final number ("final answer is N" or \\boxed{N}) equals the gold
  bfcl     BFCL v3 simple 400 + multiple 200  prompted Python-call accuracy; strata: simple, multiple
That is 3,960 prompts per run and 11,880 per model for the three runs.
Runs: greedy (temperature 0) and two sampled seeds (temperature 0.7, top_p 0.95). Every request states top_k -1,
min_p 0 and repetition_penalty 1 (no filtering), so the server never fills them from the checkpoint's
generation_config.json. Each request's seed derives from the run seed and the item id, the same for both models. An
answer cut at max_tokens (default 16384) scores 0; `score` reports the truncation rate per area and flags an area at
1% or more (owner target: under 1%).

Binding: `run` and the gate refuse items whose digest differs from the committed eval/general_selection.json, so a
smaller or other item set is never sampled or passed, and refuse a committed selection with no digest as stale
(regenerate it with general_prepare --selection); `run` checks this before launching a server or sending a request.
prepare writes selection.json with the digest of every selected item (id, area, stratum, prompt, gold). `score`
records the scorer digest (sha256 of the two grader files); `gate` refuses any run whose selection or scorer digest
differs from the items and graders it is given.
Sending (eval/paid_requests.py): `run` needs a passing isolation report for every registered set
(--isolation-report) and --max-requests at least the number of items it will send, holds
<run>.answers.jsonl.lock while it writes, keeps at most --concurrency requests in flight, sends each once, and drops
the queued ones after --max-errors failures or an interruption. Each returned answer is appended and synced to
<run>.answers.jsonl before anything else reads it; a body that is not a usable chat completion goes raw to
<run>.rejects.jsonl and its item stays unanswered. Repeating the command resumes; other settings are refused.

Gate (Fable #1, owner decision 4 Dec; replaces "at most 2 points in each of three runs"):
  For each area, pair every item across base and candidate and take its mean drop over the three runs:
  d_i = mean over greedy, s1, s2 of (base score - candidate score), in {-1, -2/3, ..., 1}. The area's drop is
  D = 100 * mean_i d_i points. The area passes if and only if D <= 2.0 points (GATE_POINTS); the candidate passes
  if every area passes. Reported beside it, not deciding: the paired 95% interval D +/- 1.96 * 100 * sd(d_i)/sqrt(n),
  the same per stratum, and per run the accuracies, the drop and the discordant pairs (right only for base, right
  only for the candidate).
  Behaviour (analytic, per area, at the sizes above with base accuracies 75/65/93/80 for IFEval/MMLU-Pro/GSM8K/BFCL):
  with realistic item difficulty (item accuracies spread as Beta with concentration 0.5) an unchanged model passes
  98.7% (IFEval), 99.97%, ~100%, 99.7% (BFCL) and a model 4 points worse passes 2.1%, 0.07%, 0.00%, 1.0%; in the
  worst case (every item equally hard, runs independent) the unchanged model passes 90.6%, 97.7%, 99.98%, 93.3% and
  the 4-point drop 10%, 2.5%, 0.09%, 7.4%. tests/test_general_check.py simulates both models at these sizes.
"""

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from contextlib import nullcontext
from pathlib import Path

from eval import answers, general_graders, paid_requests, runlog
from eval.answers import request_seed
from eval.frozen import committed_clean
from eval.general_graders import PARSERS, SCORERS, visible
from eval.run_eval import serve

ROOT = Path(__file__).resolve().parent.parent
AREAS = ("bfcl", "gsm8k", "ifeval", "mmlupro")
SIZES = {"ifeval": 541, "mmlupro": 1500, "gsm8k": 1319, "bfcl_simple": 400, "bfcl_multiple": 200}
RUNS = {"greedy": (0.0, 0), "s1": (0.7, 1), "s2": (0.7, 2)}
NEUTRAL = {"top_k": -1, "min_p": 0.0, "repetition_penalty": 1.0}
GATE_POINTS = 2.0
TRUNCATION_FLAG_PCT = 1.0  # owner target: under 1% of answers cut at max_tokens
SEED_DERIVATION = "answers.request_seed(run seed, item id, 0)"
SETTING_KEYS = (
    "model",
    "model_revision",
    "run",
    "temperature",
    "seed",
    "seed_derivation",
    "top_p",
    "top_k",
    "min_p",
    "repetition_penalty",
    "max_tokens",
    "chat_template_kwargs",
    "selection_digest",
)
IDENTITY = ("model", "model_revision")
COMMITTED_SELECTION = ROOT / "eval" / "general_selection.json"  # the gate refuses items with another digest
REGENERATE = "python3 -m eval.general_prepare --out data/general --selection eval/general_selection.json"
GRADER_FILES = (Path(general_graders.__file__), ROOT / "eval" / "general_ifeval.py")


# ---------------------------------------------------------------- items and binding
def _jsonl(path: Path) -> list[dict]:
    return [rec for _, rec in answers.records(path)]


def selection_digest(items: list[dict]) -> str:
    """sha256 of every selected item's id, area, stratum, prompt and gold, in id order."""
    rows = sorted([it["id"], it["area"], it["stratum"], it["prompt"], it["gold"]] for it in items)
    return hashlib.sha256(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def scorer_digest() -> str:
    digest = hashlib.sha256()
    for path in GRADER_FILES:
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def load_items(items_dir: Path) -> tuple[list[dict], str]:
    """The prepared items and their digest; SystemExit unless they are complete and match selection.json."""
    items = _jsonl(items_dir / "items.jsonl")
    ids = [it.get("id") for it in items]
    if not items or len(set(ids)) != len(ids):
        raise SystemExit(f"{items_dir}: items.jsonl is empty or repeats an id")
    for it in items:
        if it.get("area") not in AREAS or not isinstance(it.get("stratum"), str) or "prompt" not in it:
            raise SystemExit(f"{items_dir}: item {it.get('id')} lacks a known area, a stratum or a prompt")
    missing = set(AREAS) - {it["area"] for it in items}
    if missing:
        raise SystemExit(f"{items_dir}: no items for {sorted(missing)}")
    digest = selection_digest(items)
    recorded = json.loads((items_dir / "selection.json").read_text()).get("selection_digest")
    if recorded != digest:
        raise SystemExit(f"{items_dir}: items.jsonl does not match selection.json (digest {digest[:12]} vs {recorded})")
    return items, digest


def size_key(item: dict) -> str:
    """The SIZES entry an item counts toward: its area, or bfcl_<stratum> for BFCL."""
    return f"bfcl_{item['stratum']}" if item["area"] == "bfcl" else item["area"]


def load_committed_items(items_dir: Path, selection: Path = COMMITTED_SELECTION) -> tuple[list[dict], str]:
    """load_items, then SystemExit unless ``selection`` is committed with no change, the items are that selection
    (its digest present and equal) and they hold exactly the SIZES populations."""
    if not committed_clean(selection):
        raise SystemExit(f"{selection} is not committed or has uncommitted changes; the check samples only a "
                         "committed selection")
    manifest = json.loads(selection.read_text())
    committed = manifest.get("selection_digest")
    if committed is None:
        raise SystemExit(f"{selection} is stale (no selection_digest; sizes {manifest.get('sizes')}, the check uses "
                         f"{SIZES}): regenerate it with {REGENERATE} and commit it")
    items, digest = load_items(items_dir)
    if committed != digest:
        raise SystemExit(f"{items_dir} is not the committed selection {selection} (digest {digest[:12]} vs "
                         f"{committed[:12]}); prepare the items with {REGENERATE}")
    sizes = {}
    for it in items:
        sizes[size_key(it)] = sizes.get(size_key(it), 0) + 1
    if sizes != SIZES:
        raise SystemExit(f"{items_dir} holds {sizes}, not the check's populations {SIZES}")
    return items, digest


# ---------------------------------------------------------------- run (sampling, persisted as it goes)
def run_settings(args, digest: str) -> dict:
    temperature, seed = RUNS[args.run]
    return {
        "model": args.model,
        "model_revision": args.model_revision,
        "run": args.run,
        "temperature": temperature,
        "seed": seed,
        "seed_derivation": SEED_DERIVATION,
        "top_p": 1.0 if temperature == 0 else 0.95,
        **NEUTRAL,
        "max_tokens": args.max_tokens,
        "chat_template_kwargs": json.loads(args.chat_template_kwargs),
        "selection_digest": digest,
    }


def run_paths(args) -> tuple[Path, Path, Path]:
    """(settings, answers, rejects) paths of a run."""
    return (args.out / f"{args.run}.settings.json", args.out / f"{args.run}.answers.jsonl",
            args.out / f"{args.run}.rejects.jsonl")


def resume_run(args, items: list[dict], digest: str) -> tuple[dict, list[dict]]:
    """Under the output lock: match or write the settings; returns (settings, the items still to send), refused
    when they exceed --max-requests."""
    settings = run_settings(args, digest)
    settings_path, answers_path, _ = run_paths(args)
    if settings_path.exists():
        if json.loads(settings_path.read_text()) != settings:
            raise SystemExit(f"{settings_path} holds other settings; resume with the same ones or use a new --out")
    else:
        if answers_path.exists():
            raise SystemExit(f"{answers_path} exists without its settings; use a new --out")
        settings_path.write_text(json.dumps(settings, indent=2) + "\n")
    done = set()
    if answers_path.exists():
        answers.move_torn_tail(answers_path)
        area_of = {it["id"]: it["area"] for it in items}
        for line_no, rec in answers.records(answers_path):
            rid = rec.get("id") if isinstance(rec, dict) else None
            if rid not in area_of or rec.get("area") != area_of[rid] or not isinstance(rec.get("answer"), str) \
                    or not isinstance(rec.get("truncated"), bool) or rid in done:
                raise SystemExit(f"{answers_path}:{line_no}: not one answer of an item of this selection; move the "
                                 "file away rather than resume over it")
            done.add(rid)
    todo = [it for it in items if it["id"] not in done]
    paid_requests.verify_request_count(len(todo), args.max_requests, f"general check {args.run}")
    return settings, todo


def send_run(args, settings: dict, todo: list[dict], base_url: str) -> None:
    """Send ``todo`` to ``base_url``, appending each answer as it returns. SystemExit if any request failed (the
    answers that returned are kept; the same command resumes)."""
    _, answers_path, rejects_path = run_paths(args)

    def post(item):
        payload = {
            "model": args.model,
            "messages": [{"role": "user", "content": item["prompt"]}],
            "temperature": settings["temperature"],
            "top_p": settings["top_p"],
            **NEUTRAL,
            "max_tokens": args.max_tokens,
            "seed": request_seed(settings["seed"], item["id"], 0),
            "n": 1,
            "chat_template_kwargs": settings["chat_template_kwargs"],
        }
        try:
            return paid_requests.post(base_url, json.dumps(payload).encode(), args.timeout), None
        except RuntimeError as e:
            return None, str(e)

    errors = []
    with answers_path.open("a") as f, rejects_path.open("a") as rejects:
        def handle(item, outcome) -> bool:
            body, error = outcome
            if body is None:
                errors.append(f"{item['id']}: {error}")
                return True
            try:
                choice = json.loads(body)["choices"][0]
                answer = choice["message"].get("content") or ""
                if not isinstance(answer, str):
                    raise TypeError("message content is not a string")
            except (ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
                paid_requests.append_durably(rejects, json.dumps(
                    {"id": item["id"], "error": str(e), "raw": body.decode(errors="replace")}, ensure_ascii=False))
                errors.append(f"{item['id']}: not a usable chat completion ({e})")
                return True
            paid_requests.append_durably(f, json.dumps({"id": item["id"], "area": item["area"],
                                                        "truncated": choice.get("finish_reason") == "length",
                                                        "answer": answer}, ensure_ascii=False))
            return False

        _, dropped = paid_requests.dispatch(todo, post, handle, args.concurrency, args.max_errors)
    if errors:
        raise SystemExit(
            f"{len(errors)} of {len(todo)} requests failed (first: {errors[0]})"
            f"{'; queued requests were dropped' if dropped else ''}; the answers returned are in {answers_path}; "
            "repeat the command to resume"
        )


def endpoint(args):
    """args.base_url, or a vLLM server launched for args.model (pinned to the hub revision unless a local folder)."""
    if args.base_url:
        return nullcontext(args.base_url)
    return serve(args.model, None if Path(args.model).is_dir() else args.model_revision, args.isolation_report)


def check_run(args) -> tuple[list[dict], str]:
    """The checks before anything is written, served or sent: the committed selection, a passing isolation report
    for every registered set, and the whole selection within --max-requests when --check-only."""
    items, digest = load_committed_items(args.items, args.selection)
    paid_requests.verify_all_sets(args.isolation_report)
    if args.check_only:
        paid_requests.verify_request_count(len(items), args.max_requests, f"general check {args.run}")
    return items, digest


def run(args) -> dict | None:
    """Check the run, resume and send it (the server starts only when requests remain), then score it unless
    --answers-only. With --check-only nothing is written or sent."""
    items, digest = check_run(args)
    if args.check_only:
        return None
    args.out.mkdir(parents=True, exist_ok=True)
    with paid_requests.output_lock(run_paths(args)[1]):
        settings, todo = resume_run(args, items, digest)
        if todo:
            with endpoint(args) as base_url:
                send_run(args, settings, todo, base_url)
    return None if args.answers_only else score(args.items, args.out, args.run)


# ---------------------------------------------------------------- score
def _grade_ifeval(rows: list[dict], gold: dict) -> dict[str, int]:
    """Scores of the IFEval rows from eval/general_ifeval.py in its own process; SystemExit if it fails."""
    if not rows:
        return {}
    with tempfile.TemporaryDirectory(prefix="halo-ifeval-") as tmp:
        src, dst = Path(tmp, "in.jsonl"), Path(tmp, "out.jsonl")
        src.write_text(
            "".join(
                json.dumps({"id": r["id"], "gold": gold[r["id"]], "response": visible(r["answer"])}) + "\n"
                for r in rows
            )
        )
        proc = subprocess.run(
            [sys.executable, "-m", "eval.general_ifeval", str(src), str(dst)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise SystemExit(f"IFEval grader failed (status {proc.returncode}): {proc.stderr.strip()[-800:]}")
        out = {r["id"]: r["score"] for r in _jsonl(dst)}
    if set(out) != {r["id"] for r in rows}:
        raise SystemExit("IFEval grader returned a different set of items")
    return out


def score(items_dir: Path, out: Path, run_name: str) -> dict:
    """Score a complete run: writes <run>.scores.jsonl (one binary score per item) and the summary <run>.json."""
    items, digest = load_items(items_dir)
    settings = json.loads((out / f"{run_name}.settings.json").read_text())
    if settings.get("selection_digest") != digest:
        raise SystemExit(f"{out}: run {run_name} was sampled from other items than {items_dir}")
    rows = _jsonl(out / f"{run_name}.answers.jsonl")
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)) or set(ids) != {it["id"] for it in items}:
        raise SystemExit(
            f"{out}: run {run_name} has {len(set(ids))} distinct answers for {len(items)} items "
            f"({len(ids) - len(set(ids))} repeated); finish the run before scoring"
        )
    by_id = {it["id"]: it for it in items}
    ifeval = _grade_ifeval([r for r in rows if r["area"] == "ifeval" and not r["truncated"]],
                           {i: it["gold"] for i, it in by_id.items()})
    scored = []
    for r in rows:
        it = by_id[r["id"]]
        if r["truncated"]:
            value, parsed = 0, None
        elif it["area"] == "ifeval":
            value, parsed = ifeval[r["id"]], True
        else:
            value = SCORERS[it["area"]](r["answer"], it["gold"])
            parsed = PARSERS[it["area"]](r["answer"]) is not None
        scored.append({"id": r["id"], "area": it["area"], "stratum": it["stratum"], "score": value,
                       "truncated": r["truncated"], "parsed": parsed})
    (out / f"{run_name}.scores.jsonl").write_text("".join(json.dumps(r) + "\n" for r in sorted(scored, key=_key)))

    def per_area(pred):
        return {a: sum(1 for r in scored if r["area"] == a and pred(r)) for a in AREAS}

    n = per_area(lambda r: True)
    right = per_area(lambda r: r["score"] == 1)
    result = {
        "settings": settings,
        "selection_digest": digest,
        "scorer_digest": scorer_digest(),
        "n": n,
        "scores": {a: round(100 * right[a] / n[a], 2) for a in AREAS},
        "unparsed": per_area(lambda r: r["parsed"] is False),
        "truncated": per_area(lambda r: r["truncated"]),
    }
    result["truncation_rate"] = {a: round(100 * result["truncated"][a] / n[a], 2) for a in AREAS}
    result["truncation_flag"] = sorted(a for a in AREAS if result["truncation_rate"][a] >= TRUNCATION_FLAG_PCT)
    (out / f"{run_name}.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def _key(r):
    return r["id"]


# ---------------------------------------------------------------- gate
def load_run(folder: Path, run_name: str, items: list[dict], digest: str) -> tuple[dict, dict[str, int]]:
    """A scored run's settings and {item id: score}; SystemExit on any input that cannot be compared."""
    path, scores_path = folder / f"{run_name}.json", folder / f"{run_name}.scores.jsonl"
    if not path.exists() or not scores_path.exists():
        raise SystemExit(f"{folder} holds no scored {run_name} run; the gate needs all of {sorted(RUNS)}")
    result = json.loads(path.read_text())
    settings = result.get("settings") or {}
    missing = [k for k in SETTING_KEYS if k not in settings]
    if missing:
        raise SystemExit(f"{folder}/{run_name}: settings lack {missing}")
    temperature, seed = RUNS[run_name]
    if (settings["run"], settings["temperature"], settings["seed"]) != (run_name, temperature, seed):
        raise SystemExit(f"{folder}/{run_name}: settings are not those of run {run_name}")
    if result.get("selection_digest") != digest or settings["selection_digest"] != digest:
        raise SystemExit(f"{folder}/{run_name}: scored on other items (selection digest differs)")
    if result.get("scorer_digest") != scorer_digest():
        raise SystemExit(f"{folder}/{run_name}: scored by other graders (scorer digest differs); rescore it")
    area_of = {it["id"]: it["area"] for it in items}
    scores: dict[str, int] = {}
    for row in _jsonl(scores_path):
        rid = row.get("id")
        if rid in scores:
            raise SystemExit(f"{folder}/{run_name}: item {rid} appears twice")
        if rid not in area_of or row.get("area") != area_of[rid]:
            raise SystemExit(f"{folder}/{run_name}: item {rid!r} is not in the selection or has another area")
        if type(row.get("score")) is not int or row["score"] not in (0, 1):
            raise SystemExit(f"{folder}/{run_name}: item {rid} has a non-binary score {row.get('score')!r}")
        scores[rid] = row["score"]
    if len(scores) != len(area_of):
        raise SystemExit(f"{folder}/{run_name}: {len(area_of) - len(scores)} selected items have no score")
    return settings, scores


def _interval(d: list[float]) -> list[float]:
    n = len(d)
    mean = sum(d) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1)) if n > 1 else 0.0
    half = 1.96 * sd / math.sqrt(n)
    return [round(100 * (mean - half), 2), round(100 * (mean + half), 2)]


def decide(ids: list[str], strata: dict[str, str], base: dict[str, dict], tuned: dict[str, dict]) -> dict:
    """The gate for one area. base[run][id] and tuned[run][id] are 0/1; see the module docstring for the rule."""
    d = {i: sum(base[r][i] - tuned[r][i] for r in RUNS) / len(RUNS) for i in ids}
    drop = round(100 * sum(d.values()) / len(ids), 2)
    per_run = {}
    for r in RUNS:
        b, t = sum(base[r][i] for i in ids), sum(tuned[r][i] for i in ids)
        per_run[r] = {
            "base": round(100 * b / len(ids), 2),
            "tuned": round(100 * t / len(ids), 2),
            "drop": round(100 * (b - t) / len(ids), 2),
            "right_only_base": sum(1 for i in ids if base[r][i] > tuned[r][i]),
            "right_only_tuned": sum(1 for i in ids if tuned[r][i] > base[r][i]),
        }
    per_stratum = {}
    for s in sorted(set(strata[i] for i in ids)):
        members = [d[i] for i in ids if strata[i] == s]
        per_stratum[s] = {"n": len(members), "drop": round(100 * sum(members) / len(members), 2),
                          "drop_95": _interval(members)}
    return {"n": len(ids), "drop": drop, "drop_95": _interval(list(d.values())), "pass": drop <= GATE_POINTS,
            "runs": per_run, "strata": per_stratum}


def gate(items_dir: Path, base_dir: Path, tuned_dir: Path, selection: Path = COMMITTED_SELECTION) -> dict:
    items, digest = load_committed_items(items_dir, selection)
    scores, settings, identity = {}, {}, {}
    for side, folder in (("base", base_dir), ("tuned", tuned_dir)):
        scores[side], settings[side] = {}, {}
        for run_name in RUNS:
            settings[side][run_name], scores[side][run_name] = load_run(folder, run_name, items, digest)
        ids = {tuple(settings[side][r][k] for k in IDENTITY) for r in RUNS}
        if len(ids) != 1:
            raise SystemExit(f"{side}: the three runs come from different models or revisions: {sorted(ids)}")
        identity[side] = ids.pop()
    for run_name in RUNS:
        b, t = ({k: v for k, v in settings[side][run_name].items() if k not in IDENTITY} for side in ("base", "tuned"))
        if b != t:
            diff = sorted(k for k in set(b) | set(t) if b.get(k) != t.get(k))
            raise SystemExit(f"run {run_name}: base and candidate settings differ in {diff}")
    base, tuned = scores["base"], scores["tuned"]
    if identity["base"][1] == identity["tuned"][1]:
        raise SystemExit(f"base and candidate are the same revision {identity['base'][1]!r}")
    strata = {it["id"]: it["stratum"] for it in items}
    areas = {}
    for area in AREAS:
        ids = sorted(it["id"] for it in items if it["area"] == area)
        areas[area] = decide(ids, strata, base, tuned)
    return {
        "pass": all(a["pass"] for a in areas.values()),
        "rule": f"per area: mean paired drop over {list(RUNS)} <= {GATE_POINTS} points",
        "base": dict(zip(IDENTITY, identity["base"], strict=True)),
        "tuned": dict(zip(IDENTITY, identity["tuned"], strict=True)),
        "selection_digest": digest,
        "scorer_digest": scorer_digest(),
        "max_tokens": settings["base"]["greedy"]["max_tokens"],
        "areas": areas,
    }


# ---------------------------------------------------------------- command line
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--items", type=Path, required=True)
    r.add_argument("--model", required=True, help="the served model name")
    r.add_argument("--model-revision", required=True,
                   help="what is served: hub revision of the base, or the candidate checkpoint path and step")
    r.add_argument("--run", choices=sorted(RUNS), required=True)
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--used-for", choices=runlog.USES, required=True)
    r.add_argument("--base-url", help="an existing OpenAI-compatible server (default: launch vLLM)")
    r.add_argument("--max-tokens", type=int, default=16384)
    r.add_argument(
        "--chat-template-kwargs",
        default='{"enable_thinking": false}',
        help="must equal the Verilog eval's; Lightning's template reads enable_thinking (default on)",
    )
    r.add_argument("--concurrency", type=int, default=32, help="most requests in flight at once")
    r.add_argument("--timeout", type=float, default=600)
    r.add_argument("--max-requests", type=int,
                   help="required: the most requests this command may send (a full run is 3,960)")
    r.add_argument("--max-errors", type=int, default=paid_requests.DEFAULT_MAX_ERRORS,
                   help="failed requests before queued ones are dropped (default %(default)s)")
    r.add_argument("--selection", type=Path, default=COMMITTED_SELECTION,
                   help="the committed selection manifest the items must match (default eval/general_selection.json)")
    r.add_argument("--answers-only", action="store_true", help="write the answers; score later with `score`")
    r.add_argument("--isolation-report", type=Path, default=paid_requests.ISOLATION_REPORT,
                   help="the isolation report that must pass for every registered set (default "
                        "data/isolation-report.json)")
    r.add_argument("--check-only", action="store_true",
                   help="run every check that needs no server (whole selection against --max-requests), then stop")
    s = sub.add_parser("score")
    s.add_argument("--items", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    s.add_argument("--run", choices=sorted(RUNS), required=True)
    s.add_argument("--used-for", choices=runlog.USES, required=True)
    g = sub.add_parser("gate")
    g.add_argument("--items", type=Path, required=True)
    g.add_argument("--base", type=Path, required=True)
    g.add_argument("--tuned", type=Path, required=True)
    g.add_argument("--selection", type=Path, default=COMMITTED_SELECTION,
                   help="the committed selection manifest the items must match (default eval/general_selection.json)")
    args = ap.parse_args(argv)
    if args.cmd == "gate":
        verdict = gate(args.items, args.base, args.tuned, args.selection)
        print(json.dumps(verdict, indent=2))
        runlog.append(used_for="gate", model=[verdict["base"]["model"], verdict["tuned"]["model"]],
                      model_revision=[verdict["base"]["model_revision"], verdict["tuned"]["model_revision"]],
                      task_set_digest=verdict["selection_digest"], seeds=[RUNS[r][1] for r in RUNS],
                      output=None, max_tokens=verdict["max_tokens"],
                      headline={"pass": verdict["pass"], **{a: v["drop"] for a, v in verdict["areas"].items()}})
        return 0 if verdict["pass"] else 1
    if args.cmd == "run":
        result = run(args)
        if args.check_only:
            print(f"general check {args.run}: checks passed; nothing sent")
            return 0
        print(json.dumps(result["scores"]) if result else f"answers written to {args.out}")
    else:
        result = score(args.items, args.out, args.run)
        print(json.dumps({k: result[k] for k in ("scores", "unparsed", "truncation_rate", "truncation_flag")}))
    if result and result["truncation_flag"]:
        print(f"TRUNCATION >= {TRUNCATION_FLAG_PCT}% in {result['truncation_flag']}: raise --max-tokens", file=sys.stderr)
    settings = json.loads((args.out / f"{args.run}.settings.json").read_text())
    runlog.append(used_for=args.used_for, model=settings["model"], model_revision=settings["model_revision"],
                  task_set_digest=settings["selection_digest"], seeds=[settings["seed"]], output=args.out,
                  max_tokens=settings["max_tokens"],
                  headline=result and {"scores": result["scores"], "unparsed": result["unparsed"]})
    return 0


if __name__ == "__main__":
    sys.exit(main())
