"""The token-render gate's comparison logic, standard library only: do the tokens Halo trains on equal the tokens vLLM
sampled (base rows), and does a teacher answer survive Halo's render and the Lightning tokenizer (teacher rows)?
No third-party import (this repo's stdlib-only modules: the intake, prompts, task sets). check_render_tokens.py
supplies Halo's real code path (inside Halo's image); tests/test_render_gate.py supplies a fake tokenizer and
renderer on a laptop.

Before any token check, the SFT rows must be the builder's (check_sources): the file's sha256 is the manifest's
rows_sha256, every row's record is in a --completions file the manifest lists as a source (teacher files included),
and each row's prompt and answer are what that record yields. A row's origin is bound to its file: the manifest's
origin for that file's sha256, the origin its settings sidecar (<file>.settings.json, its sha256 the manifest's) states,
and, for a record carrying token ids (which the teacher intake refuses), base. check_render_tokens.py also refuses a training config
that would read another file or another model revision (config_problems), or pack rows other than whole
(packing_problems); a packed config's rows are checked as the unpacked rows they are inside a pack.

A "path" object has
    sft(row)  -> (input_ids, labels)            the SFT row as Halo tokenizes and collates it (labels -100 = no loss)
    grpo(row) -> (prompt_ids, [completion_ids]) the offline-GRPO group as Halo tokenizes it
    generation_prompt_ids(messages) -> ids      the prompt as vLLM serves it (template with the generation prompt and
                                                the served chat_template_kwargs, tokenized without added specials)
    encode(text) -> ids                         the Lightning tokenizer, no added specials
    decode(ids) -> str
    eos_ids: set of ids that end an assistant turn
    marker_ids: the config's assistant_message_template, tokenized (Halo labels these tokens too)
    thinking: whether generation prompts render thinking on (the served chat_template_kwargs)

SFT rows are routed by the "origin" the builder wrote in the manifest, never by whether a record has token ids: a base
row without ids fails, and a row with no or an unknown origin fails.

Per sampled record (fields set by eval/sample_completions.py) P = the prompt ids vLLM built, C = the ids it generated.
Checks:
  (a) prompt: SFT input_ids start with P; GRPO prompt_ids == P.
  (b) completion: the ids that train (SFT: labelled; GRPO: completion_ids) are C, then at most the ALLOWED SUFFIX:
      - an end-of-turn id, only when C does not already end with one (Halo closes an open turn, and vLLM leaves the
        stop id out of its ids when it stops on a stop string);
      - then at most 2 ids that decode to whitespace only (the "\n" a ChatML template writes after <|im_end|>).
      Nothing else, and nothing before C.
  (c) SFT only: Halo labels its assistant_message_template's own tokens (include_marker, the owner-approved policy).
      The labelled span starts exactly at the marker, which is the last occurrence of the marker in P (the served
      turn's header); the labels from there to len(P) are P's own tail there, the served prefill exactly
      ("<|im_start|>assistant\n<think></think>" thinking off, "<|im_start|>assistant\n<think>\n" thinking on), and no
      token before the marker is labelled. From len(P) on the span continues without a gap.
  (d) the labelled TARGET ids (not the input ids at those positions) are compared, and an end-of-turn id must be
      among them, so the model learns to stop.
Thinking on, a base row is the model's own turn (reasoning, </think>, the answer as emitted), so its labelled ids
after the served prefill must EQUAL the sampled ids C exactly, which must end with an end-of-turn id: no suffix. Where
C is not its text's canonical encoding (the manifest's token_check "text", which the gate re-derives), the row's text
must be exactly decode(C) and its labels the canonical encoding of that text plus C's end-of-turn id. The rows' task set must be training data
(train_intake.load_train_set: a train role, every item in a train folder).
A record without token ids fails the gate: it cannot be checked. Every row of every file given is checked; there is no
sampling option.

Per repaired SFT row (manifest origin "repaired", build_sft_rows.py --repair-failed: a failing answer of the approved
base model, fixed at the declaration only inside its own text, decl_repair.py), routed to its record in the base file:
  (r0) check_sources (repaired_problem): the approved model, revision and source; the intake's item checks again;
       score.py afresh on the record's answer gives the compile diagnostic the fix is derived from; that fix's shas
       and diff are the manifest's; the row is the record's turn with only that fix; the fixed answer passes afresh.
       Where score.py cannot run, the row fails: no recorded verdict approves it.
  (r1) tokens (check_repaired_tokens): the record's sampled ids decode to the text the fix is derived from; the
       round trip (t0) and (a)-(c) with the record's vLLM prompt ids P and the allowed suffix; thinking on, where
       the sampled ids are canonical, the reasoning through </think> must be the sampled ids. A Nebius record's
       prompt ids must also be the served render. Any other origin is refused.

A base-nebius row (a turn Nebius sampled from Lightning, chip/nebius_lightning.py, origin "base-nebius") is checked
like a base row by its sampled ids, and its record's prompt_token_ids must equal the prompt vLLM serves as the gate
renders it (generation_prompt_ids). A repaired row may come from a vLLM or a Nebius base file (owner, 6 Dec); from a
Nebius file its record must also be an exact Nebius turn (train_intake.nebius_record_problem; non-canonical ids
allowed, as for a vLLM source, since the row is rendered from text) whose
prompt_token_ids are the prompt vLLM serves as the gate renders it.

A merged manifest (merge_sft_parts.py: one rows file from parts built per task set) is checked part by part: the merged
file's sha256, parts that tile the rows, each part's slice against its own manifest (rows_sha256, task set, sources,
records) and each part's task set against its own isolation report (isolation.verify_report).

SFT rows are the design the simulator passed in one verilog fence (build_sft_rows.py), not the sampled text, so (b)
compares the labelled ids with C' = encode(row answer) for both origins (base rows keep their vLLM prompt ids for (a)),
after the round trip (t0) below.

Per teacher SFT row (an OpenRouter answer: no Lightning token ids exist), P' = generation_prompt_ids(the row's user
turn), C' = encode(the assistant text). Checks:
  (t0) decode(C') is the text exactly (the tokenizer round trip), and C' holds no end-of-turn id (a literal
       end-of-turn token inside the text would teach the model to stop there);
  (a)-(c) as above with P' and C' in place of P and C: input_ids start with P', the first labelled position is
       len(P'), the labelled ids are C' plus at most the allowed suffix. Together: the text survives the render and
       re-tokenize round trip, and the loss starts at its first token.
"""

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decl_repair  # noqa: E402
import isolation  # noqa: E402
import score  # noqa: E402
import train_intake  # noqa: E402
from prompts import task_messages  # noqa: E402
from tasksets import load_taskset, resolve_recorded  # noqa: E402

