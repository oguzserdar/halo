#!/usr/bin/env python3
"""Build Halo SFT rows from simulator-passing answers: step 1 of training (GRPO, step 2, starts from the SFT model;
configs/offline-grpo-lightning-verilog-real-lora.yaml).

Sources, one completions file each with its own settings file (owner, 4 Dec: teacher data is allowed):
  * --completions: the base model's vLLM samples and their .settings.json, read through the same intake as
    build_offline_grpo.py (train_intake.load: train-role sets and items only, known sources, one record per slot, the
    run's settings and request seeds, thinking off, references, truncation);
  * --teacher-completions (repeatable): answers of a stronger open-weight teacher sampled over OpenRouter, read through
    train_intake.load_teacher, the explicit teacher schema (origin "teacher" settings, provider, usage block, no token
    ids, no request seed). Reasoning is stripped (reasoning fields, <think> blocks); the final answer is scored and
    becomes the row, since rows train thinking-off.
At least one source. A completion_id may appear in one file only (the render gate maps rows to records by it).

Selection, deterministic:
  * a passing answer is one that scored 1.0 (every check of the bench passed) and whose design ends with an explicit
    endmodule; nothing else enters. Its row is that design alone, in one verilog fence (prose and other blocks of the
    answer are not trained);
  * per prompt, designs are deduplicated across all sources by their design after comment and whitespace
    normalisation (score.py);
  * per prompt the BASE pass rate (base full passes / base completions received for it) sets how many distinct
    designs are kept: 4 at a rate up to 0.25, 3 up to 0.5, 2 above, never more than exist. A prompt with no base
    sample counts as rate 0 (4). Teacher passes do not move the cap, so prompts the base rarely solves keep the most;
  * fill order: round robin over sources in command-line order (base first, then teachers as given), each source's
    passing designs in file order, a design already taken skipped. A prompt with one distinct passing design keeps
    that one row; no answer is duplicated;
  * --max-family-share caps each family's share of the rows (rows past the first of a prompt go first);
  * thinking on: a passing trace over --max-trace-tokens (default 32,768, the serving limit) is dropped, counted per
    source and family; a prompt with a passing base trace keeps its shortest one first, then the prompt's passing
    traces are taken shortest first across all sources (in place of the round robin above), and the manifest records the rule and the kept traces' length distribution. A base trace's
    row is the model's turn as emitted (reasoning, </think>, the whole answer), so the gate can compare every id it
    sampled; a teacher's keeps the fenced design after its reasoning. A trace's length is the tokens its turn took: a base record's completion token ids (Lightning's), a teacher's
    usage.completion_tokens (the teacher's tokenizer, not Lightning's).
  * --repair-failed (owner, 6 Dec): repair rows, origin "repaired". A base answer that failed to compile because an
    output was declared in the port list and again as a body reg, or assigned in an always block as a net, is fixed
    at the declaration only (decl_repair.py, checked line by line), re-scored, and kept on a full pass. Its row is
    the model's own turn (reasoning, </think>, answer) byte for byte except the fixed declaration lines (the edit is
    made inside the answer text, train_intake.repaired_answer). Only records of the approved base model at its
    pinned revision are repaired. Every repair row is kept, outside the per-prompt cap, and the manifest's "repairs"
    lists each answer tried with its whole diagnostic, diff and verdicts. The render gate re-derives the fix from a
    fresh diagnostic and re-scores it.
  * --teacher-only-unsolved (owner, 6 Dec; 7 Dec: a repair does not count): teacher rows only for questions where
    the base model has no full pass as written in any sample, at most one teacher row each; a question passed only
    after a declaration repair keeps its repair rows and may also take one teacher row. Base and repair rows are
    unchanged. Recorded in the manifest's selection block.
  * --sampling-system-file F (context distillation, owner 8 Dec): the base-nebius runs were sampled with the system
    prompt in F (nebius_lightning.py --system-file); every base file must record exactly that text
    (train_intake.system_prompt_problem). Rows are rendered from task_messages as always, so no row carries the
    prompt; a passing answer whose reasoning or answer names the prompt (LESSON_MENTION) is not a candidate, and the
    manifest counts those per file. Not with --repair-failed (a repair row's gate check reads the sampled prompt ids).
  * an explicit --per-prompt-cap N (N > 0) fills a prompt's slots from the base model's first N passing traces alone
    (shortest first with thinking on, duplicate designs allowed), then teacher passes fill only the slots left.

Output (--out, JSONL), Halo's SFT format (agent-docs/training-methods/sft.md, "Dataset"; conversation_field "prompt"):
    {"prompt": [{"role": "user", "content": <task_messages(task), the prompt the sampler sent>},
                {"role": "assistant", "content": "```verilog\n<the design the simulator passed>```"}]}
The assistant turn holds role and content only. With train_on_completions_only and assistant_message_template
"<|im_start|>assistant\\n" (configs/sft-lightning-verilog-lora.yaml) the loss covers the assistant turn only.
check_render_tokens.py checks the render in Halo's image: base rows against vLLM's token ids, teacher rows by a
render / re-tokenize round trip with the Lightning tokenizer. Rows are routed by the manifest's "origin".

Teacher answers go in as plain SFT rows, not through Halo's teacher_distill trainer: that path loads the full frozen
teacher on every rank and needs identical tokenizers (agent-docs/training-methods/distillation/teacher-distillation.md).

The manifest records each source (origin, model, providers, usage, file hashes), rows per source and per family, one
line per row (task, family, origin, source, completion_id, rank), "generated_with" lines for the submission's
finetune.generated_with ("modal: <base hub id>" when a base row is kept, "openrouter: <model>" per contributing teacher), and a sizing line for the SFT config.
"""

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import score  # noqa: E402
import train_intake  # noqa: E402
from prompts import PROMPT_VERSION, task_messages  # noqa: E402

