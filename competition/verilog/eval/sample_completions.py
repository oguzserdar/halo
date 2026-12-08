#!/usr/bin/env python3
"""Sample N completions per task from an OpenAI-compatible server (vLLM), for calibration, training data or eval.

Standard library only. One request per sample, sent once: a failed slot is asked again only when the command is
repeated. Each request's seed is derived from (run seed, task id, sample index) by eval/answers.SEED_DERIVATION, so
runs at seeds 1, 2 and 3 share no request seed by construction and a rerun reproduces as far as the engine is
deterministic; every record stores its request_seed. Writes JSONL lines in the shape build_offline_grpo.py and
eval/eval_pass1.py read, and a sidecar <out>.settings.json holding every knob that affects the samples, the task set's
name, role and digest. eval_pass1.py refuses to compare two runs whose settings differ in anything but the model.

--tasks takes hand-train, hand-heldout or a generate.py output folder (see tasksets.py); --split train|heldout is an
alias for hand-train|hand-heldout. --task-limit K samples K tasks of a training set, spread over its families.

Before the first request (eval/paid_requests.py): the planned request count must fit --max-requests; a task set of
role eval needs eval/FROZEN_SETTINGS.json frozen, committed and matching (eval/frozen.py); every set, hand sets
included, needs an isolation report that passed for its current digest (--isolation-report, default
data/isolation-report.json); a training set is sampled only with token ids (thinking on or off; a thinking-on
record keeps reasoning_content and the ids of everything sampled, reasoning included). The first request is sent
alone; if it fails for any reason (no token ids, server down; a training set sampled thinking on: no reasoning
returned, or completion ids that are not all usage.completion_tokens tokens generated, so they miss the reasoning
through </think>) the run stops after that one request. On such a run every answer whose ids miss the reasoning is
marked "token_ids_missing" and counts as a failed request, and a resumed run first refuses saved answers whose ids
miss it. After it, at most
--concurrency requests are in flight, and --max-errors failed requests stop the queued ones. With --stop-file F the
dispatcher checks F before each new request: once F exists nothing new is sent, the requests in flight are written as
usual, and the run exits STOPPED_EXIT (if no request failed). With it, every returned body is also logged in arrival
order to <out>.arrivals.jsonl (task, sample index, finish_reason), the probe included, for the caller's stop rule.

One process writes --out at a time (<out>.lock). The settings file is written before the first request. Each returned
answer is appended and synced to --out before any check of it; a response that is not a usable chat completion goes to
<out>.rejects.jsonl with its raw body, and its slot stays unanswered. A response without token ids keeps its text and
is marked "token_ids_missing". Run the same command again to resume: an existing --out needs its settings file with
the same settings (provenance and server address aside); slots already answered are skipped, and a line cut short by
the stop is moved to <out>.torn first.

The assistant turn is stored as the server returned it, extras included (reasoning_content when a reasoning parser
is on; thinking on, content null with finish_reason "length", reasoning that never closed, is stored as empty content
and scored as truncated; null content otherwise is not an answer), the way Halo's rejection sampler stores a turn (halo/entrypoints/reward_scoring.py:123-138 at 80c3e90).
finish_reason is kept so the builder can drop answers cut at max_tokens, as Halo's sampler does
(halo/entrypoints/rejection_sampling.py:47-52).

Example (calibration, 16 train prompts x 8 = 128 requests):
  python3 eval/sample_completions.py --base-url http://localhost:8000 --model lightning-base \\
      --model-revision <hub revision> --tasks <train folder> --task-limit 16 --n 8 --max-requests 128 \\
      --out data/calibration/completions.jsonl
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import score  # noqa: E402
import train_intake  # noqa: E402
from eval import answers, paid_requests  # noqa: E402
from prompts import PROMPT_VERSION, task_messages  # noqa: E402
from tasksets import load_taskset  # noqa: E402

DROP = {"role"}
SPLIT_ALIAS = {"train": "hand-train", "heldout": "hand-heldout"}
TRAIN_ROLES = frozenset({"train", "hand-train"})
# Recorded but not compared on resume: where the run was served from and the code version.
UNCOMPARED = frozenset({"provenance", "base_url"})
STOPPED_EXIT = 3  # --stop-file appeared: requests left unsent on purpose, none failed


def add_sampling_options(ap):
    ap.add_argument("--model", required=True, help="model identifier or checkpoint path")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--top-p", type=float, default=0.95)
    # Stated in every request: vLLM fills an omitted field from the checkpoint's generation_config.json, which can
    # differ between the base and an export (agent-docs/infrastructure/rollout-servers.md). Defaults filter nothing.
    ap.add_argument("--top-k", type=int, default=-1)
    ap.add_argument("--min-p", type=float, default=0.0)
    ap.add_argument("--repetition-penalty", type=float, default=1.0)
    ap.add_argument("--model-revision",
                    help="what is served: the hub revision (required unless --model is a local checkpoint folder, "
                         "whose resolved path is recorded instead)")
    ap.add_argument("--max-tokens", type=int, default=16384,
                    help="16384: at 4096 the base cut 10%% of answers (owner target: under 1%% truncated)")
    ap.add_argument("--thinking", choices=("on", "off"), default="off",
                    help="Lightning's reasoning switch, sent as chat_template_kwargs {'enable_thinking': on|off}")
    ap.add_argument("--token-ids", action=argparse.BooleanOptionalAction, default=True,
                    help="ask vLLM for the prompt and completion token ids (return_token_ids) and store them per "
                         "record; a response without them is a failed request (default on)")
    ap.add_argument("--concurrency", type=int, default=32, help="most requests in flight at once")
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--max-requests", type=int,
                    help="required: the most requests this command may send; refused before the first if it plans more")
    ap.add_argument("--max-errors", type=int, default=paid_requests.DEFAULT_MAX_ERRORS,
                    help="failed requests after the probe before queued requests are dropped (default %(default)s)")
    ap.add_argument("--isolation-report", type=Path, default=paid_requests.ISOLATION_REPORT,
                    help="the passing isolation report the task set needs (default data/isolation-report.json)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_sampling_options(ap)
    ap.add_argument("--base-url", required=True)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--tasks", help="hand-train, hand-heldout or a generate.py output folder")
    which.add_argument("--split", choices=sorted(SPLIT_ALIAS),
                       help="alias: train = hand-train, heldout = hand-heldout")
    ap.add_argument("--task-limit", type=int,
                    help="sample only this many tasks of a training set, round-robin over its families")
    ap.add_argument("--task-ids", help="comma-separated ids: sample only these tasks of a training set (a recorded "
                    "subset; kept in id order and in the settings' task list); --shard splits it further")
    ap.add_argument("--shard", help="I/M: sample only the tasks at positions I, I+M, ... of a training set in id order "
                    "(0 <= I < M); recorded in the settings through the task list, so each shard resumes on its own")
    ap.add_argument("--n", type=int, required=True, help="samples per task")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--seed", type=int, default=1234, help="run seed; each request seed derives from it")
    ap.add_argument("--stop-file", type=Path,
                    help="stop sending new requests once this file exists (the requests in flight are kept); also "
                         "logs every returned body's finish_reason in arrival order to <out>.arrivals.jsonl")
    ap.add_argument("--check-only", action="store_true",
                    help="run every check that needs no server and no output (the gate included), then stop")
    a = ap.parse_args(argv)
    a.tasks = a.tasks or SPLIT_ALIAS[a.split]
    a.used_for = None  # run directly: official only by the task set's role
    if a.check_only:
        plan = prepare(a)
        print(f"task set {plan.taskset.name}: {len(plan.tasks)} tasks x {a.n} = {len(plan.tasks) * a.n} requests "
              "at most; checks passed, nothing sent")
        return 0
    return sample(a)


def resolve_model_revision(model: str, revision: str | None) -> str:
    """The revision to record: as given, or a local checkpoint folder's resolved path; SystemExit for a hub model
    without one."""
    if revision:
        return revision
    if Path(model).is_dir():
        return str(Path(model).resolve())
    raise SystemExit(f"--model-revision is required: {model!r} is not a local checkpoint folder")


# The request fields Halo's rollout client sends vLLM to capture token ids (halo/environments/rollouts/engine_wire.py
# capture_request_fields): return_token_ids, plus logprobs with top_logprobs 0 so a server started with
# --return-tokens-as-token-ids also names each sampled id ("token_id:<N>").
TOKEN_ID_FIELDS = {"return_token_ids": True, "logprobs": True, "top_logprobs": 0}


class MissingTokenIds(RuntimeError):
    """The server answered but sent no token ids although the request asked for them."""


def token_ids(resp: dict, choice: dict) -> tuple[list[int], list[int]]:
    """(prompt_token_ids, completion_token_ids) of a vLLM chat completion. Prompt ids: the response root (where
    Halo's engine_wire reads them) or the choice. Completion ids: the choice's token_ids unchanged, else the
    "token_id:<N>" logprob entries. Whether vLLM 0.32's chat choice carries token_ids is not confirmed here.
    MissingTokenIds if either is absent or empty."""
    prompt = resp.get("prompt_token_ids") or choice.get("prompt_token_ids")
    completion = choice.get("token_ids")
    if completion is None:
        entries = (choice.get("logprobs") or {}).get("content")
        if isinstance(entries, list) and all(str(e.get("token", "")).startswith("token_id:") for e in entries):
            completion = [int(str(e["token"])[len("token_id:"):]) for e in entries]
    if not isinstance(prompt, list) or not isinstance(completion, list) or not prompt or not completion:
        raise MissingTokenIds("the response has no or empty prompt_token_ids/token_ids although the request set "
                              "return_token_ids (serve with vLLM 0.32 from Halo's image, or pass --no-token-ids)")
    if not all(type(t) is int and t >= 0 for t in (*prompt, *completion)):
        raise MissingTokenIds("the response's token ids are not all non-negative integers")
    return prompt, completion


def reasoning_ids_problem(rec: dict) -> str | None:
    """Why a thinking-on record's completion ids cannot cover its reasoning through </think>: they are not every token
    the server generated (its usage.completion_tokens), or no such count came back. None when they are."""
    generated, ids = (rec.get("usage") or {}).get("completion_tokens"), rec.get("completion_token_ids") or []
    if type(generated) is not int:
        return "no integer usage.completion_tokens: cannot confirm the token ids cover the reasoning"
    if len(ids) != generated:
        return (f"{len(ids)} completion token ids for {generated} tokens generated: the ids do not cover the "
                "reasoning through </think>")
    return None


def finished_turn_problem(rec: dict) -> str | None:
    """Why a thinking-on record cannot release a training batch: finish_reason other than "stop", no reasoning text,
    no </think> (in the content, or implied by a reasoning parser's field), or no answer text holding endmodule.
    None when it is a finished turn."""
    msg = rec.get("message") or {}
    content = msg.get("content") if isinstance(msg.get("content"), str) else ""
    if rec.get("finish_reason") != "stop":
        return f"finish_reason {rec.get('finish_reason')!r}, not stop: the turn did not finish"
    fields = [msg[k] for k in train_intake.REASONING_KEYS if isinstance(msg.get(k), str)]
    if fields:
        reasoning, answer = fields[0], content
    elif "</think>" in content:
        reasoning, answer = content.split("</think>", 1)
    else:
        return "no </think>: the reasoning was not closed"
    if not re.sub(r"</?think>|\s", "", reasoning):
        return "no reasoning text before </think> (think tags and whitespace aside)"
    if "endmodule" not in answer:
        return "no answer text holding endmodule after the reasoning"
    return None


def spread_over_families(tasks, k: int) -> list:
    """The first ``k`` tasks taken round-robin over families (families and tasks in id order)."""
    by_family = {}
    for task in sorted(tasks, key=lambda t: t.id):
        by_family.setdefault(task.family, []).append(task)
    queues = [by_family[f] for f in sorted(by_family)]
    picked = []
    while len(picked) < k and any(queues):
        for queue in queues:
            if queue and len(picked) < k:
                picked.append(queue.pop(0))
    return sorted(picked, key=lambda t: t.id)


@dataclass
class Plan:
    """A run checked and ready: its task set and tasks, settings, and (once resumed) the slots still to send."""
    taskset: object
    tasks: list
    settings: dict
    jobs: list | None = None
    answered: int = 0


def build_settings(a, taskset, tasks) -> dict:
    return {"prompt_version": PROMPT_VERSION, "taskset": taskset.name, "role": taskset.role,
            "taskset_digest": taskset.digest, "tasks": [t.id for t in tasks], "n": a.n,
            "temperature": a.temperature, "top_p": a.top_p, "top_k": a.top_k, "min_p": a.min_p,
            "repetition_penalty": a.repetition_penalty, "max_tokens": a.max_tokens, "seed": a.seed,
            "seed_derivation": answers.SEED_DERIVATION, "thinking": a.thinking,
            "chat_template_kwargs": {"enable_thinking": a.thinking == "on"}, "token_ids": a.token_ids,
            "model": a.model, "model_revision": a.model_revision, "base_url": a.base_url,
            "provenance": score.provenance()}


def subset_of(tasks, ids: str, taskset, task_limit) -> list:
    """The tasks named in ``ids`` (comma-separated), in id order; SystemExit unless the set is training data, every id
    is in it, none repeats and --task-limit is not also given."""
    if taskset.role not in TRAIN_ROLES or task_limit is not None:
        raise SystemExit(f"--task-ids names part of a training set, without --task-limit; {taskset.name} has role "
                         f"{taskset.role}")
    wanted = ids.split(",")
    by_id = {t.id: t for t in tasks}
    if not all(wanted) or len(set(wanted)) != len(wanted) or set(wanted) - set(by_id):
        raise SystemExit(f"--task-ids must name distinct tasks of {taskset.name}, comma-separated; unknown or repeated: "
                         f"{sorted(set(w for w in wanted if w not in by_id or wanted.count(w) > 1))}")
    return sorted((by_id[i] for i in wanted), key=lambda t: t.id)


def shard_of(tasks, shard: str, taskset) -> list:
    """The tasks at positions I, I+M, ... in id order for ``shard`` "I/M"; SystemExit unless the set is training data
    and 0 <= I < M <= len(tasks) (so no shard is empty)."""
    if taskset.role not in TRAIN_ROLES:
        raise SystemExit(f"--shard samples part of a training set only; {taskset.name} has role {taskset.role}, and an "
                         "eval run covers its whole set")
    index, _, count = shard.partition("/")
    if not (index.isdigit() and count.isdigit() and int(index) < int(count) <= len(tasks)):
        raise SystemExit(f"--shard must be I/M with 0 <= I < M <= {len(tasks)}; got {shard!r}")
    return sorted(tasks, key=lambda t: t.id)[int(index)::int(count)]


def plan_run(a, taskset) -> tuple[list, dict]:
    """(tasks, settings) of a run, after every check that needs no server and no output: SystemExit on refusal."""
    if a.n < 1 or a.concurrency < 1 or a.max_errors < 1:
        raise SystemExit("--n, --concurrency and --max-errors must be positive integers")
    a.model_revision = resolve_model_revision(a.model, a.model_revision)
    tasks = list(taskset.tasks)
    if getattr(a, "task_ids", None) is not None:  # run_eval's own arguments have none
        tasks = subset_of(tasks, a.task_ids, taskset, a.task_limit)
    if getattr(a, "shard", None) is not None:  # run_eval's own arguments have none
        tasks = shard_of(tasks, a.shard, taskset)
    if a.task_limit is not None:
        if taskset.role not in TRAIN_ROLES:
            raise SystemExit(f"--task-limit samples part of a training set only; {taskset.name} has role "
                             f"{taskset.role}, and an eval run covers its whole set")
        if not 1 <= a.task_limit <= len(tasks):
            raise SystemExit(f"--task-limit must be in 1..{len(tasks)}")
        tasks = spread_over_families(tasks, a.task_limit)
    if taskset.role in TRAIN_ROLES and not a.token_ids:
        raise SystemExit(f"task set {taskset.name} is training data: sample it with token ids (the render gate checks "
                         "rows against them, the reasoning of a thinking-on run included)")
    a.reasoning_ids = taskset.role in TRAIN_ROLES and a.thinking == "on"
    settings = build_settings(a, taskset, tasks)
    paid_requests.verify_taskset_run(taskset, settings, a.used_for, a.isolation_report, len(tasks) * a.n,
                                     a.max_requests)
    return tasks, settings


def prepare(a) -> Plan:
    """Load the task set and pass the gate; nothing is written."""
    try:
        taskset = load_taskset(a.tasks)
    except ValueError as e:
        raise SystemExit(f"task set {a.tasks}: {e}") from None
    tasks, settings = plan_run(a, taskset)
    return Plan(taskset, tasks, settings)


def resume(a, plan: Plan) -> None:
    """Under the output lock: match or write the settings, refuse a thinking-on run whose saved answers' ids miss the
    reasoning, and set the slots still to send."""
    answered = resume_slots(a.out, plan.settings, plan.taskset)
    if answered and a.reasoning_ids:
        for line_no, rec in answers.records(a.out):
            problem = None if rec.get("token_ids_missing") else reasoning_ids_problem(rec)
            if problem:
                raise SystemExit(f"{a.out} line {line_no} ({rec.get('completion_id')}): {problem}; nothing sent. "
                                 "Sample this run into a new --out")
    plan.jobs = [(t, i) for t in plan.tasks for i in range(a.n) if (t.id, i) not in answered]
    plan.answered = len(answered)


def sample(a):
    plan = prepare(a)
    with paid_requests.output_lock(a.out):
        resume(a, plan)
        return send(a, plan, a.base_url)


def payload_of(a, settings, task, i) -> bytes:
    payload = {"model": a.model, "messages": task_messages(task), "temperature": a.temperature,
               "top_p": a.top_p, "top_k": a.top_k, "min_p": a.min_p, "repetition_penalty": a.repetition_penalty,
               "max_tokens": a.max_tokens, "seed": answers.request_seed(a.seed, task.id, i), "n": 1,
               "chat_template_kwargs": settings["chat_template_kwargs"]}
    if a.token_ids:
        payload.update(TOKEN_ID_FIELDS)
    return json.dumps(payload).encode()


def record_of(a, task, i, body: bytes) -> tuple[dict | None, str | None]:
    """(record for --out, problem). The record is None when the body is not a usable chat completion; a record with a
    problem is a returned answer whose token ids are missing (marked, kept)."""
    base = {"task": task.id, "task_dir": task.rel_dir, "spec_sha256": task.spec_sha256,
            "completion_id": f"{task.id}/{a.model}/s{i}", "source": f"model:{a.model}", "sample_index": i,
            "request_seed": answers.request_seed(a.seed, task.id, i)}
    try:
        resp = json.loads(body)
        choice = resp["choices"][0]
        message = choice["message"]
        content = message["content"]
        if content is None and a.thinking == "on" and choice.get("finish_reason") == "length":
            content = ""  # the reasoning never closed within max_tokens: a kept answer, truncated, its reasoning kept
        if not isinstance(content, str) or not isinstance(choice.get("finish_reason"), str):
            raise TypeError("message content or finish_reason is missing or not a string")
        msg = {"role": "assistant", "content": content}
        msg.update({k: v for k, v in message.items() if k not in DROP and k != "content" and v not in (None, [], {})})
        rec = {**base, "message": msg, "finish_reason": choice.get("finish_reason"), "usage": resp.get("usage")}
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        return None, f"not a usable chat completion ({type(e).__name__}: {e})"
    if not a.token_ids:
        return rec, None
    try:
        rec["prompt_token_ids"], rec["completion_token_ids"] = token_ids(resp, choice)
    except (MissingTokenIds, ValueError, TypeError, AttributeError) as e:
        rec["token_ids_missing"] = True
        return rec, str(e)
    problem = reasoning_ids_problem(rec) if a.reasoning_ids else None
    if problem:
        rec["token_ids_missing"] = True
    return rec, problem


def send(a, plan: Plan, base_url: str) -> int:
    """Send the plan's slots to ``base_url`` (probe first, then bounded) and append each answer as it returns."""
    total = len(plan.tasks) * a.n
    if not plan.jobs:
        print(f"all {total} samples already in {a.out}; nothing sent")
        return 0
    if plan.answered:
        print(f"resuming {a.out}: {plan.answered} of {total} samples already answered", file=sys.stderr)
    rejects_path = Path(str(a.out) + ".rejects.jsonl")
    written = [0]
    with a.out.open("a") as f, rejects_path.open("a") as rejects:
        def post(job):
            task, i = job
            try:
                return paid_requests.post(base_url, payload_of(a, plan.settings, task, i), a.timeout), None
            except RuntimeError as e:
                return None, str(e)

        def handle(job, outcome, probe=False) -> bool:
            task, i = job
            body, error = outcome
            cid = f"{task.id}/{a.model}/s{i}"
            if body is None:
                print(f"ERROR {cid}: {error}", file=sys.stderr)
                return True
            rec, problem = record_of(a, task, i, body)
            if probe and a.reasoning_ids and rec is not None and not problem:
                problem = finished_turn_problem(rec)
            if rec is None:
                paid_requests.append_durably(rejects, json.dumps(
                    {"task": task.id, "sample_index": i, "error": problem,
                     "raw": body.decode(errors="replace")}, ensure_ascii=False))
            else:
                paid_requests.append_durably(f, json.dumps(rec, ensure_ascii=False))
                written[0] += 1
            if problem:
                print(f"ERROR {cid}: {problem}", file=sys.stderr)
            return problem is not None

        stop_file = getattr(a, "stop_file", None)  # run_eval's own arguments have none
        arrivals = Path(str(a.out) + ".arrivals.jsonl").open("a") if stop_file else None
        arrival_failed = []

        def handled(job, outcome, probe=False) -> bool:
            failed = handle(job, outcome, probe=probe)  # the answer is written first, exactly once
            if arrivals is not None and outcome[0] is not None and not arrival_failed:
                try:
                    finish = json.loads(outcome[0])["choices"][0].get("finish_reason")
                except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                    finish = None
                try:
                    paid_requests.append_durably(arrivals, json.dumps(
                        {"task": job[0].id, "sample_index": job[1], "finish_reason": finish}))
                except OSError as e:  # never raised into the dispatcher, which would handle this answer again
                    arrival_failed.append(f"{type(e).__name__}: {e}")
            return failed or bool(arrival_failed)

        def stop_requested() -> bool:
            return bool(arrival_failed) or stop_file.exists()

        try:
            if stop_file and stop_requested():  # the probe is a job like the others
                print(f"stop file {stop_file} found before the first request: nothing sent", file=sys.stderr)
                return STOPPED_EXIT
            # The first job runs alone: if it fails for any reason (no token ids, server down) the run stops after
            # that one request. A returned answer is kept either way.
            if handled(plan.jobs[0], post(plan.jobs[0]), probe=True):
                raise SystemExit(f"probe request failed, nothing more sampled (see the error above; {written[0]} "
                                 f"answer kept in {a.out})")
            errors, dropped = paid_requests.dispatch(plan.jobs[1:], post, handled, a.concurrency, a.max_errors,
                                                     stop_requested=stop_requested if stop_file else None)
        finally:
            if arrivals is not None:
                arrivals.close()
    if arrival_failed:
        raise SystemExit(f"the arrival log {a.out}.arrivals.jsonl could not be written ({arrival_failed[0]}): no new "
                         f"request was sent after it; {written[0]} answers kept in {a.out}, each once")
    if dropped and stop_file and stop_file.exists() and not errors:
        print(f"stop file {stop_file} found: no new request sent; wrote {written[0]} of {len(plan.jobs)} samples "
              f"to {a.out}", file=sys.stderr)
        return STOPPED_EXIT
    if dropped:
        print(f"stopped after {errors} failed requests; queued requests were not sent", file=sys.stderr)
    print(f"wrote {written[0]} of {len(plan.jobs)} samples to {a.out} ({plan.answered} were already there); "
          f"{errors} request errors")
    return 1 if errors else 0


def resume_slots(out: Path, settings: dict, taskset) -> set:
    """The (task, sample index) slots already answered in ``out``, after writing the settings file when ``out`` holds no
    answer yet. SystemExit when ``out`` holds answers without a settings file, or with other settings (provenance and
    server aside), or a saved record does not belong to this run. A last line cut short by a stop is moved to
    <out>.torn; nothing else in ``out`` is ever removed. Reads ``out`` one line at a time."""
    out.parent.mkdir(parents=True, exist_ok=True)
    path = Path(str(out) + ".settings.json")
    has_answers = out.exists() and out.stat().st_size > 0
    saved = json.loads(path.read_text()) if path.exists() else None
    if has_answers and saved is None:
        raise SystemExit(f"{out} exists without {path.name}: its answers cannot be matched to settings; move it away")
    if has_answers and {k: v for k, v in saved.items() if k not in UNCOMPARED} != \
            {k: v for k, v in settings.items() if k not in UNCOMPARED}:
        changed = sorted(k for k in set(saved) | set(settings)
                         if k not in UNCOMPARED and saved.get(k) != settings.get(k))
        raise SystemExit(f"{path} holds other settings ({changed}); use another --out or the same settings")
    if not has_answers:  # no answer yet (a fresh run, or one whose probe failed): these settings are the run's
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(settings, indent=2) + "\n")
        tmp.replace(path)
    if not out.exists():
        return set()
    answers.move_torn_tail(out)
    return answers.answered_slots(out, settings, taskset)


if __name__ == "__main__":
    sys.exit(main())