IGNORE = -100
MAX_WS_SUFFIX = 2
PROMPT_FIELD = "prompt_token_ids"
COMPLETION_FIELD = "completion_token_ids"


@dataclass
class Report:
    checked: dict = field(default_factory=lambda: {"sft_rows": 0, "sft_rows_by_text": 0, "sft_teacher_rows": 0,
                                                   "sft_repaired_rows": 0, "sft_nebius_rows": 0,
                                                   "sft_nebius_system_stripped": 0, "grpo_rows": 0,
                                                   "completions": 0})
    failures: list = field(default_factory=list)
    suffixes: dict = field(default_factory=dict)  # allowed suffix description -> count

    def fail(self, kind, where, message):
        self.failures.append({"kind": kind, "where": where, "message": message})

    @property
    def ok(self):
        return not self.failures


def first_diff(a, b) -> int | None:
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


def context(decode, ids, pos, width=8) -> str:
    lo, hi = max(0, pos - width), pos + width
    return f"{decode(ids[lo:pos])!r} | {decode(ids[pos:hi])!r}"


def diff_message(decode, expected, got, label_expected="vLLM", label_got="Halo") -> str:
    pos = first_diff(expected, got)
    return (f"first difference at position {pos} (lengths {label_expected} {len(expected)}, {label_got} {len(got)}); "
            f"{label_expected}: {context(decode, expected, pos)}; {label_got}: {context(decode, got, pos)}; "
            f"ids {label_expected} {expected[pos:pos + 4]}, {label_got} {got[pos:pos + 4]}")


def allowed_suffix(extra, vllm_ids, decode, eos_ids) -> str | None:
    """A description of `extra` if it is an allowed suffix after C, else None."""
    rest, parts = list(extra), []
    if rest and rest[0] in eos_ids and not (vllm_ids and vllm_ids[-1] in eos_ids):
        parts.append(f"end-of-turn {decode([rest[0]])!r}")
        rest = rest[1:]
    if rest:
        if len(rest) > MAX_WS_SUFFIX or decode(rest).strip():
            return None
        parts.append(f"whitespace {decode(rest)!r}")
    return " + ".join(parts) or "none"


def compare_completion(report, where, vllm_ids, halo_ids, decode, eos_ids) -> bool:
    if halo_ids[:len(vllm_ids)] != list(vllm_ids):
        report.fail("completion", where, diff_message(decode, list(vllm_ids), list(halo_ids)))
        return False
    extra = halo_ids[len(vllm_ids):]
    desc = allowed_suffix(extra, vllm_ids, decode, eos_ids)
    if desc is None:
        report.fail("completion", where, f"Halo trains {len(extra)} ids after the sampled ones, not an allowed "
                                         f"suffix: {decode(extra)!r} {extra[:8]}")
        return False
    report.suffixes[desc] = report.suffixes.get(desc, 0) + 1
    return True


def token_ids(record, prompt_field=PROMPT_FIELD, completion_field=COMPLETION_FIELD):
    p, c = record.get(prompt_field), record.get(completion_field)
    ok = all(isinstance(x, list) and x and all(isinstance(t, int) for t in x) for x in (p, c))
    return (p, c) if ok else None


def check_sft_span(report, where, P, C, input_ids, labels, path, exact=False):
    """(a)-(c) for one SFT row: prompt prefix, the labelled span from the marker (the served prefill) on, trained ids
    = C + allowed suffix; with ``exact`` (a thinking-on base row) exactly C, which must end with an end-of-turn id."""
    if not input_ids:
        report.fail("dropped", where, "Halo drops this row (longer than max_length): it would not train")
        return
    if input_ids[:len(P)] != P:
        report.fail("prompt", where, diff_message(path.decode, P, input_ids[:len(P)]))
    trained = [k for k, lab in enumerate(labels) if lab != IGNORE]
    if not trained:
        report.fail("mask", where, "no position carries a label")
        return
    M = list(path.marker_ids)
    starts = [k for k in range(len(P) - len(M) + 1) if M and P[k:k + len(M)] == M]
    start = starts[-1] if starts else None
    if start is None:
        report.fail("mask", where, f"the marker {path.decode(M)!r} is not in the served prompt: the labelled span "
                                   "cannot start at the served turn's header")
        return
    if trained[0] != start:
        lo, hi = sorted((trained[0], start))
        report.fail("mask", where, f"the loss starts at position {trained[0]}, the marker (the served turn's header) at "
                                   f"{start}; tokens between: {path.decode(input_ids[lo:hi + 1])!r}")
        return
    if trained != list(range(start, start + len(trained))):
        report.fail("mask", where, "the labelled positions are not one contiguous span (a gap shifts the answer's "
                                   "targets off their positions)")
        return
    shifted = [k for k in trained if labels[k] != input_ids[k]]
    if shifted:
        report.fail("mask", where, f"labels differ from the ids at their own positions from position {shifted[0]}: "
                                   "the targets are shifted")
        return
    if [labels[k] for k in trained[:len(P) - start]] != P[start:]:
        report.fail("mask", where, f"the labelled prompt tokens are not the served prefill "
                                   f"{path.decode(P[start:])!r}")
        return
    trained = trained[len(P) - start:]
    if not trained:
        report.fail("mask", where, "no answer label right after the served prompt")
        return
    # The target ids at the labelled positions, not the input ids there: a collator can label the right positions
    # with the wrong targets.
    targets = [labels[k] for k in trained]
    if exact:
        if not C or C[-1] not in path.eos_ids:
            report.fail("completion", where, "the sampled ids do not end with an end-of-turn id: the row would train "
                                             "a stop the model did not sample")
        elif targets != list(C):
            report.fail("completion", where, "the labelled ids are not exactly the sampled ids: "
                        + diff_message(path.decode, list(C), targets))
        return
    compare_completion(report, where, C, targets, path.decode, path.eos_ids)
    if not any(t in path.eos_ids for t in targets):
        report.fail("no_eos", where, "no end-of-turn id is labelled: the model would not learn to end its answer")