ROWS_PER_STEP = 32  # the SFT config: per_device_train_batch_size 1 x gradient_accumulation_steps 16 x 2 ranks
MAX_TRACE_TOKENS = 32768  # the serving limit: a longer trace is one the served model could not finish
KEEP_BY_RATE = ((0.25, 4), (0.5, 3), (1.0, 2))
# The base samples were generated on Modal with vLLM (owner, 4 Dec); the served name in the settings is not the hub id.
BASE_GENERATED_WITH = "modal: nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16"


# An answer that talks about the prompt it was sampled with ("the system prompt says...") would teach the trained model,
# which never sees that prompt, to refer to instructions that are not there. Such passes are skipped, never edited.
LESSON_MENTION = re.compile(r"system (prompt|message)|the rules|rules (say|state)|instructions? (say|state|tell)|"
                            r"as instructed|we('re| are) told|be brief|the guidance|per the (rules|instructions)", re.I)


LESSON_RUN_WORDS = 8  # a reasoning that repeats this many consecutive words of the prompt quotes it (owner, 8 Dec)
WORD = re.compile(r"[a-z0-9_\[\]:-]+")


FENCE = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def prose_of(text: str) -> str:
    """The prompt without its code (fenced blocks and inline spans): copying a code skeleton the prompt offers is the
    behaviour wanted, quoting its prose is not."""
    return FENCE.sub(" ", text)


def word_runs(text: str, n: int = LESSON_RUN_WORDS) -> set:
    words = WORD.findall(text.lower())
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def lesson_hit(x: dict, lesson_runs: set | None = None) -> str | None:
    """"reference" when the reasoning or answer talks about the prompt (LESSON_MENTION), "quote" when the reasoning
    repeats LESSON_RUN_WORDS consecutive words of it, else None."""
    if LESSON_MENTION.search(x.get("reasoning") or "") or LESSON_MENTION.search(x.get("answer") or ""):
        return "reference"
    if lesson_runs and word_runs(x.get("reasoning") or "") & lesson_runs:
        return "quote"
    return None


def mentions_lesson(x: dict, lesson_runs: set | None = None) -> bool:
    return lesson_hit(x, lesson_runs) is not None


def row_answer(x: dict) -> str:
    """The assistant turn of a row: exactly the design the simulator passed, as one verilog fence, nothing else (no
    prose, no other block); thinking on, a base turn whole as the model emitted it. Scoring it extracts that same
    design."""
    if x["origin"] == "repaired":  # the model's own turn, the declaration fix applied inside it
        answer = x["turn"]
    elif "answer" in x:  # thinking on, a base turn: the model's own output, whole
        answer = f"{train_intake.THINK_OPEN}{x['reasoning']}</think>{x['answer']}"
    else:
        answer = train_intake.row_content(x["design"], x.get("reasoning"), x.get("lead", ""))
    if score.extract_design(answer.rsplit("</think>", 1)[-1], x["design_module"])[0] != x["design"]:
        raise SystemExit(f"{x['completion_id']}: the fenced design does not extract back to the scored design")
    return answer


def keep_for(rate: float) -> int:
    return next(k for bound, k in KEEP_BY_RATE if rate <= bound)


def completion_paths(completions_path) -> list:
    """--completions as a list: None, one path, or several (repeated)."""
    if completions_path is None:
        return []
    return [completions_path] if isinstance(completions_path, (str, Path)) else list(completions_path)


def load_sources(completions_path, allow_fixture: bool, tasks: str, model_revision: str | None,
                 settings_path: Path | None, teacher_paths, thinking: bool = False,
                 keep_diagnostics: bool = False, sampling_system: str | None = None) -> list:
    """The base intakes (one per --completions file, vLLM "base" or "base-nebius", their order kept) first, then
    one intake per teacher file, in command-line order. Several base files must share the task set (one --tasks)
    and, for vLLM files, the settings' model (one --model-revision pins it); a base-nebius file's prompt ids must be
    the ones vLLM was sent for the same question where a vLLM file holds it."""
    paths = completion_paths(completions_path)
    if settings_path is not None and len(paths) > 1:
        raise SystemExit("--settings names one file's sidecar; with several --completions each uses its own")
    intakes = [train_intake.load(p, allow_fixture, tasks, model_revision, settings_path, thinking, keep_diagnostics,
                                 sampling_system) for p in paths]
    slots = {}  # one sampled turn (model, question, slot, request seed) is in one base file only
    for p in paths:
        with open(p) as f:
            for line in f:
                c = json.loads(line)
                key = (c.get("source"), c.get("task"), c.get("sample_index"), c.get("request_seed"))
                if None not in key and slots.setdefault(key, str(p)) != str(p):
                    raise SystemExit(f"the sampled turn {key} is in both {slots[key]} and {p}")
    models = {i.run.get("model") for i in intakes if i.origin == "base"}
    if len(models) > 1:
        raise SystemExit(f"the vLLM base files name several models {sorted(map(str, models))}; all base samples "
                         "must come from one pinned model")
    vllm_prompts = {}
    for i in intakes:
        if i.origin == "base":
            for t, ids in i.prompt_ids.items():
                vllm_prompts.setdefault(t, ids)
    for i in intakes:
        if i.origin == "base-nebius" and sampling_system is None:  # with a system prompt the ids differ by design
            differ = sorted(t for t, ids in i.prompt_ids.items() if t in vllm_prompts and vllm_prompts[t] != ids)
            if differ:
                raise SystemExit(f"{i.run['completions_file']}: prompt_token_ids of {differ[:3]} differ from the "
                                 "ids vLLM was sent for the same question")
    intakes += [train_intake.load_teacher(p, tasks, thinking=thinking) for p in teacher_paths]
    if not intakes:
        raise SystemExit("no source: give --completions (base samples) and/or --teacher-completions")
    seen = {}
    for intake in intakes:
        for m in intake.manifest:
            cid = m["completion_id"]
            if cid in seen:
                raise SystemExit(f"completion_id {cid} is in {seen[cid]} and {intake.run['completions_file']}; ids "
                                 "must be unique across sources")
            seen[cid] = intake.run["completions_file"]
    return intakes


