"""Lightning training answers from Nebius Token Factory whose turns rebuild exactly into what Lightning emits.

    VERILOG_DIR=<competition/verilog checkout> <python with tokenizers> nebius_lightning.py --tasks <train items folder>
        --env-file <.env> --tokenizer <tokenizer.json at a9904d24> --out <dir> --n 4 --seed <run seed> --cap-usd 5
        [--task-ids <json with a "tasks" list>] [--shard i/k] [--estimate-only] [--system-file <lesson.txt>]

--system-file (context distillation, owner 8 Dec): the prompt carries that text as its system turn (the template's
"<|im_start|>system\n" + text + "<|im_end|>\n", in place of the empty one), and the settings record the text, its
sha256 and train_intake.SYSTEM_PROMPT_USE. build_sft_rows.py refuses such a run unless it is given the same text
(--sampling-system-file) and writes rows without it; render_gate.py checks the sampled prompt ids against the render
with the system turn and the row against the render without.

Why the raw endpoint: Nebius's chat endpoint returns reasoning and content in two fields, and reasoning + "</think>" +
content is not the emitted text (whitespace around </think> is lost). So this sampler builds the prompt itself, as
vLLM serves Lightning with thinking on, and asks POST /v1/completions, which takes a prompt and returns the generated
text untouched. The prompt is the chat template applied locally (system turn empty, one user turn, then the thinking
prefill "<|im_start|>assistant\\n<think>\\n"), tokenized with the pinned tokenizer (sha256 TOKENIZER_SHA256) and sent
as that list of token ids (--prompt-form ids), so the model reads exactly the ids vLLM read in step F. vLLM request
extras (VLLM_EXTRAS, off with --plain) ask for the sampled token ids (return_token_ids, and logprobs as "token_id:N"),
special tokens kept in the text, and a stop on both end-of-turn ids.

Every answer is rebuilt (rebuild()) into one status: "exact" (a training candidate, the only status exported),
"truncated" (ended at max_tokens), "no_ids" (Nebius returned no sampled ids: kept as probe evidence with the verdict
the text alone would get, never exported, since text alone can hide a skipped special token) or "dropped" with one
reason (DROP_REASONS); all counted in summary.json. Exact means: finish_reason stop and a stop_reason that is none or
<|im_end|>; the response names no other model; Nebius counted exactly our prompt ids; no special-token text in the
turn; the text round-trips through the tokenizer; every id source is well formed (ints inside the vocabulary) and
agrees; the ids end with <|im_end|> (id 11: a turn closed by </s> is not the training turn), hold no other
end-of-turn id, decode exactly to the text and equal the billed completion_tokens; one "</think>", no "<think>",
non-empty reasoning; the rendered training turn (prompt, text, <|im_end|>) tokenizes as the prompt ids, the text's ids
and 11; the answer has no trailing whitespace and exactly one ``` fence. token_check is "ids" when the sampled ids are
the text's canonical encoding, else "text".

Billing and what is written: every body passes vet() before anything of it is stored. Only a validated payload is
kept (the text, finish and stop reason, model, integer prompt and completion counts, the agreed sampled ids); the raw
body and the usage object never are. A body that cannot be verified (no integer counts, malformed ids from any source,
no text, the key in any form including ids that decode to it, a count that contradicts another count or our prompt,
another model named, or an unbounded answer) keeps only its integer counts and the reason, is charged its worst case
(or its usage, if more), and is a billing stop. The six-characters-per-token bound applies only without sampled ids.

Output (origin "base-nebius", not the vLLM base origin: the weights Nebius serves, and their quantization, are not the
pinned BF16 revision we can check): <out>/lightning.jsonl holds every paid answer in the base record schema
(prompt_token_ids, emitted_text, message reasoning + content, request_seed from eval.answers.request_seed, "rebuild");
completion_token_ids and emitted_canonical only where the ids passed, else token_ids_missing. <out>/accepted.jsonl
holds the exact ones only, with its .settings.json. train_intake.load refuses origin "base-nebius" until the builder
is taught it. Safety is nebius_bakeoff.py's: worst-case reservation per request in flight against a finite --cap-usd,
the ledger with intents and settlements, resume without re-buying outstanding or possibly billed slots (and no run
while the ledger records an answer the answers file lacks), billing stops, bounded concurrency, the scrubbed key,
training sets only (isolation report or an owner waiver). Run seeds 1234, 2234 and 3234 (evaluation seeds) are refused.
"""

import argparse
import dataclasses
import hashlib
import json
import math
import os
import re
import sys
import threading
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bakeoff  # noqa: E402
from bakeoff import (SETTINGS_UNCOMPARED, VERILOG, BillingStop, Budget, NotReceived, close_model_files,  # noqa: E402
                     holds_key,
                     latest_notes, ledger_spend, load_training_set, open_model_files, planned_jobs, post, read_key,
                     read_ledger, run_main, scan_for_key, scrub, send_all, summarise, verified_messages,
                     verify_no_unknown_cost, worst_case_usd, write_sidecar)