def find(ids, sub) -> int | None:
    """The index just past the first occurrence of ``sub`` in ``ids``, or None."""
    for i in range(len(ids) - len(sub) + 1):
        if ids[i:i + len(sub)] == sub:
            return i + len(sub)
    return None


def check_sft_text(report, where, row, P, path, thinking=False, sampled=None, check=None, end_id=None):
    """One SFT row whose assistant text is checked by the round trip: decode(encode(text)) is the text, no end-of-turn
    id inside it, then (a)-(d) with P and C' = encode(text). Thinking on, the row opens with the served prefill's
    "<think>\n" (the tail of P), so C' is the rest: the reasoning, </think> and the answer, what the
    model emits; with ``sampled`` (a base record's vLLM ids) the reasoning through </think> must be those ids; with
    ``end_id`` (a repaired row) the trained ids must be exactly C' and that end-of-turn id, no suffix."""
    msgs = row.get("prompt") or []
    if not msgs or msgs[-1].get("role") != "assistant" or not isinstance(msgs[-1].get("content"), str):
        report.fail("row", where, "the row does not end with an assistant turn holding text")
        return
    text = msgs[-1]["content"]
    if thinking:
        if not text.startswith(train_intake.THINK_OPEN):
            report.fail("row", where, f"a thinking-on row opens with {train_intake.THINK_OPEN!r}, the served prefill")
            return
        text = text[len(train_intake.THINK_OPEN):]
    C = path.encode(text)
    if path.decode(C) != text:
        pos = first_diff(path.decode(C), text)
        report.fail("roundtrip", where, f"the tokenizer does not reproduce the text: first difference at character "
                                        f"{pos}: {text[max(0, pos - 20):pos + 20]!r}")
    inner = [k for k, t in enumerate(C) if t in path.eos_ids]
    if inner:
        report.fail("eos_in_text", where, f"the text holds an end-of-turn token at {inner[:4]}: "
                                          f"{context(path.decode, C, inner[0])}")
    if thinking and sampled is not None:
        ids = list(sampled)
        body = ids[:-1] if ids and ids[-1] in path.eos_ids else ids
        need = "ids" if path.encode(path.decode(body)) == body else "text"
        if check != need:
            report.fail("token_check", where, f"the manifest names check {check!r}; the sampled ids need {need!r} "
                                              "(ids: they are their text's canonical encoding)")
            return
        if need == "text":
            # A non-canonical sampled tokenization: the row must be exactly the text the model wrote, and it trains
            # that text's canonical encoding and the sampled end-of-turn.
            report.checked["sft_rows_by_text"] += 1
            if path.decode(body) != text:
                report.fail("completion", where, "the row's text after the served prefill is not the decoded sampled "
                            "ids: first difference at character "
                            f"{first_diff(path.decode(body), text)}")
                return
            input_ids, labels = path.sft(row)
            check_sft_span(report, where, P, C + ids[len(body):], input_ids, labels, path, exact=True)
            return
        end = find(list(sampled), path.encode("</think>"))
        if end is None or C[:end] != list(sampled[:end]):
            report.fail("reasoning", where, "the reasoning through </think> is not the ids the model emitted: "
                        + (diff_message(path.decode, list(sampled[:end]), C[:end]) if end else "no </think> sampled"))
        # A thinking-on base row is the model's own turn: the trained ids are every id it sampled, answer and
        # end-of-turn included, not only the reasoning.
    input_ids, labels = path.sft(row)
    if end_id is not None:
        check_sft_span(report, where, P, C + [end_id], input_ids, labels, path, exact=True)
        return
    exact = thinking and sampled is not None
    check_sft_span(report, where, P, list(sampled) if exact else C, input_ids, labels, path, exact)


def check_sft(report, rows, row_records, path, fields=(PROMPT_FIELD, COMPLETION_FIELD), origins=None, thinking=False,
              checks=None, systems=None):
    """rows: (index, row); row_records: index -> record; origins: index -> the manifest's "origin" ("base" when
    origins is None, as in a base-only call). A row's answer is the fenced design the builder extracted (thinking
    on: after the reasoning as emitted), not the sampled text, so both origins check it by the round trip; a base
    row's prompt is checked against the prompt ids vLLM recorded, a teacher row's against the served generation
    prompt. ``systems``: index -> the system prompt a base-nebius row's run was sampled with (context distillation;
    its file's settings, pinned by the manifest and checked in file_origin_problem): the record's prompt ids must be
    the render with that system turn, and the row, which never holds it, is checked against the render without."""
    for i, row in rows:
        origin = "base" if origins is None else origins.get(i)
        rec = row_records.get(i)
        if origin == "teacher":
            report.checked["sft_teacher_rows"] += 1
            msgs = row.get("prompt") or []
            check_sft_text(report, f"sft teacher row {i}", row, path.generation_prompt_ids(msgs[:-1]), path,
                           thinking)
            continue
        where = f"sft row {i} ({rec.get('completion_id') if rec else 'no record'})"
        if origin not in ("base", "base-nebius", "repaired"):
            report.fail("origin", where, f"origin {origin!r} is not base, base-nebius, repaired or teacher; the row "
                                         "cannot be routed")
            continue
        nebius = bool(rec) and ("provider" in rec or "served_model" in rec)
        # A Nebius record's ids are its export's own fields, never ones another --prompt-field names.
        ids = (token_ids(rec) if nebius else token_ids(rec, *fields)) if rec else None
        if ids is None:
            report.fail("missing_token_ids", where, "the record has no prompt/completion token ids; cannot check")
            continue
        if origin == "repaired":
            report.checked["sft_repaired_rows"] += 1
            check_repaired_tokens(report, where, row, rec, ids, path, thinking)
            continue
        if origin == "base-nebius":
            # The intake's exact-turn checks, repeated here; the end of turn is this tokenizer's.
            problem = next((why for ok, why in (
                (rec.get("served_model") == train_intake.NEBIUS_MODEL, "served_model"),
                (rec.get("provider") == "nebius", "provider"),
                ((rec.get("rebuild") or {}).get("status") == "exact", "rebuild verdict not exact"),
                (rec.get("emitted_tokenizer_sha256") == train_intake.NEBIUS_TOKENIZER_SHA256, "tokenizer pin"),
                (not rec.get("token_ids_missing") and len(ids[1]) > 0 and ids[1][-1] in path.eos_ids,
                 "sampled ids missing or not ending with the end of turn"),
                (rec.get("emitted_canonical") is True, "emitted_canonical is not true"),
                (path.encode(path.decode(list(ids[1])[:-1])) == list(ids[1])[:-1],
                 "its sampled ids are not their text's canonical encoding")) if not ok), None)
            if problem:
                report.fail("nebius", where, f"not an exact Nebius turn: {problem}")
                continue
            # Nebius was sent prompt ids built off vLLM: they must be the prompt vLLM serves, rendered here.
            turns = (row.get("prompt") or [])[:-1]
            system = (systems or {}).get(i)
            if system is not None and (not isinstance(system, str) or any(m.get("role") == "system" for m in turns)):
                report.fail("system", where, "a system prompt that is not text, or a row that holds a system turn")
                continue
            sampled = [{"role": "system", "content": system}] + turns if system is not None else turns
            served = path.generation_prompt_ids(sampled)
            if list(ids[0]) != list(served):
                report.fail("prompt", where, "the base-nebius record's prompt_token_ids are not the vLLM-rendered "
                                             "prompt" + (" with its run's system prompt" if system is not None else "")
                                             + ": " + diff_message(path.decode, list(served), list(ids[0]),
                                                                   "served", "record"))
                continue
            report.checked["sft_nebius_rows"] += 1
            if system is not None:  # the row trains the prompt without the system turn: check it against that render
                report.checked["sft_nebius_system_stripped"] += 1
                ids = (path.generation_prompt_ids(turns), ids[1])
        report.checked["sft_rows"] += 1
        check_sft_text(report, where, row, ids[0], path, thinking, ids[1], (checks or {}).get(i))


