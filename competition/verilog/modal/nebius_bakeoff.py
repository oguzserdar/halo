"""Teacher bake-off on Nebius Token Factory (OpenAI-compatible, real-time API; the docs publish no batch route or batch
price). N training questions x K answers from each model, thinking off unless asked, scored with our simulator.

    VERILOG_DIR=<competition/verilog checkout> python3 nebius_bakeoff.py --tasks <train items folder>
        --env-file <.env> --out <dir> --cap-usd 5 [--questions 50] [--answers 2] [--estimate-only]
        [--thinking on --reasoning-effort low|high|max --max-tokens N]

Thinking off sends reasoning_effort "none" (answers came back with no reasoning in the 600 x 4 Kimi run). Thinking on
sends the effort Kimi documents for K3 models (reasoning_effort low, high or max; max is its default) and keeps the
returned reasoning (message.reasoning_content and any other reasoning field) in the raw body log and in the answer
record. Nebius reports reasoning tokens inside completion_tokens (GLM-5.3 thinking rows: completion_tokens never
below reasoning_tokens and never past max_tokens), so thinking on bills and bounds on completion_tokens alone. Each of
these is a billing stop (bakeoff.BillingStop: written to the ledger, and no later run in that --out sends until the
owner clears it by hand): a usage without an integer completion_tokens_details.reasoning_tokens, or with more of them
than completion_tokens (charged its max_tokens worst case, or its usage if that is more); completion_tokens past
max_tokens (max_tokens would no longer bound the worst case); reasoning and answer text,
structured reasoning included, past MAX_CHARS_PER_TOKEN characters per billed token (the usage would not cover the
reasoning); an answer with no reasoning text (the run exists to buy reasoning); a null content other than at finish_reason
"length" (a null content at "length" with reasoning text is a truncated answer: billed, kept, scored as no answer).
Every check runs whatever the content. Every prompt is rebuilt from spec.md
at send time and refused unless spec.md still has the sha256 the validated set (and the owner waiver's digest) holds.

Prices are the official per-token prices GET /v1/models?verbose=true returns, read at start and logged; the bill of
each request is its usage times those prices (the API returns no cost), and a response without integer token counts
has an unknown bill. The cap is global and counts, besides what was billed, the worst case of every request in flight
(prompt characters as tokens plus max_tokens, at the official prices); an unknown bill is charged its worst case and
stops the run. Jobs interleave across models, so a stop leaves every model with about the same coverage. The gate,
the single writer, one POST per request, bounded concurrency, writing before scoring and resuming are bakeoff.py's.
NEBIUS_API_KEY is read from the environment or the env file and never printed or written. Answers land in
<out>/<model>.jsonl in the teacher schema build_sft_rows.py reads, with a .settings.json beside them, per-answer
verdicts in <model>.jsonl.verdicts.jsonl, and the summary in <out>/summary.json.
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bakeoff import (SETTINGS_UNCOMPARED, VERILOG, BillingStop, Budget, close_model_files, latest_notes,  # noqa: E402
                     reasoning_text, run_main, scan_for_key, scrub, text_chars, verified_messages,
                     ledger_spend, load_training_set, open_model_files, pick_questions, planned_jobs, post,
                     read_key, read_ledger, send_all, summarise, verify_no_unknown_cost, worst_case_usd,
                     write_sidecar)
from eval import paid_requests  # noqa: E402
from prompts import PROMPT_VERSION, task_messages  # noqa: E402

BASE_URL = "https://api.tokenfactory.nebius.com/v1"
MODELS = [
    "moonshotai/Kimi-K3.1-Pro",
    "moonshotai/Kimi-K3",
    "zai-org/GLM-5.3",
    "deepseek-ai/DeepSeek-V4-Pro-0813",
    "nvidia/Nemotron-3-Ultra-550b-a55b",
    "nvidia/Nemotron-3.5-Super-VL",  # cheap control
    "openai/gpt-oss-120b",  # Apache-2.0 open weights; owner probe 5 Dec: 40/40 train, 66/69 Lightning zero-pass
]
TEMPERATURE, TOP_P, MAX_TOKENS = 0.8, 0.95, 2048  # thinking off; thinking on takes --temperature, --top-p, --max-tokens
# Thinking off: reasoning_effort "none" is the documented switch; chat_template_kwargs is the vLLM one the API passes on.
THINKING_OFF = {"reasoning_effort": "none", "chat_template_kwargs": {"enable_thinking": False}}
EFFORTS = ("low", "high", "max")  # platform.kimi.ai/docs/guide/use-reasoning-effort: K3 series, default "max"
# Models whose Nebius usage carries no completion_tokens_details at all (probe 5 Dec: gpt-oss-120b, 4,879 completion
# tokens, 18,589 characters of reasoning and answer, completion_tokens_details null, no cost field): their
# completion_tokens is taken as the whole output, still bounded by max_tokens and MAX_CHARS_PER_TOKEN.
UNREPORTED_REASONING = {"openai/gpt-oss-120b"}
MAX_CHARS_PER_TOKEN = 6  # the thinking-off Kimi answers averaged 2.9 characters per completion token


def thinking_payload(thinking: str, effort: str | None) -> dict:
    return THINKING_OFF if thinking == "off" else {"reasoning_effort": effort}


def reported_reasoning_tokens(usage: dict):
    """completion_tokens_details.reasoning_tokens as reported: an int, or None when absent or not an int."""
    details = usage.get("completion_tokens_details")
    reasoning = details.get("reasoning_tokens") if isinstance(details, dict) else None
    return reasoning if type(reasoning) is int and reasoning >= 0 else None


def output_tokens(usage: dict) -> int | None:
    """Thinking off: completion_tokens plus any separately reported reasoning tokens; None if not integers."""
    completion = usage.get("completion_tokens")
    details = usage.get("completion_tokens_details")
    reasoning = details.get("reasoning_tokens", 0) if isinstance(details, dict) else 0
    if type(completion) is not int or completion < 0 or type(reasoning) is not int or reasoning < 0:
        return None
    return completion + reasoning


CONCURRENCY = 6  # far under the published 1,000 requests and 1-2M tokens per minute


def official_prices(base_url: str, key: str, models=None) -> dict[str, dict]:
    request = urllib.request.Request(base_url + "/models?verbose=true", headers={"Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            listed = {m["id"]: m for m in json.loads(response.read())["data"]}
    except urllib.error.HTTPError as error:
        body = error.read(400 + len(key)).decode(errors="replace").replace(key, "<redacted>")[:400]  # redact, then cut
        error.close()
        raise SystemExit(f"price list: HTTP {error.code}: {body}") from None
    models = models or MODELS
    missing = [m for m in models if m not in listed]
    if missing:
        raise SystemExit(f"not served on Nebius: {missing}")
    return {m: {"prompt": float(listed[m]["pricing"]["prompt"]), "completion": float(listed[m]["pricing"]["completion"]),
                "quantization": listed[m].get("quantization"), "limits": listed[m].get("per_request_limits")}
            for m in models}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--env-file", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--questions", type=int, help="seeded draw size (default 50)")
    ap.add_argument("--answers", type=int, default=2)
    ap.add_argument("--cap-usd", type=float, required=True)
    ap.add_argument("--seed", type=int, default=20261205)
    ap.add_argument("--estimate-only", action="store_true")
    ap.add_argument("--concurrency", type=int, default=CONCURRENCY,
                    help=f"requests in flight, 1 to {CONCURRENCY} (1: the first error stops every later request)")
    ap.add_argument("--max-errors", type=int, default=1,
                    help="failed requests before every model stops (default 1: the owner stops on the first error)")
    ap.add_argument("--isolation-report", type=Path, default=VERILOG / "data" / "isolation-report.json")
    ap.add_argument("--models", default=",".join(MODELS), help="comma-separated subset of the vetted MODELS")
    ap.add_argument("--owner-waiver", default="", help="owner's reason to skip the isolation report for this training "
                    "set only; recorded in settings.json")
    ap.add_argument("--task-ids", type=Path, help="JSON file with a 'tasks' list (e.g. chip/hard-questions.json): ask "
                    "exactly these training questions, in that order; excludes --questions and --families")
    ap.add_argument("--families", help="comma-separated families of the training set to draw questions from "
                    "(default: all); recorded in settings.json")
    ap.add_argument("--thinking", choices=("off", "on"), default="off")
    ap.add_argument("--reasoning-effort", choices=EFFORTS, help="with --thinking on (required)")
    ap.add_argument("--max-tokens", type=int, help="with --thinking on (required): reasoning plus the answer")
    ap.add_argument("--temperature", type=float, help="with --thinking on (required; Kimi's K3 docs fix 1.0)")
    ap.add_argument("--top-p", type=float, help="with --thinking on (required; Kimi's K3 docs fix 0.95)")
    a = ap.parse_args(argv)
    if not 1 <= a.concurrency <= CONCURRENCY:
        raise SystemExit(f"--concurrency must be 1 to {CONCURRENCY}")
    sampling = (a.reasoning_effort, a.max_tokens, a.temperature, a.top_p)
    if a.thinking == "on" and (None in sampling or a.max_tokens < 1):
        raise SystemExit("--thinking on needs --reasoning-effort, a positive --max-tokens, --temperature and --top-p")
    if a.thinking == "off" and any(v is not None for v in sampling):
        raise SystemExit("--reasoning-effort, --max-tokens, --temperature and --top-p are for --thinking on (thinking "
                         "off uses the bake-off's fixed settings)")
    max_tokens = a.max_tokens or MAX_TOKENS
    temperature = TEMPERATURE if a.temperature is None else a.temperature
    top_p = TOP_P if a.top_p is None else a.top_p
    thinking = thinking_payload(a.thinking, a.reasoning_effort)
    models = [m for m in a.models.split(",") if m]
    if not models or len(set(models)) != len(models) or any(m not in MODELS for m in models):
        raise SystemExit(f"--models must be a non-empty subset of {MODELS}, each named once")
    os.chdir(VERILOG)
    key = read_key(a.env_file, "NEBIUS_API_KEY")  # first, so every later print or write is scrubbed
    families = None if a.families is None else a.families.split(",")
    if families is not None and (not all(families) or len(set(families)) != len(families)):
        raise SystemExit("--families must name distinct families, comma-separated")
    taskset = load_training_set(a.tasks, a.isolation_report, scrub(a.owner_waiver))
    if families is not None and set(families) - {t.family for t in taskset.tasks}:
        raise SystemExit(f"--families names families {sorted(set(families) - {t.family for t in taskset.tasks})} "
                         f"that {taskset.name} does not hold")
    if a.task_ids is not None:
        if families is not None or a.questions is not None:
            raise SystemExit("--task-ids excludes --questions and --families")
        wanted = json.loads(a.task_ids.read_text())["tasks"]
        by_id = {t.id: t for t in taskset.tasks}
        if not wanted or len(set(wanted)) != len(wanted) or set(wanted) - set(by_id):
            raise SystemExit(f"--task-ids: the list must be non-empty, distinct and inside {taskset.name}; "
                             f"{len(set(wanted) - set(by_id))} ids are not in it")
        questions = [by_id[t] for t in wanted]
    else:
        questions = pick_questions([t for t in taskset.tasks if families is None or t.family in families],
                                   50 if a.questions is None else a.questions, a.seed)
    prices = official_prices(BASE_URL, key, models)
    worst = {(m, q.id): worst_case_usd(task_messages(q), max_tokens, p["prompt"], p["completion"])
             for q in questions for m, p in prices.items()}
    print(scrub(json.dumps({"questions": len(questions), "answers": a.answers, "models": models,
                      "price_per_M": {m: [round(p["prompt"] * 1e6, 3), round(p["completion"] * 1e6, 3)]
                                      for m, p in prices.items()},
                      "worst_case_usd_if_every_answer_hits_max_tokens": round(a.answers * sum(worst.values()), 2),
                      "thinking": thinking, "max_tokens": max_tokens, "cap_usd": a.cap_usd}, indent=1)))
    if a.estimate_only:
        return
    a.out.mkdir(parents=True, exist_ok=True)
    paths = {m: a.out / (m.replace("/", "_") + ".jsonl") for m in models}
    with paid_requests.output_lock(a.out / "run"):
        verify_no_unknown_cost(a.out)
        write_sidecar(a.out / "settings.json", {
            "api": "nebius", "base_url": BASE_URL, "taskset": taskset.name, "taskset_digest": taskset.digest,
            "role": taskset.role, "questions": [q.id for q in questions], "answers": a.answers, "seed": a.seed,
            "temperature": temperature, "top_p": top_p, "max_tokens": max_tokens, "thinking": thinking,
            "prices": prices, "cap_usd": a.cap_usd, "owner_waiver": scrub(a.owner_waiver).strip() or None,
            **({"families": sorted(families)} if families is not None else {}),
            "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
            SETTINGS_UNCOMPARED)
        for model, path in paths.items():
            write_sidecar(Path(f"{path}.settings.json"), {
                "origin": "teacher", "api": "nebius", "model": model, "taskset_digest": taskset.digest,
                "prompt_version": PROMPT_VERSION, "tasks": [q.id for q in questions], "n": a.answers,
                "temperature": temperature, "top_p": top_p, "max_tokens": max_tokens, "thinking": a.thinking,
                **({"reasoning_effort": a.reasoning_effort} if a.thinking == "on" else {})})
        planned = {m: planned_jobs(p, m, questions, a.answers, a.seed, lambda q, m=m: worst[(m, q.id)])
                   for m, p in paths.items()}
        budget = Budget(a.cap_usd, spent=sum(ledger_spend(ledger) for _, ledger in planned.values()))
        # Interleaved: question by question, answer by answer, every model in turn.
        by_slot = {(j.model, j.task.id, j.index): j for jobs, _ in planned.values() for j in jobs}
        jobs = [by_slot[(m, q.id, i)] for q in questions for i in range(a.answers) for m in models
                if (m, q.id, i) in by_slot]

        def ask(job):
            return post(BASE_URL + "/chat/completions", key, {
                "model": job.model, "messages": verified_messages(job.task), "temperature": temperature, "top_p": top_p,
                "max_tokens": max_tokens, "seed": job.seed, **thinking}, 1800 if a.thinking == "on" else 600)

        unbounded = []  # answers max_tokens did not bound, or whose usage did not cover their text

        def cost_of(job, response):
            usage = response.get("usage") if isinstance(response.get("usage"), dict) else {}
            prompt, completion = usage.get("prompt_tokens"), usage.get("completion_tokens")
            choices = response.get("choices")
            message = choices[0].get("message") if isinstance(choices, list) and choices and isinstance(
                choices[0], dict) else None
            message = message if isinstance(message, dict) else {}
            price = prices[job.model]
            if a.thinking == "off":
                output = output_tokens(usage)
                if type(prompt) is not int or prompt < 0 or output is None:
                    return BillingStop(None, "no cost: the usage holds no integer prompt and output token counts")
                return prompt * price["prompt"] + output * price["completion"]
            if type(prompt) is not int or prompt < 0 or type(completion) is not int or completion < 0:
                return BillingStop(None, "no cost: the usage holds no integer prompt and output token counts")
            reasoning = reported_reasoning_tokens(usage)
            if reasoning is None and job.model in UNREPORTED_REASONING and usage.get("completion_tokens_details") is None:
                reasoning = 0  # no details block at all: completion_tokens is the whole output; the chars check bounds it
            if reasoning is None or reasoning > completion:
                return BillingStop(max(job.worst, prompt * price["prompt"] + completion * price["completion"]),
                                   f"{job.task.id}: the usage reports completion_tokens_details.reasoning_tokens "
                                   f"{reasoning} for {completion} completion tokens (missing, or not inside them); "
                                   "charged the max_tokens worst case")
            output = completion  # reasoning is inside completion_tokens
            cost = prompt * price["prompt"] + output * price["completion"]
            chars = text_chars(message)
            if output > max_tokens or chars > MAX_CHARS_PER_TOKEN * output:
                # charged what the usage says, and nothing more is sent: the worst case no longer bounds a request
                unbounded.append(f"{job.task.id}: {output} output tokens for {chars} characters "
                                 f"with max_tokens {max_tokens}")
                print(scrub(f"stopping: {unbounded[-1]}"), flush=True)
                return BillingStop(cost, f"the worst case did not bound {unbounded[-1]}")
            if not reasoning_text(message).strip():
                return BillingStop(cost, f"{job.task.id}: thinking on, but the answer returned no reasoning text")
            content, finish = message.get("content"), choices[0].get("finish_reason")
            if content is None and finish != "length":
                return BillingStop(cost, f"{job.task.id}: null content with finish_reason {finish!r} (only a "
                                         "truncated answer, at 'length', may have none)")
            if content is not None and not isinstance(content, str):
                return BillingStop(cost, f"{job.task.id}: the content is not a string")
            return cost

        def record_of(job, response, cost):
            choice = response["choices"][0]
            message = choice["message"]
            usage = response.get("usage") if isinstance(response.get("usage"), dict) else {}
            kept = {"role": "assistant", "content": message["content"]}
            kept.update({k: v for k, v in message.items() if k.startswith("reasoning") and v})
            return {"task": job.task.id, "task_dir": job.task.rel_dir, "spec_sha256": job.task.spec_sha256,
                    "completion_id": f"{job.task.id}/{job.model}/s{job.index}", "source": f"model:{job.model}",
                    "sample_index": job.index, "request_seed": job.seed, "provider": "nebius",
                    "usage": {"prompt_tokens": usage.get("prompt_tokens"),
                              "completion_tokens": usage.get("completion_tokens"),
                              "completion_tokens_details": usage.get("completion_tokens_details"),
                              "cost": None if cost is None else round(cost, 6)},
                    "message": kept, "finish_reason": choice.get("finish_reason")}

        files = {m: open_model_files(p) for m, p in paths.items()}
        try:
            _, why = send_all(jobs, ask=ask, cost_of=cost_of, record_of=record_of, budget=budget, files=files,
                              concurrency=a.concurrency, max_errors=a.max_errors,
                              null_content_ok=a.thinking == "on")
        finally:
            close_model_files(files)
    summary = [summarise(m, latest_notes(Path(f"{paths[m]}.verdicts.jsonl")),
                         read_ledger(Path(f"{paths[m]}.ledger.jsonl"))) for m in models]
    if unbounded:
        why = f"the worst case did not bound {len(unbounded)} answers: {unbounded[0]}"
    standing = {k: v for s in summary for k, v in s["billing_stops"].items()}
    if standing and not why:
        why = f"billing stop: {next(iter(standing.values()))}"
    result = {"stopped_early": why, "total_usd": round(budget.spent, 4), "models": summary}
    (a.out / "summary.json").write_text(scrub(json.dumps(result, indent=1)))
    print(scrub(json.dumps(result, indent=1)))
    scan_for_key(a.out)
    incomplete = [s["model"] for s in summary
                  if s["outstanding_requests"] or s["paid_unanswered"] or s["answered"] < len(questions) * a.answers]
    if why or incomplete:
        raise SystemExit(f"incomplete: {why or ''} {incomplete} (see summary.json)")


if __name__ == "__main__":
    run_main(main)