from nebius_bakeoff import BASE_URL, MAX_CHARS_PER_TOKEN, official_prices  # noqa: E402
from eval import answers, paid_requests  # noqa: E402
from prompts import PROMPT_VERSION, task_messages  # noqa: E402
from train_intake import SYSTEM_PROMPT_USE, THINK_OPEN, system_prompt_sha256  # noqa: E402

MODEL = "nvidia/Nemotron-3_5-Lightning"  # Nebius's id
HUB_MODEL = "nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16"
HUB_REVISION = "a9904d24bcc1d289a1950fa9d2b978c47cf903b9"
TOKENIZER_SHA256 = "623c34567aebb18582765289fbe23d901c62704d6518d71866e0e58db892b5b7"  # = step F's
ORIGIN = "base-nebius"
EVAL_SEEDS = frozenset({1234, 2234, 3234})
TEMPERATURE, TOP_P, MAX_TOKENS = 1.0, 0.95, 32768
CONCURRENCY = 64  # opt-in ceiling; Nebius returned HTTP 529 at 48 on 6 Dec, so runs use 24 or less
IM_END = 11  # <|im_end|>: the token Lightning's template closes a training turn with
END_OF_TURN_IDS = frozenset({2, IM_END})  # generation_config eos_token_id at a9904d24: </s>, <|im_end|>
# Lightning's chat template at a9904d24 for one user turn, generation prompt, thinking on (checked against the jinja
# template and against step F's 600 vLLM prompt_token_ids: identical).
PROMPT_HEAD = "<|im_start|>system\n<|im_end|>\n<|im_start|>user\n"
PROMPT_TAIL = "<|im_end|>\n<|im_start|>assistant\n" + THINK_OPEN
VLLM_EXTRAS = {"skip_special_tokens": False, "return_token_ids": True, "logprobs": 0,
               "return_tokens_as_token_ids": True, "stop_token_ids": sorted(END_OF_TURN_IDS)}
TOKEN_ID = re.compile(r"token_id:(\d{1,9})\Z")  # bounded: no huge int() from a response
DROP_REASONS = (
    "finish_reason", "stop_reason", "model_differs", "prompt_token_count_differs", "prompt_ids_differ",
    "special_token_in_text", "roundtrip", "malformed_ids", "token_id_sources_disagree", "no_end_of_turn_id",
    "end_of_turn_not_im_end", "end_of_turn_inside", "ids_do_not_decode_to_text", "token_count_differs",
    "think_open_in_text", "think_close_count", "reasoning_empty", "rendered_turn_differs",
    "answer_trailing_whitespace", "answer_not_one_fence", "billing_stop", "key_echo", "no_integer_counts",
    "missing_text", "contradiction", "unbounded")


class LightningTokenizer:
    """The pinned tokenizer.json (sha256 TOKENIZER_SHA256) through the tokenizers package: encode without added
    specials, decode keeping special tokens (as annotate_emitted.py decodes step F)."""

    def __init__(self, path: Path):
        data = Path(path).read_bytes()
        if hashlib.sha256(data).hexdigest() != TOKENIZER_SHA256:
            raise SystemExit(f"{path} is not the pinned Lightning tokenizer (sha256 {TOKENIZER_SHA256})")
        from tokenizers import Tokenizer  # noqa: PLC0415 - only the real run needs it; tests use a fake
        self.tokenizer = Tokenizer.from_str(data.decode())
        spec = json.loads(data)
        self.special_strings = tuple(t["content"] for t in spec["added_tokens"] if t.get("special"))
        self.vocab_size = self.tokenizer.get_vocab_size(with_added_tokens=True)
        if (self.tokenizer.token_to_id("</s>"), self.tokenizer.token_to_id("<|im_end|>")) != (2, IM_END):
            raise SystemExit(f"{path}: end-of-turn ids differ from {sorted(END_OF_TURN_IDS)}")

    def encode(self, text: str) -> list[int]:
        return self.tokenizer.encode(text, add_special_tokens=False).ids

    def decode(self, ids) -> str:
        return self.tokenizer.decode(list(ids), skip_special_tokens=False)


def prompt_text(messages: list[dict], tokenizer, system: str = "") -> str:
    """The served prompt of one user turn, thinking on, with ``system`` as the system turn's text (empty: the
    template's empty system turn); SystemExit for any other shape, or a user turn or system text holding a special
    token's text (the template would pass it through and the tokenizer read it as that token)."""
    if len(messages) != 1 or messages[0].get("role") != "user" or not isinstance(messages[0].get("content"), str):
        raise SystemExit("the prompt must be exactly one user turn with string content")
    content = messages[0]["content"]
    if any(s in content for s in tokenizer.special_strings):
        raise SystemExit("the user turn holds a special token's text")
    if not isinstance(system, str) or any(s in system for s in tokenizer.special_strings):
        raise SystemExit("the system prompt must be text without a special token's text")
    head = PROMPT_HEAD if not system else "<|im_start|>system\n" + system + "<|im_end|>\n<|im_start|>user\n"
    return head + content + PROMPT_TAIL