def check_repaired_tokens(report, where, row, rec, ids, path, thinking):
    """A repaired row's tokens. The sampled ids must end with an end-of-turn id (the turn was not cut). Then the
    record's whole sampled completion, decoded, must be its text: emitted_text
    thinking on (the text the fix is derived from), the message content thinking off; for canonical and
    non-canonical ids alike. Then its answer, no longer what the model sampled, is checked by the round trip
    (check_sft_text) after the record's vLLM prompt ids; thinking on, where the sampled ids are their text's
    canonical encoding, the reasoning through </think> must also be the ids the model emitted."""
    P, sampled = ids
    if not sampled or sampled[-1] not in path.eos_ids:
        report.fail("completion", where, "the sampled ids do not end with an end-of-turn id: the source turn was cut")
        return
    body = list(sampled[:-1])
    if "provider" in rec or "served_model" in rec:  # a Nebius record (repaired_problem ties it to a Nebius file)
        served = path.generation_prompt_ids((row.get("prompt") or [])[:-1])
        if list(P) != list(served):
            report.fail("prompt", where, "the repaired row's Nebius record's prompt_token_ids are not the "
                        "vLLM-rendered prompt: " + diff_message(path.decode, list(served), list(P), "served", "record"))
            return
        if not train_intake.NEBIUS_REPAIR_NON_CANONICAL and path.encode(path.decode(body)) != body:
            report.fail("nebius", where, "the Nebius repair source's sampled ids are not its text's canonical "
                                         "encoding (whatever its emitted_canonical says)")
            return
    text = rec.get("emitted_text") if thinking else (rec.get("message") or {}).get("content")
    if path.decode(body) != text:
        report.fail("emitted", where, "the record's sampled ids do not decode to the text the repair is derived from "
                                      f"(first difference at character {first_diff(path.decode(body), text or '')})")
        return
    # The trained completion is exactly the repaired text's ids and the end-of-turn id the model sampled.
    check_sft_text(report, where, row, P, path, thinking, end_id=sampled[-1])
    if not thinking or path.encode(path.decode(body)) != body:
        return
    C = path.encode(row["prompt"][-1]["content"][len(train_intake.THINK_OPEN):])
    end = find(body, path.encode("</think>"))
    if end is None or C[:end] != body[:end]:
        report.fail("reasoning", where, "the repaired row's reasoning through </think> is not the ids the model "
                    "emitted: " + (diff_message(path.decode, body[:end], C[:end]) if end else "no </think> sampled"))


def check_grpo(report, rows, row_records, path, fields=(PROMPT_FIELD, COMPLETION_FIELD)):
    """rows: (index, row); row_records: index -> list of records in the group's completion order."""
    for i, row in rows:
        recs = row_records.get(i) or []
        if len(recs) != len(row["completions"]):
            report.fail("missing_token_ids", f"grpo row {i}", f"{len(recs)} records for {len(row['completions'])} "
                                                               "completions")
            continue
        prompt_ids, completion_ids = path.grpo(row)
        report.checked["grpo_rows"] += 1
        for j, (rec, halo_c) in enumerate(zip(recs, completion_ids)):
            where = f"grpo row {i} completion {j} ({rec.get('completion_id')})"
            ids = token_ids(rec, *fields)
            if ids is None:
                report.fail("missing_token_ids", where, "the record has no prompt/completion token ids")
                continue
            P, C = ids
            report.checked["completions"] += 1
            if prompt_ids != P:
                report.fail("prompt", where, diff_message(path.decode, P, prompt_ids))
            compare_completion(report, where, C, halo_c, path.decode, path.eos_ids)


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def records_by_id(paths, wanted: set) -> tuple[dict, dict]:
    """(records, files): the records whose completion_id is in ``wanted`` and the file each came from, read one line
    at a time (a paid file can hold tens of millions of token ids); SystemExit if any completion_id appears twice
    across the files."""
    out, files, seen = {}, {}, set()
    for p in paths:
        with open(p, "rb") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                if r["completion_id"] in seen:
                    raise SystemExit(f"{p}: completion_id {r['completion_id']} appears twice in the --completions files")
                seen.add(r["completion_id"])
                if r["completion_id"] in wanted:
                    out[r["completion_id"]], files[r["completion_id"]] = r, p
    return out, files


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def config_values(path) -> dict:
    """Top-level keys of a config YAML (enough for this gate: no PyYAML on a laptop): scalars, and lists of scalars
    written as "- item" lines (the dataset). Double-quoted values are read as JSON strings, so
    "<|im_start|>assistant\\n" keeps its newline."""
    out, current = {}, None
    for line in Path(path).read_text().splitlines():
        item = re.match(r"^- ([^#\s]+)", line)
        if item and current is not None:
            out.setdefault(current, []).append(item.group(1))
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):[ \t]*(.*)$", line)
        if not m:
            continue
        key, value = m.groups()
        current = key if not value.split("#")[0].strip() else None
        if value.startswith('"'):
            end = value.index('"', 1)
            while value[end - 1] == "\\":
                end = value.index('"', end + 1)
            out[key] = json.loads(value[:end + 1])
        elif current is None:
            out[key] = value.split("#")[0].strip()
    return out


