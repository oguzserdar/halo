"""Quote a thinking-on teacher run from a complete probe's answers: measured reasoning length and cost, the probe's
largest answer as observed, and the cost of 600 x 1 and 600 x 2 at the measured mean and at the worst case.

    VERILOG_DIR=<competition/verilog checkout> python3 teacher_quote.py <probe out>/<model>.jsonl [<another
        effort's probe>/<model>.jsonl ...] [--questions 600] [--max-tokens N]

Each probe is quoted under its reasoning effort (one probe per effort). Per effort, besides the quote: pass rate,
completion_tokens of the passing answers at p50, p90 (nearest rank) and max, and how many answers (all, and passing)
exceed LONG_TOKENS.

A partial probe is refused: every planned slot (settings.json questions x answers) answered once, with reasoning text
returned, and a ledger with no standing stop, outstanding request or paid unanswered slot. Stops the owner cleared are
listed in the output. Per answer: prompt
and output tokens as nebius_bakeoff.py billed them (completion_tokens, which holds the reasoning tokens), whether
reasoning text came back (bakeoff.reasoning_text), its characters and an estimate of its tokens (characters /
CHARS_PER_TOKEN, measured on the thinking-off Kimi answers) beside the reasoning tokens the usage reports, the
simulator verdict (a pass is reward 1.0) and the billed cost. The worst case of a request is the largest prompt bound
over the probe's whole training set (bakeoff.worst_case_usd's bytes-plus-template count) plus max_tokens (--max-tokens,
else the probe's own) at the official prices; five observed answers bound nothing. proposed_max_tokens (twice the
largest observed output, rounded up to 4096) is only a suggestion, quoted nowhere.
"""

import argparse
import json
import math
import os
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bakeoff import VERILOG, answers as answer_records, read_ledger, reasoning_text, worst_case_usd  # noqa: E402
from prompts import task_messages  # noqa: E402
from tasksets import load_taskset  # noqa: E402

LONG_TOKENS = 8192  # half the probe's max_tokens: answers past it would not fit an 8192 budget
CHARS_PER_TOKEN = 2.88  # the 600 x 4 thinking-off Kimi answers: 650.6 characters for 226.0 completion tokens


def complete_probe(answers: Path) -> tuple[dict, list[dict]]:
    """The probe's settings.json and the owner's clear_stop lines; SystemExit unless the probe is complete (see the
    module docstring)."""
    settings = json.loads((answers.parent / "settings.json").read_text())
    planned = {(q, i) for q in settings["questions"] for i in range(settings["answers"])}
    records = [r for _, r in answer_records.records(answers)]
    got = [(r["task"], r["sample_index"]) for r in records]
    if len(got) != len(set(got)) or set(got) != planned:
        raise SystemExit(f"partial probe: {len(set(got) & planned)} of {len(planned)} planned slots answered "
                         f"({len(got)} answers); a quote needs every slot answered once")
    empty = [f"{r['task']}#{r['sample_index']}" for r in records if not reasoning_text(r["message"]).strip()]
    if empty:
        raise SystemExit(f"partial probe: no reasoning text returned for {empty}")
    ledger_path = Path(f"{answers}.ledger.jsonl")
    if not ledger_path.exists():
        raise SystemExit(f"partial probe: no ledger at {ledger_path}")
    ledger = read_ledger(ledger_path)
    if ledger.stops or ledger.unknown_cost:
        raise SystemExit(f"partial probe: the ledger holds a standing billing stop "
                         f"({next(iter(ledger.stops.values()), 'an unknown cost')})")
    if ledger.outstanding or ledger.paid_unanswered:
        raise SystemExit(f"partial probe: outstanding {sorted(ledger.outstanding)}, paid unanswered "
                         f"{sorted(ledger.paid_unanswered)}")
    return settings, [e for _, e in answer_records.records(ledger_path) if "clear_stop" in e]


def measure(answers: Path) -> list[dict]:
    verdicts = {}
    path = Path(f"{answers}.verdicts.jsonl")
    for line in (path.open() if path.is_file() else []):
        note = json.loads(line)
        if "verdict" in note:
            verdicts[(note["task"], note["sample_index"])] = note["verdict"].get("reward") == 1.0
    rows = []
    for line in answers.open():
        record = json.loads(line)
        usage, message = record["usage"], record["message"]
        details = usage.get("completion_tokens_details") or {}
        reasoning = reasoning_text(message)
        rows.append({"task": record["task"], "prompt_tokens": usage["prompt_tokens"],
                     "output_tokens": usage["completion_tokens"],
                     "reasoning_tokens_reported": details.get("reasoning_tokens"),
                     "reasoning_returned": bool(reasoning.strip()), "reasoning_chars": len(reasoning),
                     "reasoning_tokens_estimate": round(len(reasoning) / CHARS_PER_TOKEN),
                     "answer_chars": len(message.get("content") or ""), "cost": usage["cost"],
                     "passed": verdicts.get((record["task"], record["sample_index"])),
                     "finish_reason": record["finish_reason"]})
    return rows