def read_system_file(path: Path | None) -> str:
    """The --system-file text, its bytes decoded exactly (no newline translation); "" without one. Refused: not UTF-8,
    or blank (give no --system-file instead)."""
    if path is None:
        return ""
    try:
        text = Path(path).read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise SystemExit(f"--system-file {path}: cannot be read as UTF-8 ({type(error).__name__})") from None
    if not text.strip():
        raise SystemExit(f"--system-file {path} is blank; leave the flag off for the empty system turn")
    return text


# Set at the first request that ran past its wall-clock timeout: its sender thread may still hold a connection, so
# this process sends nothing more (each later job fails as not sent, never billed, and a fresh run resends it).
wall_clock_timed_out = threading.Event()


def post_within(url: str, key: str, payload: dict, timeout: float, poll: float = 5.0) -> bytes:
    """bakeoff.post, also bounded by ``timeout`` seconds of wall-clock time from the send. The socket timeout counts
    only time awake (a Mac that slept left requests hung on dead connections, 7 Dec); the wall clock counts the sleep
    too. Past it the request fails as any lost request does: booked at its worst case, never resent. The abandoned
    thread's late answer, if any, is dropped, and so is one that finished past the timeout before it was looked at.
    After a timeout, every later call raises NotReceived without sending (wall_clock_timed_out)."""
    if wall_clock_timed_out.is_set():
        raise NotReceived("not sent: an earlier request ran past its wall-clock timeout in this process")
    result = {}

    def send():
        try:
            result["body"] = post(url, key, payload, timeout)
        except BaseException as error:  # noqa: BLE001 - handed to the caller as it was raised
            result["error"] = error
        result["finished"] = time.time()

    sender = threading.Thread(target=send, daemon=True)
    started = time.time()
    sender.start()
    while sender.is_alive() and time.time() - started <= timeout:
        sender.join(poll)
    if sender.is_alive() or result["finished"] - started > timeout:
        wall_clock_timed_out.set()
        raise RuntimeError(f"no answer within {timeout:.0f} s of wall-clock time")
    if "error" in result:
        raise result["error"]
    return result["body"]


def post_status_only(url: str, key: str, payload: dict, timeout: float) -> bytes:
    """bakeoff.post, with every failure message cut to the HTTP status or the error's type: no response body (which
    could carry the key, or ids that decode to it) reaches a log, verdict or ledger."""
    try:
        return post_within(url, key, payload, timeout)
    except RuntimeError as error:  # NotReceived (a refusal status) is a RuntimeError and stays one
        match = re.match(r"HTTP (\d{3})\b", str(error))
        reason = f"HTTP {match.group(1)}" if match else str(error).split(":", 1)[0][:60]
        raise (NotReceived if isinstance(error, NotReceived) else RuntimeError)(reason) from None


def strict_ids(value, vocab_size: int) -> list[int] | None:
    """``value`` if it is a list of ints (bool and float refused) inside the vocabulary, else None."""
    if isinstance(value, list) and all(type(i) is int and 0 <= i < vocab_size for i in value):
        return value
    return None


def returned_ids(choice: dict, vocab_size: int) -> tuple[dict[str, list[int]], bool]:
    """(sampled ids by source, malformed). Sources: "token_ids" (vLLM return_token_ids) and "logprobs" (tokens all
    "token_id:N", vLLM return_tokens_as_token_ids). Malformed: any id source present in another shape: a token_ids
    field that is not a list of ints inside the vocabulary, a logprobs field that is neither null nor an object,
    logprobs tokens that are not a list of strings, or tokens of which any starts with "token_id:" unless all are
    exactly "token_id:<id inside the vocabulary>". Logprobs tokens with no "token_id:" form at all (the server ignored
    return_tokens_as_token_ids) are no source."""
    found, malformed = {}, False
    if "token_ids" in choice:
        ids = strict_ids(choice["token_ids"], vocab_size)
        if ids is None:
            malformed = True
        else:
            found["token_ids"] = ids
    logprobs = choice.get("logprobs")
    if logprobs is not None and not isinstance(logprobs, dict):
        return found, True
    if isinstance(logprobs, dict) and "tokens" in logprobs and logprobs["tokens"] is not None:
        tokens = logprobs["tokens"]
        if not isinstance(tokens, list) or not all(isinstance(t, str) for t in tokens):
            return found, True
        if any(t.startswith("token_id:") for t in tokens):
            matches = [TOKEN_ID.match(t) for t in tokens]
            ids = strict_ids([int(m.group(1)) for m in matches], vocab_size) if all(matches) else None
            if ids is None:
                malformed = True
            else:
                found["logprobs"] = ids
    return found, malformed