def config_problems(cfg: dict, model: str, revision: str, rows, cwd) -> list[str]:
    """Why the training config would not train the gated rows on the gated model: another model or revision (or
    none pinned), or a dataset other than exactly the rows file, its path read from ``cwd`` as the trainer reads
    it."""
    problems = []
    if cfg.get("model_name_or_path") != model:
        problems.append(f"model_name_or_path {cfg.get('model_name_or_path')!r} is not the gated {model}")
    if cfg.get("model_revision") != revision:
        problems.append(f"model_revision {cfg.get('model_revision')!r} is not the gated revision {revision}")
    dataset = cfg.get("dataset")
    if not isinstance(dataset, list) or len(dataset) != 1:
        problems.append(f"dataset {dataset!r} is not one file")
    elif (Path(cwd) / dataset[0]).resolve() != (Path(cwd) / rows).resolve():
        problems.append(f"the config trains {(Path(cwd) / dataset[0]).resolve()}, the gate checks "
                        f"{(Path(cwd) / rows).resolve()}")
    return problems


def source_origins(report, summary) -> dict:
    """sha256 of each source file -> its origin, from the manifest's source entries; a source whose two origin fields
    differ or name neither base nor teacher, or one file listed under two origins, fails."""
    out = {}
    for s in summary.get("sources", []):
        run = s.get("run") or {}
        sha, origin = run.get("completions_sha256"), s.get("origin")
        if origin not in ("base", "base-nebius", "teacher") or run.get("origin") != origin:
            report.fail("origin", f"source {sha}", f"origin {origin!r} and run origin {run.get('origin')!r}: a "
                                                   "source is base, base-nebius or teacher, the same in both")
            continue
        if out.get(sha, origin) != origin:
            report.fail("origin", f"source {sha}", "one file is listed as both a base and a teacher source")
        out[sha] = origin
    return out


def file_origin_problem(file, origin, run) -> str | None:
    """Why ``file`` is not a source of ``origin``: its settings sidecar (<file>.settings.json) is missing where the
    manifest recorded one or the source is a teacher's (every teacher file has one), its sha256 is not the manifest's,
    or the origin it states (absent means base) is another."""
    sidecar = Path(str(file) + ".settings.json")
    if not sidecar.is_file():
        if origin in ("teacher", "base-nebius") or run.get("settings_sha256"):
            return f"{sidecar} is missing: the file's settings cannot confirm its origin {origin}"
        return None
    if run.get("settings_sha256") not in (None, sha256_file(sidecar)):
        return f"{sidecar}'s sha256 is not the settings_sha256 the manifest recorded for this source"
    settings = json.loads(sidecar.read_text())
    stated = settings.get("origin", "base")
    if stated != origin:
        return f"{sidecar} states origin {stated!r}, the manifest {origin!r}"
    if origin == "base-nebius" and run.get("settings_sha256") is None:
        return f"{sidecar}: a Nebius source's settings must be pinned by the manifest (settings_sha256)"
    if origin == "base-nebius" and settings.get("prompt_form") != "ids":
        return f"{sidecar}: a Nebius run must have sent prompt ids (prompt_form ids), not {settings.get('prompt_form')!r}"
    recorded = any(k in settings for k in train_intake.SYSTEM_PROMPT_KEYS)
    if recorded or run.get("sampling_system_prompt") is not None:
        problem = train_intake.system_prompt_problem(settings, run.get("sampling_system_prompt"))
        if problem:
            return f"{sidecar}: {problem}"
        if run.get("sampling_system_prompt_sha256") != settings.get("system_prompt_sha256"):
            return f"{sidecar}: the manifest's sampling_system_prompt_sha256 is not the settings' system_prompt_sha256"
    return None


def row_systems(manifest_rows, files) -> dict:
    """Row -> the system prompt its source run was sampled with, from the file's settings sidecar (rows whose run had
    none are absent). check_sources has pinned each sidecar to the manifest (file_origin_problem)."""
    out, cache = {}, {}
    for m in manifest_rows:
        file = files.get(m["completion_id"])
        if file is None:
            continue
        if file not in cache:
            sidecar = Path(str(file) + ".settings.json")
            settings = json.loads(sidecar.read_text()) if sidecar.is_file() else {}
            cache[file] = settings.get("system_prompt") if any(
                k in settings for k in train_intake.SYSTEM_PROMPT_KEYS) else None
        if cache[file] is not None:
            out[m["row"]] = cache[file]
    return out


def packing_problems(cfg: dict) -> list[str]:
    """Why a packed SFT config would not train each row as the gate checks it, unpacked: packing other than bfd (whole
    rows; bfd_split and wrapped cut a row, and a cut turn trains differently) or padding_free on top. Nemotron-H
    isolates the documents of a pack (the collators emit seq_idx, the Mamba conv and scan run each from a zero state,
    attention is isolated), so a bfd pack trains each row's labels as alone; a row over max_length is dropped, which
    the row check reports. Empty for an unpacked config."""
    if str(cfg.get("packing", "false")).lower() != "true":
        return []
    problems = []
    if cfg.get("packing_strategy") != "bfd":
        problems.append(f"packing_strategy {cfg.get('packing_strategy')!r}: only bfd keeps every row whole (set it "
                        "explicitly)")
    if str(cfg.get("padding_free", "false")).lower() == "true":
        problems.append("padding_free with packing: Halo refuses the pair")
    return problems