def quote(rows: list[dict], prices: dict, questions: int, max_tokens: int, prompt_tokens_bound: int) -> dict:
    if not rows or any(r["cost"] is None for r in rows):
        raise SystemExit("the probe has no answers, or an answer without a cost: nothing to quote from")
    observed = max(r["output_tokens"] for r in rows)
    mean_cost = statistics.mean(r["cost"] for r in rows)
    worst_request = prompt_tokens_bound * prices["prompt"] + max_tokens * prices["completion"]
    return {"answers": len(rows), "truncated": sum(r["finish_reason"] == "length" for r in rows),
            "passed": sum(r.get("passed") is True for r in rows),
            "reasoning_returned": sum(r.get("reasoning_returned") is True for r in rows),
            "output_tokens": {"mean": round(statistics.mean(r["output_tokens"] for r in rows)),
                              "observed_max": observed},
            "reasoning_chars_mean": round(statistics.mean(r["reasoning_chars"] for r in rows)),
            "mean_cost_usd": round(mean_cost, 5), "max_tokens": max_tokens,
            "prompt_tokens_bound": prompt_tokens_bound,
            "proposed_max_tokens": 4096 * math.ceil(2 * observed / 4096),
            "quotes_usd": {f"{questions}x{k}": {"at_probe_mean": round(questions * k * mean_cost, 2),
                                                  "worst_case": round(questions * k * worst_request, 2)}
                           for k in (1, 2)},
            "per_answer": rows}


def nearest_rank(values: list[int], p: float) -> int:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p * len(ordered)) - 1)]


def lengths(rows: list[dict]) -> dict:
    """Pass rate, the passing answers' completion_tokens at p50, p90 and max (None with no pass), and the answers past
    LONG_TOKENS."""
    passing = [r["output_tokens"] for r in rows if r.get("passed") is True]
    return {"answers": len(rows), "passed": len(passing), "pass_rate": round(len(passing) / len(rows), 3),
            "passing_completion_tokens": {"p50": nearest_rank(passing, 0.5), "p90": nearest_rank(passing, 0.9),
                                          "max": max(passing)} if passing else None,
            f"over_{LONG_TOKENS}": {"all": sum(r["output_tokens"] > LONG_TOKENS for r in rows),
                                    "passing": sum(t > LONG_TOKENS for t in passing)}}


def prompt_bound(settings: dict) -> int:
    """The largest prompt token bound over the probe's training set, which must still load to the probe's digest."""
    os.chdir(VERILOG)
    taskset = load_taskset(settings["taskset"])
    if taskset.digest != settings["taskset_digest"]:
        raise SystemExit(f"{settings['taskset']} loads with digest {taskset.digest}, the probe used "
                         f"{settings['taskset_digest']}")
    return max(round(worst_case_usd(task_messages(t), 0, 1.0, 0.0)) for t in taskset.tasks)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("answers", type=Path, nargs="+", help="one probe's answers per reasoning effort")
    ap.add_argument("--questions", type=int, default=600)
    ap.add_argument("--max-tokens", type=int, help="quote at this max_tokens instead of each probe's")
    a = ap.parse_args(argv)
    by_effort = {}
    for answers in (p.resolve() for p in a.answers):
        settings, cleared = complete_probe(answers)
        sidecar = json.loads(Path(f"{answers}.settings.json").read_text())
        effort = sidecar.get("reasoning_effort")
        if effort is None or effort in by_effort:
            raise SystemExit(f"{answers}: reasoning effort {effort!r} is missing or already quoted; one probe per effort")
        rows = measure(answers)
        by_effort[effort] = {"probe": str(answers), "cleared_stops": cleared, "lengths": lengths(rows),
                             **quote(rows, settings["prices"][sidecar["model"]], a.questions,
                                     a.max_tokens or settings["max_tokens"], prompt_bound(settings))}
    print(json.dumps({"by_effort": by_effort}, indent=1))


if __name__ == "__main__":
    main()