def vet(raw: str, prompt_ids: list[int], tokenizer) -> dict:
    """What may be written of one response body: {"usage": {"prompt_tokens", "completion_tokens"} (ints or None),
    "rejected": reason or None, "detail", "finish_reason", "completion"}. "completion" is the validated payload (text,
    finish and stop reason, model, scalar usage, the agreed sampled ids) and is None when rejected; nothing else of
    the body is ever kept. Rejected: "unusable_body" (no completion choice), "no_integer_counts", "key_echo" (the key
    in the body or in ids that decode to it), "malformed_ids", "missing_text", "contradiction" (id sources that
    disagree, returned prompt ids other than ours, a usage count other than what the ids or our prompt show, a
    total_tokens other than prompt + completion, reasoning tokens past completion tokens, another model named), and
    "unbounded" (completion_tokens past max_tokens or, without sampled ids, text past MAX_CHARS_PER_TOKEN)."""
    tainted = "<redacted>" in raw or holds_key(raw)  # post() replaces the key's bytes with "<redacted>"
    try:
        completion = json.loads(raw)
    except ValueError:
        completion = None
    usage = completion.get("usage") if isinstance(completion, dict) and isinstance(completion.get("usage"), dict) \
        else {}
    # Scalar counts are kept whatever else is wrong, so an unusable answer is still charged what it reports.
    counts = {k: usage.get(k) if type(usage.get(k)) is int and usage.get(k) >= 0 else None
              for k in ("prompt_tokens", "completion_tokens")}
    try:
        choice = completion["choices"][0]
        if not isinstance(choice, dict):
            raise TypeError
    except (KeyError, IndexError, TypeError):
        return {"usage": counts, "rejected": "key_echo" if tainted else "unusable_body", "detail": None,
                "completion": None, "finish_reason": None}
    finish = choice.get("finish_reason")
    out = {"usage": counts, "rejected": None, "detail": None, "completion": None,
           "finish_reason": finish if finish in ("stop", "length", "content_filter", "abort", None) else "other"}

    def reject(reason, detail=None):
        return {**out, "rejected": reason, "detail": detail}

    if None in counts.values():
        return reject("no_integer_counts")
    prompt, generated = counts["prompt_tokens"], counts["completion_tokens"]
    sources, malformed = returned_ids(choice, tokenizer.vocab_size)
    returned_prompt = choice.get("prompt_token_ids")
    checked_prompt = strict_ids(returned_prompt, tokenizer.vocab_size) if returned_prompt is not None else None
    malformed = malformed or (returned_prompt is not None and checked_prompt is None)
    text = choice.get("text")
    if tainted or any(holds_key(tokenizer.decode(ids)) for ids in [*sources.values(), checked_prompt or []]) \
            or (isinstance(text, str) and (holds_key(text) or holds_key_ids(text, tokenizer))):
        return reject("key_echo")
    if malformed:
        return reject("malformed_ids")
    if not isinstance(text, str):
        return reject("missing_text")
    details = usage.get("completion_tokens_details")
    reasoning = details.get("reasoning_tokens") if isinstance(details, dict) else None
    total = usage.get("total_tokens")
    ids = next(iter(sources.values()), None)
    model = completion.get("model")
    body = ids[:-1] if ids and ids[-1] in END_OF_TURN_IDS else ids
    # Diagnostics are fixed strings: no value from the response is ever written into one.
    contradictions = [why for bad, why in (
        (len({tuple(v) for v in sources.values()}) > 1, "id sources disagree"),
        (checked_prompt is not None and checked_prompt != prompt_ids, "returned prompt ids differ from ours"),
        (prompt != len(prompt_ids), "prompt_tokens differ from our prompt"),
        (ids is not None and generated != len(ids), "completion_tokens differ from the returned ids"),
        (generated == 0 and text != "", "text returned with zero completion_tokens"),
        (ids is not None and tokenizer.decode(body) != text, "the returned ids do not decode to the returned text"),
        (total is not None and (type(total) is not int or total != prompt + generated),
         "total_tokens is not prompt_tokens + completion_tokens"),
        (reasoning is not None and (type(reasoning) is not int or not 0 <= reasoning <= generated),
         "reasoning_tokens is not an int within completion_tokens"),
        (model is not None and model != MODEL, "another model named")) if bad]
    if contradictions:
        return reject("contradiction", "; ".join(contradictions))
    if generated > MAX_TOKENS or (ids is None and len(text) > MAX_CHARS_PER_TOKEN * max(generated, 1)):
        return reject("unbounded", "completion_tokens past max_tokens, or text past the characters bound")
    stop_reason = choice.get("stop_reason")
    out["completion"] = {"text": text, "finish_reason": out["finish_reason"],
                         "stop_reason": stop_reason if stop_reason is None or type(stop_reason) is int
                         else "non-integer", "model": model, "usage": counts, "ids": ids,
                         "id_sources": sorted(sources)}
    return out


def holds_key_ids(text: str, tokenizer) -> bool:
    """Whether a run of numbers in ``text`` (any separators: spaces, commas, brackets, quotes, semicolons, and the
    provider's "token_id:N" labels) decodes, as token ids, to text that holds a key, whatever context the key was
    tokenized in."""
    labelled = [int(n) for n in re.findall(r"token_id:\s*(\d{1,9})", text)]  # in order, whatever lies between
    labelled = [i for i in labelled if i < tokenizer.vocab_size]
    if len(labelled) > 1 and holds_key(tokenizer.decode(labelled)):
        return True
    text = re.sub(r"token_id:", " ", text)  # the provider's labelled logprob form spells the same ids
    for run in re.finditer(r"\d{1,9}(?:[\s,;\[\](){}'\"]+\d{1,9})+", text):
        ids = [int(n) for n in re.findall(r"\d{1,9}", run.group())]
        ids = [i for i in ids if i < tokenizer.vocab_size]
        if len(ids) > 1 and holds_key(tokenizer.decode(ids)):
            return True
    return False