def repaired_problem(rec, task, taskset, entry, line, row, run, thinking, file=None) -> str | None:
    """Why a repaired row is not its record's own turn with the declaration fix, None if it is. The record is the
    approved base model's at the approved revision as its file's own settings sidecar states them (``file``'s
    <file>.settings.json, its sha256 the manifest's; train_intake.repair_source_problem), it ended its turn on its own
    (finish_reason "stop", as the intake requires), and it passes the
    intake's item checks again (train_intake.check_item: train item, its task_dir, its spec sha256). score.py runs
    afresh on the record's answer (train_intake.record_turn): a compile failure whose whole diagnostic gives the fix
    (train_intake.repaired_answer); that fix's design sha256s and diff are the repair entry's and the row line's;
    the row is the record's turn with only that fix applied (train_intake.repaired_turn); the fixed answer scores a
    fresh full pass with the recorded design sha256, and the entry's outcome is "repaired". No recorded verdict is
    trusted in place of a fresh one."""
    if entry is None:
        return "no repair entry in the manifest for this completion"
    if entry.get("outcome") != "repaired":
        return f"its repair entry says outcome {entry.get('outcome')!r}"
    sidecar = Path(str(file) + ".settings.json") if file else None
    if sidecar is None or not sidecar.is_file():
        return f"no settings sidecar {sidecar} to state the sampled model and revision"
    if sha256_file(sidecar) != run.get("settings_sha256"):
        return f"{sidecar}'s sha256 is not the settings_sha256 the manifest recorded for this source"
    stated = json.loads(sidecar.read_text())
    problem = train_intake.repair_source_problem(stated, rec.get("source"))
    if problem:
        return problem
    if (stated.get("origin") == "base-nebius") != ("provider" in rec or "served_model" in rec):
        return "the record's Nebius fields and its file's settings disagree on where it was sampled"
    if stated.get("origin") == "base-nebius":
        # The end of turn and the canonical encoding are check_repaired_tokens' (from the ids themselves).
        problem = train_intake.nebius_record_problem(
            rec, check_end=False, require_canonical=not train_intake.NEBIUS_REPAIR_NON_CANONICAL)
        if problem:
            return f"not an exact Nebius turn: {problem}"
    if rec.get("finish_reason") != "stop":
        return f"finish_reason {rec.get('finish_reason')!r}: the record did not end its turn on its own"
    try:
        train_intake.check_item(0, rec, taskset, set(train_intake.hand_splits()["heldout"]),
                                train_intake.heldout_families())
    except SystemExit as e:
        return f"the record fails the intake's item checks: {e}"
    turn = train_intake.record_turn(rec, "base", task.module, thinking)
    if turn is None:
        return "the record yields no answer"
    reasoning, _, content, _ = turn
    fresh = score.score(task.dir, content, full_log=True)
    if fresh["status"] != "compile_fail":
        return f"the record's answer scores {fresh['status']} afresh, not a compile failure ({fresh['reason'][:120]})"
    if not isinstance(fresh.get("compile_log"), str):
        return "the fresh compile log is incomplete (cut at the reader's limit): no repair is approved on part of it"
    fixed, problem, facts = train_intake.repaired_answer(content, task.module, fresh["compile_log"])
    if problem:
        return f"the fresh diagnostic gives no repair ({problem}: {facts.get('change_problem', '')})"
    for key in ("design_sha256_before", "design_sha256_after", "diff"):
        if facts[key] != entry.get(key):
            return f"the repair entry's {key} is not the fix derived afresh from the record"
    if (line.get("design_sha256_before"), line.get("design_sha256_after")) != (facts["design_sha256_before"],
                                                                                facts["design_sha256_after"]):
        return "the row line's design sha256s are not the ones derived afresh"
    want = task_messages(task) + [{"role": "assistant", "content": train_intake.repaired_turn(fixed, reasoning)}]
    if row.get("prompt") != want:
        return "the row is not the record's turn with only the declaration fix applied"
    verdict = score.score(task.dir, fixed)
    if verdict["reward"] != 1.0 or verdict["passed"] != verdict["total"] \
            or verdict["design_sha256"] != facts["design_sha256_after"]:
        return (f"the fixed answer scores {verdict['status']} {verdict['passed']}/{verdict['total']} afresh, not a "
                "full pass of the fixed design")
    return None