def round_robin(queues: list) -> list:
    """First of each queue, then second of each, ..."""
    out = []
    for i in range(max((len(q) for q in queues), default=0)):
        out += [q[i] for q in queues if i < len(q)]
    return out


def trace_stats(values) -> dict:
    """count, p10, p50, p90 (nearest rank), max, and how many are over 8,192 and over 16,384 tokens."""
    v = sorted(values)

    def rank(q):
        return v[max(0, -(-len(v) * q // 100) - 1)] if v else 0
    return {"count": len(v), "p10": rank(10), "p50": rank(50), "p90": rank(90), "max": v[-1] if v else 0,
            "over_8192": sum(1 for x in v if x > 8192), "over_16384": sum(1 for x in v if x > 16384)}


def cap_traces(passing: dict, intakes, max_trace_tokens: int, shortest_first: bool = True) -> None:
    """Thinking on: drop passes over max_trace_tokens (counted on each intake's run, per family) and, with
    shortest_first, order each group's passes shortest first (stable: the base group's files in their order), in
    place."""
    if max_trace_tokens < 1:
        raise SystemExit(f"--max-trace-tokens {max_trace_tokens} is not a positive token count")
    taskset = intakes[0].taskset
    for intake in intakes:
        intake.run["trace_tokens_dropped"] = Counter()
    for per_source in passing.values():
        for si, answers in enumerate(per_source):
            for x in answers:
                if not isinstance(x.get("trace_tokens"), int):
                    raise SystemExit(f"{x['completion_id']}: no token count for its trace (completion token ids or "
                                     "usage.completion_tokens)")
            for x in answers:
                if x["trace_tokens"] > max_trace_tokens:
                    intakes[x["intake_index"]].run["trace_tokens_dropped"][taskset.get(x["task"]).family] += 1
            kept = [x for x in answers if x["trace_tokens"] <= max_trace_tokens]
            answers[:] = sorted(kept, key=lambda x: x["trace_tokens"]) if shortest_first else kept
    for intake in intakes:
        intake.run["trace_tokens_dropped"] = dict(sorted(intake.run["trace_tokens_dropped"].items()))
        intake.run["max_trace_tokens"] = max_trace_tokens


TEACHER_FALLBACK_MODEL = "openai/gpt-oss-120b"  # the only teacher the unsolved fallback takes (owner, 6 Dec)
# Drops that leave no whole answer to score: a turn cut at the token limit or ended for another reason.
UNSCORABLE_DROPS = ("dropped_truncated", "dropped_finish_reason")


def passes_despite_guards(base, thinking: bool) -> set:
    """Tasks where a base answer the intake dropped unscored for any reason but a cut turn (row guards: trailing
    whitespace, code outside the design, a second module; reasoning that opens with a newline; missing token ids; a
    non-canonical Nebius turn) still passes the simulator as written (trailing whitespace stripped): the base model
    solved them, so no teacher row may stand in for them."""
    dropped = {e["completion_id"] for e in base.manifest
               if str(e.get("status", "")).startswith("dropped_") and e.get("status") not in UNSCORABLE_DROPS}
    solved = set()
    if not dropped:
        return solved
    with open(base.run["completions_file"]) as f:
        for line in f:
            rec = json.loads(line)
            if rec.get("completion_id") not in dropped:
                continue
            task = base.taskset.get(rec["task"])
            msg = rec.get("message") or {}
            text = rec.get("emitted_text") if thinking else msg.get("content")
            if thinking and not isinstance(text, str):  # no emitted_text (no sampled ids): the message's own answer
                content = msg.get("content") if isinstance(msg.get("content"), str) else ""
                text = content if "</think>" in content else f"</think>{content}"
            if not isinstance(text, str) or (thinking and "</think>" not in text):
                continue
            answer = text.split("</think>", 1)[1] if thinking else text  # the answer as written, guards not applied
            verdict = score.score(task.dir, answer.rstrip())
            if verdict.get("status") == "unscored":  # unknown is not "not solved": a teacher row must not follow
                raise SystemExit(f"the scorer could not re-score {rec.get('completion_id')}: {verdict.get('reason')}")
            if verdict.get("reward") == 1.0:
                solved.add(rec["task"])
    return solved


def base_solved(bases, thinking: bool = True) -> set:
    """Tasks the base model solved as written: a full pass among the scored samples of any base file (whatever its
    length or ending), or an answer dropped unscored that passes as written (passes_despite_guards). A repaired pass
    does not count (owner, 7 Dec)."""
    return ({x["task"] for base in bases for x in base.scored if x["reward"] == 1.0}
            | {t for base in bases for t in passes_despite_guards(base, thinking)})


def capped_base_first(per_source, queues, has_base, cap, thinking, shortest_first, dedupe_designs):
    """(considered, kept) for an explicit per-prompt cap: the base model's first ``cap`` passing traces alone
    (cap_traces ordered them shortest first when thinking with shortest_first; duplicate designs allowed, so these
    are its shortest passes), then teacher passes, shortest first or in source order, fill only the slots left, a
    design already kept skipped when dedupe_designs. Teachers never take a base slot."""
    base_all = list(per_source[0]) if has_base else []
    rest = queues[1:] if has_base else queues
    if thinking and shortest_first:
        order = sorted((x for q in rest for x in q), key=lambda x: x["trace_tokens"])
    else:
        order = [x for q in rest for x in q] if thinking else round_robin(rest)
    base_kept = base_all[:cap]
    seen, teacher = {x["design_norm"] for x in base_kept}, []
    for x in order:
        if not dedupe_designs or x["design_norm"] not in seen:
            seen.add(x["design_norm"])
            teacher.append(x)
    return base_all + teacher, base_kept + teacher[:cap - len(base_kept)]


def cap_teacher_share(picked: list, max_share: float | None) -> tuple[list, int]:
    """Teacher rows kept to at most max_share of all rows (lowest rank first, then task id); base rows untouched.
    Returns (rows in their original order, teacher rows dropped)."""
    if max_share is None:
        return picked, 0
    if not 0 < max_share < 1:
        raise SystemExit(f"--max-teacher-share must be between 0 and 1, not {max_share}")
    teacher = [x for x in picked if x["origin"] == "teacher"]
    allowed = math.floor(max_share * (len(picked) - len(teacher)) / (1 - max_share) + 1e-9)
    keep = {id(x) for x in sorted(teacher, key=lambda x: (x["rank"], x["task"]))[:allowed]}
    kept = [x for x in picked if x["origin"] != "teacher" or id(x) in keep]
    return kept, len(picked) - len(kept)


def build(completions_path: Path | None, allow_fixture: bool, tasks: str = "hand-train",
          model_revision: str | None = None, max_family_share: float | None = None,
          settings_path: Path | None = None, teacher_paths=(), thinking: bool = False,
          max_trace_tokens: int = MAX_TRACE_TOKENS, per_prompt_cap: int | None = None,
          shortest_first: bool = True, dedupe_designs: bool = True, teacher_families: set | None = None,
          max_teacher_share: float | None = None, repair_failed: bool = False,
          teacher_only_unsolved: bool = False, sampling_system: str | None = None):
    """per_prompt_cap None keeps up to keep_for(base pass rate) rows a prompt, 0 every one, N at most N;
    shortest_first (thinking on) orders a prompt's traces by length after its reserved base slot, else they keep
    source and file order; dedupe_designs False keeps every passing trace, a repeated design included;
    teacher_families, when set, keeps a teacher's passes only for those families (the base model's for every one);
    repair_failed adds every repair row of the base source (train_intake.repair_failed), after the prompt's capped
    rows and outside the cap, shortest trace first, none deduplicated; thinking on, one over max_trace_tokens is
    dropped and its manifest entry says so."""
    if sampling_system is not None and repair_failed:
        raise SystemExit("--sampling-system-file with --repair-failed: a repair row is checked against the prompt ids "
                         "it was sampled with, which hold the system prompt; build repairs from runs without one")
    if sampling_system is not None and thinking and not shortest_first:
        raise SystemExit("--sampling-system-file keeps the shortest passing answer per task: not with "
                         "--no-shortest-first")
    if sampling_system is not None and not completions_path:
        raise SystemExit("--sampling-system-file needs the base-nebius runs it was used for (--completions)")
    intakes = load_sources(completions_path, allow_fixture, tasks, model_revision, settings_path, teacher_paths,
                           thinking, keep_diagnostics=repair_failed, sampling_system=sampling_system)
    taskset = intakes[0].taskset
    bases = [i for i in intakes if i.origin in train_intake.BASE_ORIGINS]
    base = bases[0] if bases else None
    # Groups: every base file's passes form one queue (group 0, files in command-line order), each teacher its own.
    base_ids = {id(b) for b in bases}
    group_of, groups = [], 1 if bases else 0
    for intake in intakes:
        group_of.append(0 if id(intake) in base_ids else groups)
        groups += 0 if id(intake) in base_ids else 1
    unknown = sorted((teacher_families or set()) - {t.family for t in taskset.tasks})
    if unknown:
        raise SystemExit(f"--teacher-families {unknown} name no family of the task set {taskset.name}")
    base_received = {}
    for b in bases:
        for t, _ in b.received:
            base_received[t] = base_received.get(t, 0) + 1
    passing = {}  # task -> one list per group of its full passes, file order
    for si, intake in enumerate(intakes):
        lesson_runs = word_runs(prose_of(sampling_system)) if sampling_system is not None else None
        if sampling_system is not None and id(intake) in base_ids:
            hits = {x["completion_id"]: lesson_hit(x, lesson_runs) for x in intake.scored if x["reward"] == 1.0}
            skipped = {k: v for k, v in hits.items() if v}
            intake.run["lesson_mentions_skipped"] = {
                "count": len(skipped), "of_passes": len(hits),
                "by_kind": dict(Counter(skipped.values())), "completion_ids": sorted(skipped),
                "pattern": LESSON_MENTION.pattern, "quote_run_words": LESSON_RUN_WORDS}
        for x in intake.scored:
            if sampling_system is not None and id(intake) in base_ids and mentions_lesson(x, lesson_runs):
                continue
            if x["reward"] == 1.0 and x["endmodule"] and not x.get("no_base_row") and (
                    id(intake) in base_ids or teacher_families is None or taskset.get(x["task"]).family in teacher_families):
                passing.setdefault(x["task"], [[] for _ in range(groups)])[group_of[si]].append(
                    {**x, "origin": intake.origin, "intake_index": si})
    base_passes_of = {t: len(per_source[0]) if base else 0 for t, per_source in passing.items()}
    if thinking:
        cap_traces(passing, intakes, max_trace_tokens, shortest_first)
    repairs, repair_entries = {}, []
    if repair_failed:
        if not base:
            raise SystemExit("--repair-failed needs the base model's samples (--completions)")
        candidates = []
        for b in bases:  # vLLM and Nebius base files alike (owner, 6 Dec)
            found, b.repairs = train_intake.repair_failed(b)
            candidates += found
            repair_entries += b.repairs
        for x in candidates:
            if thinking and x["trace_tokens"] > max_trace_tokens:
                x["repair"]["outcome"] = "dropped_over_max_trace_tokens"
                continue
            repairs.setdefault(x["task"], []).append(x)
    solved = set()
    if teacher_only_unsolved:
        if not base:
            raise SystemExit("--teacher-only-unsolved needs the base model's samples (--completions)")
        solved = base_solved(bases, thinking)
        others = sorted({i.run.get("model") for i in intakes if i.origin == "teacher"} - {TEACHER_FALLBACK_MODEL})
        if others:
            raise SystemExit(f"--teacher-only-unsolved takes {TEACHER_FALLBACK_MODEL} rows only (owner, 6 Dec); "
                             f"got {others}")
    picked, per_prompt = [], []
    for task_id in sorted(set(passing) | set(repairs)):
        per_source = passing.get(task_id) or [[] for _ in range(groups)]
        if task_id in solved:  # --teacher-only-unsolved: a teacher's passes never compete for this prompt
            per_source = [a if g == 0 and base else [] for g, a in enumerate(per_source)]
        queues, seen = [], set()
        for answers in per_source:
            q, own = [], set()
            for x in answers:
                if not dedupe_designs or x["design_norm"] not in own:
                    own.add(x["design_norm"])
                    q.append(x)
            queues.append(q)
        base_passes = base_passes_of.get(task_id, 0)
        received = base_received.get(task_id, 0)
        rate = base_passes / received if received else 0.0
        if per_prompt_cap and per_prompt_cap > 0:
            distinct, kept = capped_base_first(per_source, queues, base is not None, per_prompt_cap, thinking,
                                               shortest_first, dedupe_designs)
        else:
            if thinking and not shortest_first:
                order = [x for q in queues for x in q]
            elif thinking:
                # One slot per prompt for its shortest passing base trace (base traces run long), then shortest first.
                reserved = queues[0][:1] if base else []
                order = reserved + sorted((x for q in queues for x in q if x not in reserved),
                                          key=lambda x: x["trace_tokens"])
            else:
                order = round_robin(queues)
            distinct = []
            for x in order:
                if not dedupe_designs or x["design_norm"] not in seen:
                    seen.add(x["design_norm"])
                    distinct.append(x)
            kept = distinct if per_prompt_cap == 0 else distinct[:keep_for(rate)]
        if teacher_only_unsolved:  # no teacher row where the base model solved it, else at most one
            first = next((x for x in kept if x["origin"] == "teacher"), None) if task_id not in solved else None
            kept = [x for x in kept if x["origin"] != "teacher" or x is first]
        k = len(kept)
        per_prompt.append({"task": task_id, "family": taskset.get(task_id).family, "base_received": received,
                           "base_passes": base_passes, "base_pass_rate": round(rate, 4) if received else None,
                           "passes_by_source": {i.run["completions_file"]: sum(1 for a in per_source for x in a
                                                                               if x["intake_index"] == k)
                                                for k, i in enumerate(intakes)},
                           "distinct_passing_designs": len({x["design_norm"] for x in distinct}),
                           "passing_traces_considered": len(distinct), "kept": k,
                           "kept_by_source": dict(Counter(x["source"] for x in kept)),
                           **({"base_solved": task_id in solved} if teacher_only_unsolved else {})})
        repaired = sorted(repairs.get(task_id, []), key=lambda x: x["trace_tokens"]) if thinking \
            else repairs.get(task_id, [])
        if repair_failed:
            per_prompt[-1]["repaired_kept"] = len(repaired)
        for rank, x in enumerate(kept + repaired):
            picked.append({**x, "rank": rank, "base_pass_rate": rate})
    picked, capped = train_intake.cap_family_share(
        picked, lambda x: taskset.get(x["task"]).family, lambda x: (x["rank"], x["task"]), max_family_share)
    picked, teacher_dropped = cap_teacher_share(picked, max_teacher_share)
    for intake in intakes:
        intake.run["family_cap"] = {"max_family_share": max_family_share, "rows_dropped": capped}
        if max_teacher_share is not None:
            intake.run["teacher_cap"] = {"max_teacher_share": max_teacher_share, "rows_dropped": teacher_dropped}
        intake.run["selection"] = {"per_prompt_cap": per_prompt_cap, "shortest_first": shortest_first,
                                   "dedupe_designs": dedupe_designs,
                                   **({"per_prompt_cap_rule": "the base model's first N passing traces alone "
                                       "(shortest first when thinking with shortest_first), duplicate designs "
                                       "allowed; teacher passes fill only the slots left; repair rows outside the "
                                       "cap"} if per_prompt_cap and per_prompt_cap > 0 else {}),
                                   **({"teacher_families": sorted(teacher_families)} if teacher_families else {})}
    kept_repairs = {x["completion_id"] for x in picked if x["origin"] == "repaired"}
    for e in repair_entries:
        if e["outcome"] == "repaired" and e["completion_id"] not in kept_repairs:
            e["outcome"] = "dropped_by_a_share_cap"
    if repair_failed:
        for intake in intakes:
            intake.run["selection"]["repair_failed"] = True
    if teacher_only_unsolved:
        for intake in intakes:
            intake.run["selection"]["teacher_only_unsolved"] = (
                "teacher rows only for questions the base model did not solve as written: no full pass in any base "
                "sample (any trace length); a repaired pass does not count (owner, 7 Dec); at most one teacher row "
                "each (the first the cap order gives); base and repair rows unchanged")
    rows = [{"prompt": task_messages(taskset.get(x["task"])) + [{"role": "assistant", "content": row_answer(x)}]}
            for x in picked]
    return rows, picked, per_prompt, intakes


def source_summary(intake, picked) -> dict:
    ids = {m["completion_id"] for m in intake.manifest}
    mine = [x for x in picked if x["completion_id"] in ids]
    statuses = Counter(m["status"] for m in intake.manifest)
    out = {"origin": intake.origin, "model": intake.run.get("model"), "run": intake.run,
           "slots": train_intake.slot_counts(intake),
           "completions_full_pass": sum(1 for x in intake.scored if x["reward"] == 1.0),
           "rows_written": len(mine),
           "rows_per_family": dict(sorted(Counter(intake.family(x["task"]) for x in mine).items())),
           "verdicts": dict(sorted(statuses.items()))}
    if intake.origin == "teacher":
        provider = {m["completion_id"]: m["provider"] for m in intake.manifest}
        out["providers"] = intake.run["providers"]
        out["rows_per_provider"] = dict(sorted(Counter(provider[x["completion_id"]] for x in mine).items()))
    return out


def summarise(rows, picked, per_prompt, intakes):
    taskset = intakes[0].taskset
    flagged = {m["completion_id"] for i in intakes for m in i.manifest if m.get("matches_reference")}
    lengths = sorted(sum(len(m["content"]) for m in r["prompt"]) for r in rows)
    sources = [source_summary(i, picked) for i in intakes]
    base = next((i for i in intakes if i.origin == "base"), None)
    return {"prompt_version": PROMPT_VERSION, "provenance": score.provenance(), "thinking": intakes[0].run["thinking"],
            "taskset": taskset.name,
            "taskset_role": taskset.role, "taskset_digest": taskset.digest,
            "sources": sources,
            "generated_with": list(dict.fromkeys(
                [BASE_GENERATED_WITH for s in sources if s["origin"] == "base" and s["rows_written"]]
                + [f"nebius: {s['model']}" for s in sources if s["origin"] == "base-nebius" and s["rows_written"]]
                + [f"{s['run']['api']}: {s['model']}" for s in sources
                   if s["origin"] == "teacher" and s["rows_written"]])),
            "base_samples": ({"model": base.run.get("model"), "model_revision": base.run.get("model_revision"),
                              "rows_written": sources[0]["rows_written"]} if base else None),
            "prompts_with_a_pass": len(per_prompt),
            "prompts_with_one_distinct_pass": sum(1 for p in per_prompt if p["distinct_passing_designs"] == 1),
            "rows_written": len(rows),
            "rows_per_origin": dict(sorted(Counter(x["origin"] for x in picked).items())),
            "rows_per_source": dict(Counter(x["source"] for x in picked)),
            "rows_per_family": dict(sorted(Counter(taskset.get(x["task"]).family for x in picked).items())),
            "rows_per_family_and_source": {f: dict(c) for f, c in sorted(family_source(picked, taskset).items())},
            "rows_matching_a_reference": sum(1 for x in picked if x["completion_id"] in flagged),
            "row_chars": {"max": lengths[-1] if lengths else 0,
                          "p95": lengths[int(0.95 * (len(lengths) - 1))] if lengths else 0},
            "family_cap": intakes[0].run["family_cap"],
            "selection": intakes[0].run["selection"],
            "trace_tokens": trace_summary(picked, intakes) if intakes[0].run["thinking"] else None,
            # Thinking-on base rows: "ids" rows train the sampled ids; "text" rows (a non-canonical sampled
            # tokenization) train the canonical encoding of the model's own text, which the render gate checks.
            "base_token_checks": dict(sorted(Counter(x["token_check"] for x in picked if "token_check" in x).items())),
            **({"repairs": repair_summary(picked, intakes)} if intakes[0].run["selection"].get("repair_failed")
               else {}),
            "sizing_epochs": train_intake.sizing(len(rows), ROWS_PER_STEP),
            "train_overrides": train_overrides(train_intake.sizing(len(rows), ROWS_PER_STEP))}


def repair_summary(picked, intakes) -> dict:
    """Repair rows: answers tried per kind and outcome, rows per family, and how many repeat (by normalised design) a
    passing row kept for the same prompt."""
    taskset = intakes[0].taskset
    entries = [e for intake in intakes for e in intake.repairs]  # every base file's attempts
    repaired = [x for x in picked if x["origin"] == "repaired"]
    other = {(x["task"], x["design_norm"]) for x in picked if x["origin"] != "repaired"}
    return {"rule": "a base answer that failed to compile with an output declared twice or assigned procedurally as a "
                    "net, fixed at the declaration only (decl_repair), its reasoning unchanged, re-scored and kept on "
                    "a full pass; outside the per-prompt cap",
            "tried": sum(1 for e in entries if not e["outcome"].startswith("not_tried")),
            "outcomes": dict(sorted(Counter(e["outcome"] for e in entries).items())),
            "by_kind": {k: dict(sorted(Counter(e["outcome"] for e in entries if e["kind"] == k).items()))
                        for k in sorted({e["kind"] for e in entries})},
            "rows": len(repaired),
            "rows_per_family": dict(sorted(Counter(taskset.get(x["task"]).family for x in repaired).items())),
            "rows_repeating_a_kept_design": sum(1 for x in repaired if (x["task"], x["design_norm"]) in other)}


def trace_summary(picked, intakes) -> dict:
    """The trace-length rule, the passes it dropped (per origin and family) and the kept traces' distribution."""
    taskset = intakes[0].taskset
    dropped = {}
    for intake in intakes:
        for family, n in intake.run["trace_tokens_dropped"].items():
            dropped.setdefault(intake.origin, Counter())[family] += n
    groups = {"per_origin": lambda x: x["origin"], "per_source": lambda x: x["source"],
              "per_family": lambda x: taskset.get(x["task"]).family}
    kept = {"all": trace_stats(x["trace_tokens"] for x in picked)}
    for name, key in groups.items():
        values = {}
        for x in picked:
            values.setdefault(key(x), []).append(x["trace_tokens"])
        kept[name] = {k: trace_stats(v) for k, v in sorted(values.items())}
    return {"max_trace_tokens": intakes[0].run["max_trace_tokens"],
            "rule": ("passing traces over max_trace_tokens are dropped; a prompt with a passing base trace keeps its "
                     "shortest one first, then its passing traces are taken shortest first across all sources"
                     if intakes[0].run["selection"]["shortest_first"] else
                     "passing traces over max_trace_tokens are dropped; a prompt's passing traces are kept in source "
                     "and file (sampled) order"),
            "measured_as": {"base": "len(completion_token_ids), Lightning tokens",
                            **({"base-nebius": "len(completion_token_ids), Lightning tokens (Nebius's sampled ids)"}
                               if any(i.origin == "base-nebius" for i in intakes) else {}),
                            "teacher": "usage.completion_tokens, the teacher's own tokens",
                            **({"repaired": "the failing base turn's len(completion_token_ids), before the fix"}
                               if intakes[0].run["selection"].get("repair_failed") else {})},
            "dropped_over_max": {o: dict(sorted(c.items())) for o, c in sorted(dropped.items()) if sum(c.values())},
            "kept": kept}


def family_source(picked, taskset) -> dict:
    out = {}
    for x in picked:
        out.setdefault(taskset.get(x["task"]).family, Counter())[x["source"]] += 1
    return out


def train_overrides(sizing: dict) -> dict:
    """The command-line overrides the plan passes the SFT run, per number of passes: max_steps from the rows, one save
    at the last step (each save folds the expert LoRA into a full ~59 GiB model), and the output directory in the
    plan's run directory on the volume ({run}, filled by the launcher)."""
    return {k: f"--max_steps={sizing[k]['max_steps']} --save_steps={sizing[k]['max_steps']} --output_dir={{run}}/sft"
            for k in ("2_passes", "3_passes")}


def headline(summary) -> str:
    sz = summary["sizing_epochs"]
    parts = []
    for s in summary["sources"]:
        sl = s["slots"]
        parts.append(f"{s['origin']} {s['model']}: {sl['prompts']} prompts x {sl['completions_per_prompt'] or '?'} = "
                     f"{sl['requested_slots']} slots, received {sl['received']}, missing {sl['missing']}, "
                     f"full passes {s['completions_full_pass']}, rows {s['rows_written']}")
    return ("; ".join(parts) + f"; prompts with a pass {summary['prompts_with_a_pass']} "
            f"({summary['prompts_with_one_distinct_pass']} with one distinct design); SFT rows written "
            f"{summary['rows_written']} -> {sz['steps_per_pass']} steps an epoch at {sz['rows_per_step']}; "
            f"train overrides, 2 epochs: {summary['train_overrides']['2_passes']}; 3 epochs: "
            f"{summary['train_overrides']['3_passes']}")


def temporary(path: Path) -> Path:
    return path.with_name(path.name + ".tmp")


def publish(out: Path, rows_text: str, manifest: Path, manifest_text: str) -> None:
    """Both files are written in full beside their targets, then renamed into place, rows first. The manifest holds
    the rows' sha256, so a stop between the two renames leaves a pair the render gate refuses, never one it accepts."""
    out.parent.mkdir(parents=True, exist_ok=True)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    temporary(out).write_text(rows_text)
    temporary(manifest).write_text(manifest_text)
    temporary(out).replace(out)
    temporary(manifest).replace(manifest)


def main():
    ap = argparse.ArgumentParser(description="Write Halo SFT rows from simulator-passing completions.")
    ap.add_argument("--completions", type=Path, action="append",
                    help="the base model's samples (with .settings.json): vLLM (origin base) or Nebius "
                         "(chip/nebius_lightning.py accepted.jsonl, origin base-nebius); repeat for several runs of "
                         "the same task set")
    ap.add_argument("--settings", type=Path, help="the sampler's settings file (default <completions>.settings.json)")
    ap.add_argument("--teacher-completions", type=Path, action="append", default=[],
                    help="a teacher's OpenRouter answers (with .settings.json, origin teacher); repeat per teacher")
    ap.add_argument("--tasks", default="hand-train", help="hand-train (default) or a generate.py folder of split train")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--model-revision", help="hub revision (commit) of the sampled base model; required for model "
                                             "sources in --completions")
    ap.add_argument("--allow-fixture", action="store_true", help="accept fixture:* completions (smoke data only)")
    ap.add_argument("--max-family-share", type=float, help="cap each family's share of the rows written, e.g. 0.2")
    ap.add_argument("--allow-partial", action="store_true",
                    help="build from a teacher file whose producer run is not known complete (recorded per source)")
    ap.add_argument("--allow-under-one-step", action="store_true",
                    help=f"publish fewer than {ROWS_PER_STEP} rows, not one optimizer step (fixtures and smoke data)")
    ap.add_argument("--max-trace-tokens", type=int, default=MAX_TRACE_TOKENS,
                    help="thinking on: drop passing traces longer than this many tokens (default the serving limit)")
    ap.add_argument("--per-prompt-cap", type=int,
                    help="rows a prompt keeps: unset, by the base pass rate (4, 3 or 2); 0, every passing trace")
    ap.add_argument("--no-shortest-first", action="store_true",
                    help="thinking on: keep a prompt's traces in source and file order, not shortest first")
    ap.add_argument("--keep-duplicate-designs", action="store_true",
                    help="keep every passing trace, a design already kept included (rejection-sampling rows)")
    ap.add_argument("--max-teacher-share", type=float,
                    help="cap teacher rows at this share of all rows written, e.g. 0.25 (lowest rank kept first)")
    ap.add_argument("--teacher-families", help="comma-separated families a teacher's rows may come from (default all)")
    ap.add_argument("--teacher-only-unsolved", action="store_true",
                    help="teacher rows only for questions with no base pass (a repaired pass counts as one), at "
                         "most one each")
    ap.add_argument("--repair-failed", action="store_true",
                    help="add repair rows: base answers that failed to compile only for an output declared twice or "
                         "assigned as a net, fixed at the declaration, re-scored, kept on a pass, outside the cap")
    ap.add_argument("--nebius-tokenizer", type=Path,
                    help="the pinned Lightning tokenizer.json: required with a base-nebius source (its answers' "
                         "canonicality is derived from their ids; run with a Python that has tokenizers)")
    ap.add_argument("--sampling-system-file", type=Path,
                    help="the system prompt the base-nebius runs were sampled with (context distillation); rows "
                         "never carry it")
    ap.add_argument("--thinking", choices=("off", "on"), default="off",
                    help="on: the sources were sampled thinking on; rows keep the reasoning before the design")
    a = ap.parse_args()
    train_intake.nebius_tokenizer_path = a.nebius_tokenizer
    if a.nebius_tokenizer is not None and any(
            Path(p).exists() and Path(p).samefile(a.nebius_tokenizer)  # samefile: case-folding filesystems alias names
            for p in (a.out, a.manifest, temporary(a.out), temporary(a.manifest))):
        raise SystemExit("--out/--manifest would overwrite the pinned --nebius-tokenizer")
    train_intake.verify_outputs_apart([a.out, a.manifest, temporary(a.out), temporary(a.manifest)],
                                      [*(a.completions or []), a.settings, *a.teacher_completions,
                                       *([a.sampling_system_file] if a.sampling_system_file else [])])
    completions = a.completions[0] if a.completions and len(a.completions) == 1 else a.completions
    sampling_system = a.sampling_system_file.read_bytes().decode("utf-8") if a.sampling_system_file else None
    rows, picked, per_prompt, intakes = build(completions, a.allow_fixture, a.tasks, a.model_revision,
                                              a.max_family_share, a.settings, a.teacher_completions,
                                              a.thinking == "on", a.max_trace_tokens, a.per_prompt_cap,
                                              not a.no_shortest_first, not a.keep_duplicate_designs,
                                              set(a.teacher_families.split(",")) if a.teacher_families else None,
                                              a.max_teacher_share, a.repair_failed, a.teacher_only_unsolved,
                                              sampling_system)
    partial = {}
    for intake in intakes:
        if intake.origin == "teacher":
            problems = train_intake.producer_problems(intake)
            if problems and not a.allow_partial:
                sys.exit(f"{intake.run['completions_file']}: the producer run is not complete ({'; '.join(problems)});"
                         " finish it, or build from it as it is with --allow-partial")
            partial[intake.run["completions_file"]] = problems
    if not rows:
        sys.exit("no SFT row to write: no completion passed; the outputs are left as they were")
    if len(rows) < ROWS_PER_STEP and not a.allow_under_one_step:
        sys.exit(f"{len(rows)} rows: fewer than {ROWS_PER_STEP} rows, not one optimizer step (the partial batch is "
                 "dropped); the outputs are left as they were")
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    summary = summarise(rows, picked, per_prompt, intakes)
    summary["rows_sha256"] = hashlib.sha256(text.encode()).hexdigest()
    for s in summary["sources"]:
        if s["origin"] == "teacher":
            s["partial"] = partial[s["run"]["completions_file"]]
    taskset = intakes[0].taskset
    lines = [{"row": i, "task": x["task"], "family": taskset.get(x["task"]).family, "origin": x["origin"],
              "source": x["source"], "completion_id": x["completion_id"],
              "design_normalised_sha256": x["design_norm"], "rank_in_prompt": x["rank"],
              **({"token_check": x["token_check"]} if "token_check" in x else {}),
              **({"design_sha256_before": x["repair"]["design_sha256_before"],
                  "design_sha256_after": x["repair"]["design_sha256_after"]} if x["origin"] == "repaired" else {})}
             for i, x in enumerate(picked)]
    publish(a.out, text, a.manifest, json.dumps({"summary": summary, "prompts": per_prompt, "rows": lines,
                                                 "completions": [m for i in intakes for m in i.manifest],
                                                 **({"repairs": [e for i in intakes for e in i.repairs]}
                                                    if a.repair_failed else {})}, indent=2)
            + "\n")
    print(json.dumps(summary, indent=2))
    print(headline(summary))


if __name__ == "__main__":
    main()