def shape_problem(text: str, prompt: str, prompt_ids: list[int], canonical_ids: list[int], tokenizer) -> str | None:
    """Why a finished turn is not one training turn: think tags, empty reasoning, a rendered turn that tokenizes
    otherwise than prompt ids + the text's ids + <|im_end|>, trailing whitespace, not one fence. None if it is."""
    if "<think>" in text:
        return "think_open_in_text"
    if text.count("</think>") != 1:
        return "think_close_count"
    reasoning, answer = text.split("</think>")
    if not reasoning.strip():
        return "reasoning_empty"
    if tokenizer.encode(prompt + text + "<|im_end|>") != prompt_ids + canonical_ids + [IM_END]:
        return "rendered_turn_differs"
    if answer != answer.rstrip():
        return "answer_trailing_whitespace"
    if answer.count("```") != 2:
        return "answer_not_one_fence"
    return None


def rebuild(text, finish_reason, usage: dict, prompt_ids: list[int], prompt: str, choice: dict, tokenizer,
            served_model=None) -> dict:
    """The emitted turn's verdict: {"status": "exact" | "truncated" | "no_ids" | "dropped", "reason", "token_check",
    "completion_token_ids" (verified sampled ids or None), "canonical"}; a "no_ids" verdict also carries
    "text_verdict", what the text alone would get. Never raises on a malformed answer."""
    out = {"status": "dropped", "reason": None, "token_check": None, "completion_token_ids": None, "canonical": None}

    def drop(reason):
        assert reason in DROP_REASONS, reason
        return {**out, "reason": reason}

    if finish_reason not in ("stop", "length") or not isinstance(text, str):
        return drop("finish_reason")
    stop = finish_reason == "stop"
    stop_reason = choice.get("stop_reason")
    if stop_reason is not None and not (type(stop_reason) is int and stop_reason == IM_END):
        return drop("stop_reason")
    if served_model is not None and served_model != MODEL:
        return drop("model_differs")
    if usage.get("prompt_tokens") != len(prompt_ids):
        return drop("prompt_token_count_differs")
    sent_back = choice.get("prompt_token_ids")
    if sent_back is not None and strict_ids(sent_back, tokenizer.vocab_size) is None:
        return drop("malformed_ids")
    if sent_back is not None and sent_back != prompt_ids:
        return drop("prompt_ids_differ")
    if any(s in text for s in tokenizer.special_strings):
        return drop("special_token_in_text")
    canonical_ids = tokenizer.encode(text)
    if tokenizer.decode(canonical_ids) != text:
        return drop("roundtrip")
    sources, malformed = returned_ids(choice, tokenizer.vocab_size)
    if malformed:
        return drop("malformed_ids")
    if len({tuple(v) for v in sources.values()}) > 1:
        return drop("token_id_sources_disagree")
    ids = next(iter(sources.values()), None)
    if ids is None:
        if usage.get("completion_tokens") != len(canonical_ids) + stop:
            text_verdict = "token_count_differs"
        elif not stop:
            text_verdict = "truncated"
        else:
            text_verdict = shape_problem(text, prompt, prompt_ids, canonical_ids, tokenizer) or "would_pass"
        return {**out, "status": "no_ids", "text_verdict": text_verdict}
    if stop:
        if not ids or ids[-1] not in END_OF_TURN_IDS:
            return drop("no_end_of_turn_id")
        if ids[-1] != IM_END:
            return drop("end_of_turn_not_im_end")
    body = ids[:-1] if stop else ids
    if any(i in END_OF_TURN_IDS for i in body):
        return drop("end_of_turn_inside")
    if tokenizer.decode(body) != text:
        return drop("ids_do_not_decode_to_text")
    if usage.get("completion_tokens") != len(ids):
        return drop("token_count_differs")
    out.update(completion_token_ids=ids, canonical=canonical_ids == body)
    if not stop:
        return {**out, "status": "truncated"}
    problem = shape_problem(text, prompt, prompt_ids, canonical_ids, tokenizer)
    if problem:
        return drop(problem)
    return {**out, "status": "exact", "token_check": "ids" if out["canonical"] else "text"}


def parse_shard(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)/(\d+)", value or "")
    if not match or not 0 <= int(match.group(1)) < int(match.group(2)):
        raise SystemExit(f"--shard {value!r}: give i/k with 0 <= i < k")
    return int(match.group(1)), int(match.group(2))