def check_sources(report, manifest, rows_path, rows, records, files, thinking=False, rows_sha=None):
    """The rows are the builder's: their file has the manifest's rows_sha256, every record behind a row is in a file
    the manifest lists as a source (by sha256), the row's origin is its file's (source_origins, the file's settings,
    a record with token ids is base), and each row's prompt and answer are the ones its source record yields
    (prompts.task_messages of its task; train_intake.record_answer). ``rows_sha`` is the rows' sha256 when they are
    one part of a merged file (merged_parts), else the file's is taken."""
    summary = manifest.get("summary") or {}
    if summary.get("rows_sha256") != (rows_sha if rows_sha is not None else sha256_file(rows_path)):
        report.fail("rows_digest", rows_path, f"the rows file's sha256 is not the manifest's rows_sha256 "
                                              f"{summary.get('rows_sha256')!r}: not the rows this manifest describes")
        return
    try:
        taskset = load_taskset(summary.get("taskset", ""))
    except ValueError as e:
        report.fail("source", rows_path, f"the manifest's task set does not load: {e}")
        return
    if taskset.digest != summary.get("taskset_digest"):
        report.fail("source", rows_path, "the task set's digest is not the one the rows were built from")
        return
    try:
        train_intake.load_train_set(summary["taskset"])
    except SystemExit as e:
        report.fail("taskset", rows_path, f"the rows' task set is not training data: {e}")
        return
    sources = source_origins(report, summary)
    repairs = {e.get("completion_id"): e for e in manifest.get("repairs") or []}
    runs = {(s.get("run") or {}).get("completions_sha256"): s.get("run") or {} for s in summary.get("sources", [])}
    digests, file_problems, used = {}, {}, set()
    for m in manifest["rows"]:
        i, cid = m["row"], m["completion_id"]
        where = f"sft row {i} ({cid})"
        rec = records.get(cid)
        if rec is None:
            report.fail("missing_record", where, "its source record is not in the --completions files")
            continue
        file = files[cid]
        if file not in digests:  # hash each source file once, not once per row
            digests[file] = sha256_file(file)
        if digests[file] not in sources:
            report.fail("source_file", where, f"{file} is not a source the manifest lists (sha256 differs)")
            continue
        origin = sources[digests[file]]
        if m.get("origin") != origin and not (m.get("origin") == "repaired" and origin in train_intake.BASE_ORIGINS):
            report.fail("origin", where, f"origin {m.get('origin')!r}, but its file is the manifest's {origin} source")
            continue
        if file not in file_problems:
            file_problems[file] = file_origin_problem(file, origin, runs[digests[file]])
        if file_problems[file]:
            report.fail("origin", where, file_problems[file])
        nebius_marks = [k for k in ("provider", "served_model", "rebuild", "id_sources") if k in rec]
        if origin in train_intake.BASE_ORIGINS and bool(nebius_marks) != (origin == "base-nebius"):
            report.fail("origin", where, f"the record's Nebius fields and its {origin} file disagree on where it was "
                                         "sampled")
            continue
        # The record's model is its file's (a Nebius name never under vLLM, a Kimi answer never as gpt-oss), and the
        # manifest row names that same source: verify_row_passes reads the teacher's model from the row.
        sidecar = Path(str(file) + ".settings.json")
        model = json.loads(sidecar.read_text()).get("model") if sidecar.is_file() else None
        # A merged part (the v5 build) takes base rows only from the approved Lightning, pinned as repairs are.
        if rows_sha is not None and origin in train_intake.BASE_ORIGINS and sidecar.is_file() and (
                problem := train_intake.repair_source_problem(json.loads(sidecar.read_text()), rec.get("source"))):
            report.fail("origin", where, f"a base row must be the approved Lightning's own answer: {problem}")
            continue
        if (origin in train_intake.BASE_ORIGINS or origin == "teacher") and (
                rec.get("source") != f"model:{model}" or m.get("source") != rec.get("source")):
            report.fail("origin", where, f"the record's source {rec.get('source')!r}, the row's {m.get('source')!r} "
                                         f"and its file's model {model!r} disagree")
            continue
        if cid in used:
            report.fail("duplicate", where, f"completion {cid} gives more than one row")
            continue
        used.add(cid)
        held = [k for k in train_intake.TEACHER_REFUSED_FIELDS if k in rec]
        if origin not in train_intake.BASE_ORIGINS and held:
            report.fail("origin", where, f"the record carries token ids {held}, which only base samples hold, but "
                                         f"the row is routed {origin}")
        task = taskset.get(rec.get("task"))
        if m.get("origin") == "repaired":  # a base record's answer with the declaration fix
            problem = "its task is not in the task set" if task is None else repaired_problem(
                rec, task, taskset, repairs.get(cid), m, rows[i], runs[digests[file]], thinking, file)
            if problem:
                report.fail("repair", where, problem)
            continue
        want = None if task is None else task_messages(task) + [
            {"role": "assistant", "content": train_intake.record_answer(rec, origin, task.module, thinking)}]
        if rows[i].get("prompt") != want:
            report.fail("source", where, "the row's prompt or answer is not what its source record yields")


def summary_lines(report) -> list[str]:
    lines = [f"checked: {report.checked['sft_rows']} base SFT rows against vLLM ids "
             f"({report.checked['sft_rows_by_text']} of them by the decoded text: a non-canonical sampled "
             "tokenization trains its text's canonical encoding), "
             f"{report.checked['sft_teacher_rows']} teacher SFT rows by render / re-tokenize round trip, "
             f"{report.checked['sft_repaired_rows']} repaired SFT rows by round trip after their vLLM prompt ids, "
             f"{report.checked['sft_nebius_rows']} of the base rows from Nebius (prompt checked against the render), "
             f"{report.checked['sft_nebius_system_stripped']} of those sampled with a system prompt the row does not "
             "carry, "
             f"{report.checked['grpo_rows']} GRPO rows ({report.checked['completions']} completions)",
             "allowed suffixes seen: " + (json.dumps(report.suffixes) if report.suffixes else "none")]
    kinds = {}
    for f in report.failures:
        kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
    if report.failures:
        lines.append(f"FAILED: {len(report.failures)} mismatches {json.dumps(kinds)}")
        seen = set()
        for f in report.failures:
            if f["kind"] in seen:
                continue
            seen.add(f["kind"])
            lines.append(f"  first {f['kind']}: {f['where']}: {f['message']}")
    else:
        lines.append("PASSED: base rows train exactly the tokens vLLM sampled; teacher rows train exactly their text, "
                     "from the first answer token")
    return lines


def merged_parts(report, manifest, rows_path, n_rows) -> list | None:
    """The parts of a merged SFT manifest (merge_sft_parts.py), each (part manifest, first row, end row, rows sha256
    of its slice, its isolation report): the merged file's sha256 is the summary's, the parts tile the rows in order,
    each as many rows as its manifest lists, each task set once, and each slice is hashed from the file's own bytes.
    [(manifest, 0, n_rows, None, None)] for a builder's manifest; None (failures reported) when the merge does not
    hold."""
    if "parts" not in manifest:
        return [(manifest, 0, n_rows, None, None)]
    summary = manifest.get("summary") or {}
    if summary.get("rows_sha256") != sha256_file(rows_path):
        report.fail("rows_digest", rows_path, "the merged rows file's sha256 is not the merged manifest's")
        return None
    lines = Path(rows_path).read_bytes().splitlines(keepends=True)
    out, at, seen, seen_tasks = [], 0, set(), set()
    for k, (entry, part) in enumerate(zip(summary.get("parts") or [], manifest["parts"])):
        first, last = entry.get("rows_from"), entry.get("rows_to")
        name = (part.get("summary") or {}).get("taskset")
        if first != at or not isinstance(last, int) or last - first != len(part.get("rows") or []) \
                or entry.get("taskset") != name or name in seen:
            report.fail("parts", rows_path, f"part {k} does not continue the rows at {at}, or repeats or misnames "
                                            "its task set")
            return None
        seen.add(name)
        slice_sha = hashlib.sha256(b"".join(lines[first:last])).hexdigest()
        psummary = part.get("summary") or {}
        canonical = hashlib.sha256(json.dumps(part, sort_keys=True, separators=(",", ":"),
                                              ensure_ascii=False).encode()).hexdigest()
        if entry.get("rows_sha256") != slice_sha or psummary.get("rows_sha256") != slice_sha \
                or entry.get("manifest_sha256") != canonical \
                or entry.get("taskset_digest") != psummary.get("taskset_digest"):
            report.fail("parts", rows_path, f"part {k}: its slice, embedded manifest or task-set digest is not the one "
                                            "the merge recorded")
            return None
        tasks = {r.get("task") for r in part.get("rows") or []}
        if tasks & seen_tasks:
            report.fail("parts", rows_path, f"part {k} shares questions with an earlier part")
            return None
        seen_tasks |= tasks
        out.append((part, first, last, slice_sha, entry.get("isolation_report")))
        at = last
    if at != n_rows or len(summary.get("parts") or []) != len(manifest["parts"]):
        report.fail("parts", rows_path, f"the parts cover {at} of {n_rows} rows")
        return None
    return out