def verify_ledger_matches_answers(path: Path) -> None:
    """SystemExit unless, slot by slot, the answers file holds exactly as many answers as the ledger settles as
    answered, or more only by requests still outstanding (charged at their worst case): fewer answers means a lost or
    shortened file (planned_jobs would buy those slots again), more means answers no settlement or reservation pays
    for (their spend would count as nothing)."""
    ledger = Path(f"{path}.ledger.jsonl")
    kept = Counter((r["task"], r["sample_index"]) for _, r in answers.records(path)) if path.exists() else Counter()
    entries = [e for _, e in answers.records(ledger)] if ledger.exists() else []
    settled = Counter(tuple(e["slot"]) for e in entries if "charged" in e and e.get("answered"))
    outstanding = Counter({slot: len(worst) for slot, worst in read_ledger(ledger).outstanding.items()})
    missing = sorted(f"{t}#{i}" for (t, i), n in settled.items() if kept[(t, i)] < n)
    if missing:
        raise SystemExit(f"{ledger} records answers that {path} lacks ({len(missing)} slots, e.g. {missing[0]}); "
                         "nothing is sent until the answers file is restored")
    unpaid = sorted(f"{t}#{i}" for (t, i), n in kept.items() if n > settled[(t, i)] + outstanding[(t, i)])
    if unpaid:
        raise SystemExit(f"{path} holds answers that {ledger} neither settles nor reserves ({len(unpaid)} slots, e.g. "
                         f"{unpaid[0]}); their spend is unknown, so nothing is sent")


def rebuild_counts(path: Path) -> dict:
    counts = {"exact": 0, "exact_token_check": Counter(), "truncated": 0, "no_ids": Counter(), "dropped": Counter()}
    if path.exists():
        for _, record in answers.records(path):
            verdict = record["rebuild"]
            if verdict["status"] == "dropped":
                counts["dropped"][verdict["reason"]] += 1
            elif verdict["status"] == "exact":
                counts["exact"] += 1
                counts["exact_token_check"][verdict["token_check"]] += 1
            elif verdict["status"] == "no_ids":
                counts["no_ids"][verdict["text_verdict"]] += 1
            else:
                counts["truncated"] += 1
    return {k: dict(v) if isinstance(v, Counter) else v for k, v in counts.items()}