def check_part_isolation(report, taskset_name, report_path):
    """A merged part's task set must verify against its own isolation report (isolation.verify_report). A relative
    report path is the one merge_sft_parts recorded, relative to this folder, so the gate reads the same file from any
    working directory (the training container runs it from the Halo root)."""
    recorded = report_path
    try:
        report_path = str(resolve_recorded(report_path))
        isolation.verify_report(report_path, load_taskset(taskset_name))
    except (isolation.IsolationError, ValueError, OSError, TypeError) as e:
        report.fail("isolation", taskset_name, f"{recorded}: {e}")
        return
    problem = isolation.held_roster_problem(report_path)  # a pool's registry must hold main's held sets unchanged
    if problem:
        report.fail("isolation", taskset_name, problem)


def run(args, path) -> Report:
    """check_render_tokens.py passes Halo's path; tests/test_py a fake one."""
    fields = (args.prompt_field, args.completion_field)
    report = Report()
    if not (args.sft_rows or args.grpo_rows):
        raise SystemExit("give --sft-rows and/or --grpo-rows")
    sft = grpo = None
    if args.sft_rows:
        rows = read_jsonl(args.sft_rows)
        manifest = json.loads(Path(args.sft_manifest).read_text())
        parts = merged_parts(report, manifest, args.sft_rows, len(rows))
        if parts is None:
            return report
        # Row lines with the merged file's row numbers (a builder's manifest: its own).
        manifest_rows = [{**m, "row": m["row"] + first} for part, first, *_ in parts for m in part["rows"]]
        origins = {m["row"]: m.get("origin") for m in manifest_rows}
        sft = rows, manifest_rows, origins, range(len(rows)), manifest
    if args.grpo_rows:
        rows = read_jsonl(args.grpo_rows)
        manifest_rows = json.loads(Path(args.grpo_manifest).read_text())["rows"]
        grpo = rows, manifest_rows, range(len(rows))
    wanted = set()  # only the records of the rows checked are kept from the completions files
    if sft:
        chosen = set(sft[3])
        wanted |= {m["completion_id"] for m in sft[1] if m["row"] in chosen}
    if grpo:
        chosen = set(grpo[2])
        wanted |= {c for m in grpo[1] if m["row"] in chosen for c in m["completion_ids"]}
    records, files = records_by_id(args.completions or [], wanted)
    if sft:
        rows, manifest_rows, origins, idx, manifest = sft
        thinking = bool((manifest.get("summary") or {}).get("thinking"))
        if bool(path.thinking) != thinking:
            report.fail("thinking", args.sft_rows, f"the rows were built thinking {'on' if thinking else 'off'}, the "
                                                   f"gate renders prompts thinking {'on' if path.thinking else 'off'}"
                                                   " (--chat-template-kwargs)")
        for part, first, last, rows_sha, isolation_report in parts:
            check_sources(report, part, args.sft_rows, rows[first:last], records, files, thinking, rows_sha)
            if rows_sha is not None:  # a merged part: its task set against its own isolation report
                check_part_isolation(report, (part.get("summary") or {}).get("taskset"), isolation_report)
        by_row = {m["row"]: records.get(m["completion_id"]) for m in manifest_rows}
        checks = {m["row"]: m.get("token_check") for m in manifest_rows}
        check_sft(report, [(i, rows[i]) for i in idx], by_row, path, fields, origins, thinking, checks,
                  row_systems(manifest_rows, files))
        if not (report.checked["sft_rows"] or report.checked["sft_teacher_rows"]
                or report.checked["sft_repaired_rows"]) and not report.failures:
            report.fail("empty", args.sft_rows, "no SFT row checked")
    if grpo:
        rows, manifest_rows, idx = grpo
        by_row = {m["row"]: [records.get(c) or {"completion_id": c} for c in m["completion_ids"]]
                  for m in manifest_rows}
        check_grpo(report, [(i, rows[i]) for i in idx], by_row, path, fields)
        if not report.checked["grpo_rows"] and not report.failures:
            report.fail("empty", args.grpo_rows, "no GRPO row checked")
    return report


def parser(description, model, revision, sft_config, grpo_config):
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--completions", action="append", default=[],
                    help="sampled records with token ids (repeat for the base and the SFT-model samples); teacher rows "
                         "need none")
    ap.add_argument("--sft-rows")
    ap.add_argument("--sft-manifest")
    ap.add_argument("--grpo-rows")
    ap.add_argument("--grpo-manifest")
    ap.add_argument("--sft-config", default=str(sft_config))
    ap.add_argument("--grpo-config", default=str(grpo_config))
    ap.add_argument("--model", default=model)
    ap.add_argument("--revision", default=revision)
    ap.add_argument("--prompt-field", default=PROMPT_FIELD)
    ap.add_argument("--completion-field", default=COMPLETION_FIELD)
    ap.add_argument("--chat-template-kwargs", default='{"enable_thinking": false}',
                    help="JSON the server renders prompts with (the sampler's chat_template_kwargs); teacher rows' "
                         "prompts are rendered with it")
    ap.add_argument("--report", help="write every failure as JSON here")
    return ap