def export_accepted(path: Path, settings_path: Path, accepted: Path) -> int:
    """Write the exact answers of ``path`` to ``accepted`` (rewritten whole: derived from the answers file) with the
    answers' settings beside it. Returns the count."""
    kept = [json.dumps(r) for _, r in answers.records(path) if r["rebuild"]["status"] == "exact"] \
        if path.exists() else []
    accepted.write_text(scrub("".join(line + "\n" for line in kept)))
    Path(f"{accepted}.settings.json").write_text(settings_path.read_text())
    return len(kept)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--env-file", type=Path)
    ap.add_argument("--tokenizer", type=Path, required=True, help=f"tokenizer.json of {HUB_MODEL} at {HUB_REVISION}")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--n", type=int, required=True, help="answers per question")
    ap.add_argument("--seed", type=int, required=True, help="run seed; never an evaluation seed (1234, 2234, 3234)")
    ap.add_argument("--id-tag", default="", help="a run's own part of each completion_id (e.g. r20261209), so a later "
                                                 "run on the same questions never repeats an earlier run's ids")
    ap.add_argument("--cap-usd", type=float, required=True)
    ap.add_argument("--task-ids", type=Path, help="JSON file with a 'tasks' list: exactly these training questions, "
                    "in that order (default: the whole set in its order)")
    ap.add_argument("--shard", help="i/k: only questions i, i+k, i+2k, ... of the list")
    ap.add_argument("--estimate-only", action="store_true")
    ap.add_argument("--concurrency", type=int, default=CONCURRENCY, help=f"requests in flight, 1 to {CONCURRENCY}")
    ap.add_argument("--max-errors", type=int, default=1, help="failed requests before the run stops")
    ap.add_argument("--isolation-report", type=Path, default=VERILOG / "data" / "isolation-report.json")
    ap.add_argument("--owner-waiver", default="", help="owner's reason to skip the isolation report for this training "
                    "set only (must name its digest); recorded in the settings")
    ap.add_argument("--prompt-form", choices=("ids", "text"), default="ids",
                    help="send the prompt as token ids (default) or as the rendered text")
    ap.add_argument("--plain", action="store_true", help="send no vLLM request extras (VLLM_EXTRAS)")
    ap.add_argument("--system-file", type=Path, help="system prompt for every request (context distillation); recorded "
                    "in the settings, never in the training rows")
    a = ap.parse_args(argv)
    if a.id_tag and not re.fullmatch(r"[A-Za-z0-9_-]+", a.id_tag):
        raise SystemExit("--id-tag holds only letters, digits, _ and -")
    id_tag = f"{a.id_tag}/" if a.id_tag else ""
    if a.seed in EVAL_SEEDS:
        raise SystemExit(f"--seed {a.seed} is an evaluation seed ({sorted(EVAL_SEEDS)}); training answers use another")
    if not math.isfinite(a.cap_usd) or a.cap_usd < 0:
        raise SystemExit("--cap-usd must be a finite, non-negative number of dollars")
    if a.n < 1:
        raise SystemExit("--n must be at least 1")
    if not 1 <= a.concurrency <= CONCURRENCY:
        raise SystemExit(f"--concurrency must be 1 to {CONCURRENCY}")
    shard = parse_shard(a.shard) if a.shard is not None else None
    for name in ("env_file", "tokenizer", "out", "task_ids", "isolation_report", "system_file"):  # as given, from where it was run
        if getattr(a, name) is not None:
            setattr(a, name, getattr(a, name).resolve())
    os.chdir(VERILOG)
    key = read_key(a.env_file, "NEBIUS_API_KEY")  # first, so every later print or write is scrubbed
    taskset = load_training_set(a.tasks, a.isolation_report, scrub(a.owner_waiver))
    tokenizer = LightningTokenizer(a.tokenizer)
    system = read_system_file(a.system_file)
    if a.task_ids is not None:
        wanted = json.loads(a.task_ids.read_text())["tasks"]
        by_id = {t.id: t for t in taskset.tasks}
        if not wanted or len(set(wanted)) != len(wanted) or set(wanted) - set(by_id):
            raise SystemExit(f"--task-ids: the list must be non-empty, distinct and inside {taskset.name}; "
                             f"{len(set(wanted) - set(by_id))} ids are not in it")
        questions = [by_id[t] for t in wanted]
    else:
        questions = list(taskset.tasks)
    if shard is not None:
        questions = questions[shard[0]::shard[1]]
    if not questions:
        raise SystemExit("no questions to ask")
    prompts = {q.id: prompt_text(task_messages(q), tokenizer, system) for q in questions}
    prompt_ids = {t: tokenizer.encode(p) for t, p in prompts.items()}
    listed = official_prices(BASE_URL, key, [MODEL])[MODEL]
    # Only validated scalars from /models are kept or written (no per_request_limits or other listing fields).
    if not all(type(listed.get(k)) is float and math.isfinite(listed[k]) and listed[k] >= 0
               for k in ("prompt", "completion")):
        raise SystemExit("the price list gave no finite prompt and completion prices")
    quantization = listed.get("quantization")
    price = {"prompt": listed["prompt"], "completion": listed["completion"],
             "quantization": quantization if isinstance(quantization, str) and len(quantization) <= 32
             and re.fullmatch(r"[A-Za-z0-9_.-]*", quantization) else None}
    system_turn = [{"role": "system", "content": system}] if system else []
    worst = {q.id: worst_case_usd(system_turn + task_messages(q), MAX_TOKENS, price["prompt"], price["completion"])
             for q in questions}
    print(scrub(json.dumps({"questions": len(questions), "n": a.n, "model": MODEL, "endpoint": "/v1/completions",
                            "price_per_M": [round(price["prompt"] * 1e6, 3), round(price["completion"] * 1e6, 3)],
                            "quantization": price.get("quantization"),
                            "worst_case_usd_if_every_answer_hits_max_tokens": round(a.n * sum(worst.values()), 4),
                            "cap_usd": a.cap_usd,
                            **({"system_prompt_sha256": system_prompt_sha256(system)} if system else {})},
                           indent=1)), flush=True)
    if a.estimate_only:
        return
    extras = {} if a.plain else VLLM_EXTRAS
    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / "lightning.jsonl"
    with paid_requests.output_lock(a.out / "run"):
        verify_no_unknown_cost(a.out)
        verify_ledger_matches_answers(path)
        write_sidecar(a.out / "settings.json", {
            "api": "nebius", "base_url": BASE_URL, "taskset": taskset.name, "taskset_digest": taskset.digest,
            "role": taskset.role, "questions": [q.id for q in questions], "shard": a.shard, "n": a.n,
            "seed": a.seed, "id_tag": a.id_tag, "price": price, "cap_usd": a.cap_usd,
            "owner_waiver": scrub(a.owner_waiver).strip() or None, "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, SETTINGS_UNCOMPARED)
        settings_path = Path(f"{path}.settings.json")
        write_sidecar(settings_path, {
            "origin": ORIGIN, "api": "nebius", "endpoint": "/v1/completions", "model": MODEL,
            "quantization": price.get("quantization"), "tokenizer_model": HUB_MODEL,
            "tokenizer_revision": HUB_REVISION, "tokenizer_sha256": TOKENIZER_SHA256, "taskset": taskset.name,
            "role": taskset.role, "taskset_digest": taskset.digest, "prompt_version": PROMPT_VERSION,
            "tasks": [q.id for q in questions], "n": a.n, "seed": a.seed,
            "seed_derivation": answers.SEED_DERIVATION, "temperature": TEMPERATURE, "top_p": TOP_P,
            "max_tokens": MAX_TOKENS, "thinking": "on", "chat_template_kwargs": {"enable_thinking": True},
            "prompt_form": a.prompt_form, "request_extras": extras, "token_ids": "required for export",
            "end_of_turn_ids": sorted(END_OF_TURN_IDS),
            **({"system_prompt": system, "system_prompt_sha256": system_prompt_sha256(system),
                "system_prompt_use": SYSTEM_PROMPT_USE} if system else {})})
        jobs, ledger = planned_jobs(path, MODEL, questions, a.n, a.seed, lambda q: worst[q.id])
        jobs = [dataclasses.replace(j, seed=answers.request_seed(a.seed, j.task.id, j.index)) for j in jobs]
        budget = Budget(a.cap_usd, spent=ledger_spend(ledger))
        stops = {}  # slot -> why its answer was a billing stop: that answer is never exported

        def ask(job):
            if prompt_text(verified_messages(job.task), tokenizer, system) != prompts[job.task.id]:
                raise RuntimeError(f"{job.task.id}: the prompt changed after planning")  # unreachable past the hash
            body = post_status_only(BASE_URL + "/completions", key, {
                "model": MODEL, "prompt": prompt_ids[job.task.id] if a.prompt_form == "ids" else prompts[job.task.id],
                "max_tokens": MAX_TOKENS, "temperature": TEMPERATURE, "top_p": TOP_P, "seed": job.seed, **extras},
                1800)
            # send_all writes what this returns to the raw log and reads choices[0].message from it, so it returns
            # only what vet() validated, never the body itself.
            vetted = vet(body.decode(errors="replace"), prompt_ids[job.task.id], tokenizer)
            if "usage" not in vetted:
                return json.dumps({"rejected": vetted["rejected"]}).encode()  # send_all rejects it at worst case
            text = (vetted["completion"] or {}).get("text")
            parts = text.split("</think>") if isinstance(text, str) else []
            message = {"role": "assistant", "content": parts[1] if len(parts) == 2 else None,
                       "reasoning": parts[0] if len(parts) == 2 else None}
            return json.dumps({**vetted, "choices": [{"message": message,
                                                      "finish_reason": vetted["finish_reason"]}]}).encode()

        def cost_of(job, response):
            slot = (job.task.id, job.index)
            prompt, completion = response["usage"]["prompt_tokens"], response["usage"]["completion_tokens"]
            # A partial usage still charges whatever count it does report, if that is past the worst case.
            cost = (prompt or 0) * price["prompt"] + (completion or 0) * price["completion"]
            if response["rejected"]:
                stops[slot] = response["rejected"] + (f": {response['detail']}" if response["detail"] else "")
                return BillingStop(max(job.worst, cost), f"{job.task.id}: the response was not verified "
                                                         f"({stops[slot]}); charged its worst case")
            if cost > job.worst:
                stops[slot] = "the worst case did not bound it"
                return BillingStop(cost, f"the worst case did not bound {job.task.id}")
            return cost

        def record_of(job, response, cost):
            slot = (job.task.id, job.index)
            usage = response["usage"]
            record = {"task": job.task.id, "task_dir": job.task.rel_dir, "spec_sha256": job.task.spec_sha256,
                      "completion_id": f"{job.task.id}/{MODEL}/{id_tag}s{job.index}", "source": f"model:{MODEL}",
                      "sample_index": job.index, "request_seed": job.seed, "provider": "nebius",
                      "prompt_token_ids": prompt_ids[job.task.id], "emitted_tokenizer_sha256": TOKENIZER_SHA256,
                      "finish_reason": response["finish_reason"], "token_ids_missing": True,
                      "usage": {**usage, "cost": None if cost is None else round(cost, 6)}}
            completion = response["completion"]
            if completion is None:  # unverified: the billing scalars and the reason only
                return {**record, "message": {"role": "assistant", "content": None},
                        "rebuild": {"status": "dropped", "reason": response["rejected"],
                                    "detail": response["detail"]}}
            choice = {"stop_reason": completion["stop_reason"],
                      **({"token_ids": completion["ids"]} if completion["ids"] is not None else {})}
            verdict = rebuild(completion["text"], completion["finish_reason"], usage, prompt_ids[job.task.id],
                              prompts[job.task.id], choice, tokenizer, completion["model"])
            ids = verdict.pop("completion_token_ids")
            canonical = verdict.pop("canonical")
            if slot in stops:
                verdict = {"status": "dropped", "reason": "billing_stop", "detail": stops[slot],
                           "token_check": None, "unstopped_verdict": verdict}
                ids = None
            record.update(message=response["choices"][0]["message"], stop_reason=completion["stop_reason"],
                          served_model=completion["model"], emitted_text=completion["text"], rebuild=verdict,
                          id_sources=completion["id_sources"])
            if ids is not None:
                del record["token_ids_missing"]
                record.update(completion_token_ids=ids, emitted_canonical=canonical)
            return record

        files = {MODEL: open_model_files(path)}
        try:
            _, why = send_all(jobs, ask=ask, cost_of=cost_of, record_of=record_of, budget=budget, files=files,
                              concurrency=a.concurrency, max_errors=a.max_errors, null_content_ok=True)
        finally:
            close_model_files(files)
        exported = export_accepted(path, settings_path, a.out / "accepted.jsonl")
    ledger = read_ledger(Path(f"{path}.ledger.jsonl"))
    summary = summarise(MODEL, latest_notes(Path(f"{path}.verdicts.jsonl")), ledger)
    if ledger.stops and not why:
        why = f"billing stop: {next(iter(ledger.stops.values()))}"
    result = {"stopped_early": why, "total_usd": round(budget.spent, 6), "rebuild": rebuild_counts(path),
              "accepted": exported, "model": summary}
    (a.out / "summary.json").write_text(scrub(json.dumps(result, indent=1)))
    print(scrub(json.dumps(result, indent=1)))
    scan_for_key(a.out)
    if why or summary["outstanding_requests"] or summary["paid_unanswered"] or summary["answered"] < len(questions) * a.n:
        raise SystemExit(f"incomplete: {why or ''} (see summary.json)")


if __name__ == "__main__":
    run_main(main)
