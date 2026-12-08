"""Teacher bake-off over OpenRouter: N training questions x K answers from each candidate model, one pinned provider
each, then scored with our simulator. Ranks teachers by full passes per dollar.

    VERILOG_DIR=<competition/verilog checkout> python3 bakeoff.py --tasks <train items folder> --env-file <.env>
        --out <dir> --cap-usd 5 [--questions 50] [--answers 4] [--estimate-only]

VERILOG_DIR must be a checkout with eval/paid_requests.py (branch chip-r3-paid or later). Before the first request the
task set must be a training set with a passing isolation report (--isolation-report, default
<VERILOG_DIR>/data/isolation-report.json). One process writes --out at a time. Each request is sent once, at most
--concurrency in flight. The dollar cap counts what was billed plus, for every request in flight, its worst case
(prompt bytes as tokens plus template tokens at the input price, max_tokens at the output price): a request starts
only if that total stays under the cap. Every request is recorded in <model>.jsonl.ledger.jsonl before it is sent
(intent, synced) and after its answer is saved (charge, synced); every returned body is synced to
<model>.jsonl.raw.jsonl before it is read. A returned answer without a cost, or a failed request, is charged its worst
case; an answer without a cost also stops the run and every later teacher. A request with an intent and no charge
(the process died) stays outstanding across restarts: charged at its worst case and never bought again. A failed
request is resent on a later run only if the provider refused it with a status in REFUSED_STATUSES; a timeout, a
dropped connection, a 5xx or an unusable body may have been billed, so its slot stays unanswered and charged. An
answer without a cost is recorded in the ledger and keeps every later run in that --out from sending anything until
it is reconciled. A billing stop (an answer without a cost, or one a caller's cost_of refuses: see BillingStop) is
written to the ledger before the answer is saved (a stop line; an answer without a cost is also marked by its
settlement); while any stop line stands, every later run in that
--out refuses to send. Only the owner clears a stop, by hand, by appending to that ledger the line
{"clear_stop": [task, sample_index], "note": "<who checked what>"}; the charge stays as recorded. A request whose
spec.md no longer matches the hash the loaded (validated) set holds is never sent and stops every model. A run folder
with answers but no ledger is refused. Rerunning the same command resumes; the exit
status is non-zero unless every slot was answered.

The key is read from OPENROUTER_API_KEY in the environment or the env file and is never printed, logged or written.
Answers land in <out>/<model>.jsonl in the teacher schema build_sft_rows.py reads, with <model>.jsonl.settings.json
beside them; per-answer verdicts, costs and errors in <model>.jsonl.verdicts.jsonl; bodies that are not a chat
completion in <model>.jsonl.rejects.jsonl; the run's settings in <out>/settings.json; the ranking in
<out>/ranking.json.
"""

import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
import traceback
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

# The competition/verilog checkout whose scorer, prompt, task sets and request gate the bake-off uses.
VERILOG = Path(os.environ.get("VERILOG_DIR", Path.home() / "Documents/halo-entry/halo-private/competition/verilog"))
sys.path.insert(0, str(VERILOG))
import score  # noqa: E402
from eval import answers, paid_requests  # noqa: E402
from prompts import INSTRUCTIONS, PROMPT_VERSION, task_messages  # noqa: E402
from tasksets import load_taskset  # noqa: E402

API = "https://openrouter.ai/api/v1/chat/completions"
# Pinned providers (OpenRouter endpoints list, 4 Dec): full precision where offered, else the cheapest fp8.
# Prices are USD per million input / output tokens at that provider.
TEACHERS = [
    {"model": "moonshotai/kimi-k3.1-pro", "provider": "DeepInfra", "quantization": "bf16", "price": [1.90, 9.50],
     "reasoning": True, "licence": "Kimi K3.1-Pro License (MIT-style; conditions only above $20M revenue or 100M MAU)"},
    {"model": "z-ai/glm-5.3", "provider": "SiliconFlow", "quantization": "fp8", "price": [0.70, 1.90],
     "reasoning": True, "licence": "GLM-5.3 License (MIT-style; security review only above $10B MaaS revenue)"},
    {"model": "deepseek/deepseek-v4-pro", "provider": "SiliconFlow", "quantization": "fp8", "price": [0.90, 1.70],
     "reasoning": True, "licence": "MIT"},
    {"model": "google/gemma-4-31b-it", "provider": "OpenInference", "quantization": "bf16", "price": [0.10, 0.34],
     "reasoning": True, "licence": "Apache-2.0"},
    {"model": "moonshotai/kimi-k2.6", "provider": "Crusoe", "quantization": "bf16", "price": [0.70, 3.50],
     "reasoning": True, "licence": "Modified MIT (display condition only above $20M revenue or 100M MAU)"},
    {"model": "nvidia/nemotron-3-ultra-550b-a55b", "provider": "CoreWeave", "quantization": "bf16",
     "price": [0.50, 2.15], "reasoning": True, "licence": "OpenMDW-1.1 (no restriction on outputs)"},
]
TEMPERATURE, TOP_P, MAX_TOKENS = 0.8, 0.95, 32768
# Planning figures for the estimate only: prompt tokens, and output tokens with and without reasoning.
EST_PROMPT, EST_OUT_REASONING, EST_OUT_PLAIN = 600, 8000, 1500
TRAIN_ROLES = ("train", "hand-train")
# Statuses that mean the provider refused the request before doing any work: such a slot may be bought again. Any
# other failure (a timeout, a dropped connection, a 5xx, an unusable body) may have been billed and is never resent.
REFUSED_STATUSES = frozenset({400, 401, 402, 403, 404, 413, 422, 429})
TEMPLATE_TOKENS = 64  # a generous bound on the chat template's tokens per message and for the generation prompt
SETTINGS_UNCOMPARED = ("started_utc", "cap_usd")  # a resume may change the cap; the spend so far still counts


secret_forms: list[str] = []  # every form of the API key read this run; scrub() removes them from all output
plain_keys: list[str] = []  # the keys themselves, looked for after every escape is decoded


def read_key(env_file: Path | None, name: str = "OPENROUTER_API_KEY") -> str:
    key = os.environ.get(name, "")
    if not key and env_file and env_file.exists():
        for line in env_file.read_text().splitlines():
            var, _, value = line.partition("=")
            if var.strip() == name:
                key = value.strip().strip('"').strip("'")
    if not key:
        raise SystemExit(f"{name} is not set in the environment or the env file")
    plain_keys.append(key)
    secret_forms.extend({key, json.dumps(key)[1:-1], json.dumps(key, ensure_ascii=False)[1:-1],
                         "".join(f"\\u{ord(c):04x}" for c in key)} - {""})
    return key


def scrub_decoded(value):
    """``value`` (decoded JSON) with every string scrubbed: any escaping of any character decodes to the plain key."""
    if isinstance(value, str):
        return scrub(value)
    if isinstance(value, list):
        return [scrub_decoded(v) for v in value]
    if isinstance(value, dict):
        return {scrub(k): scrub_decoded(v) for k, v in value.items()}
    return value


JSON_ESCAPES = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}


def unescaped(text: str) -> str:
    """``text`` with JSON string escapes decoded one layer at a time, each layer in one left-to-right pass as JSON
    does, until nothing changes: a key escaped in any way, under any number of JSON layers, reads as plain."""
    def one(m):
        token = m.group(1)
        return chr(int(token[1:], 16)) if token[0] == "u" else JSON_ESCAPES.get(token, m.group(0))
    while True:  # terminates: every pass that changes the text makes it strictly shorter
        decoded = re.sub(r"\\(u[0-9a-fA-F]{4}|.)", one, text, flags=re.S)
        if decoded == text:
            return text
        text = decoded


def loosely_unescaped(text: str) -> str:
    """``text`` with \\uXXXX and \\/ under any number of backslashes decoded until stable, then every backslash
    dropped (API keys hold none): a detector that a stray backslash before the key cannot fool."""
    while True:
        decoded = re.sub(r"\\+u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), text)
        decoded = re.sub(r"\\+/", "/", decoded)
        if decoded == text:
            return text.replace("\\", "")
        text = decoded


def key_pattern(key: str) -> re.Pattern:
    """Matches ``key`` however it is escaped: each character plain or as \\uXXXX, after any number of backslashes,
    at any JSON depth and in any mix (the key itself holds no backslash)."""
    slash = r"(?:\\|(?i:u005c))*"  # backslashes, also spelled as an escaped backslash
    parts = [r"%s(?:%s|(?i:u%04x))" % (slash, re.escape(c), ord(c)) for c in key]  # escape hex in either case
    return re.compile("".join(parts))


def holds_key(text: str) -> bool:
    return any(key_pattern(key).search(text) for key in plain_keys) \
        or any(key in unescaped(text) or key in loosely_unescaped(text) for key in plain_keys)


def scrub(text: str) -> str:
    """``text`` with every registered form of an API key replaced; if the key still appears once escapes are decoded
    (a partly escaped key, in a body of any shape), the whole text is replaced by a notice."""
    for form in secret_forms:
        text = text.replace(form, "<redacted>")
    if holds_key(text):
        return "<redacted: body held an escaped form of the API key>"
    return text


def append(f, line: str) -> None:
    """The one way this module writes a paid record to the open file ``f``: every string of the decoded record is
    scrubbed (so no escaping of the key survives), then the record is re-encoded, appended and synced."""
    paid_requests.append_durably(f, json.dumps(scrub_decoded(json.loads(line))))


def scan_for_key(folder: Path) -> None:
    """SystemExit if any file under ``folder`` holds any form of the key (a provider that echoed it back)."""
    def holds(p: Path) -> bool:
        text = p.read_text(errors="replace")
        if any(f in text for f in secret_forms) or holds_key(text):
            return True
        for line in text.splitlines():  # also every decoded string of every JSON line
            try:
                if json.dumps(json.loads(line), ensure_ascii=False) != json.dumps(scrub_decoded(json.loads(line)),
                                                                                  ensure_ascii=False):
                    return True
            except ValueError:
                continue
        return False
    found = [str(p) for p in folder.rglob("*") if p.is_file() and holds(p)]
    if found:
        raise SystemExit(f"API key found in {len(found)} output file(s); redact before sharing: {found}")


def run_main(main) -> None:
    """Run ``main`` so that no exit message or traceback can carry the key."""
    try:
        main()
    except SystemExit as stop:
        raise SystemExit(scrub(stop.code) if isinstance(stop.code, str) else stop.code) from None
    except BaseException:
        print(scrub(traceback.format_exc()), file=sys.stderr)
        raise SystemExit(1) from None


def pick_questions(tasks, n: int, seed: int):
    """A fixed draw spread over families: round-robin over families in a seeded order."""
    rng = random.Random(seed)
    by_family = {}
    for task in tasks:
        by_family.setdefault(task.family, []).append(task)
    for family in by_family.values():
        rng.shuffle(family)
    picked, families = [], sorted(by_family)
    while len(picked) < n and any(by_family.values()):
        for family in families:
            if by_family[family] and len(picked) < n:
                picked.append(by_family[family].pop())
    return picked


def load_training_set(tasks: str, report: Path, waiver: str = ""):
    """The task set, refused unless it is a training set with a passing isolation report. A non-empty owner waiver
    (recorded in the run's settings) replaces the report check for a training set only: the questions are training
    items, so no held-out item can reach a teacher; the strict loader still verifies the set's manifest and digest."""
    taskset = load_taskset(tasks)
    if taskset.role not in TRAIN_ROLES:
        raise SystemExit(f"{tasks} has role {taskset.role!r}: the bake-off draws training questions only")
    if waiver.strip():
        if taskset.digest not in waiver:
            raise SystemExit(f"the owner waiver names no digest of {taskset.name} as it loads now ({taskset.digest}): "
                             "a waiver covers only the exact training set it was given for")
        print(f"isolation report check waived by the owner for training set {taskset.name} "
              f"(digest {taskset.digest}): {waiver.strip()}", file=sys.stderr)
    else:
        paid_requests.verify_isolation(taskset, report)
    score.require_simulator()  # a purchase is only worth making if it can be scored here
    return taskset


def request_seed(run_seed: int, task_id: str, index: int) -> int:
    return int(hashlib.sha256(f"{run_seed}/{task_id}/{index}".encode()).hexdigest()[:8], 16)


REASONING_FIELDS = ("reasoning_content", "reasoning", "reasoning_details")  # fields that carry reasoning text
REASONING_TEXT_TYPES = (None, "reasoning.text", "reasoning_text", "text")  # part types whose "text" is reasoning


def strings_in(value) -> list[str]:
    """Every string inside ``value`` (a string, or lists and dicts of them at any depth)."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in strings_in(v)]
    if isinstance(value, list):
        return [s for v in value for s in strings_in(v)]
    return []


def reasoning_strings(value) -> list[str]:
    """The reasoning text of one reasoning field: the string itself, or the strings and the "text" of each part of a
    list (or of a single part) whose type is in REASONING_TEXT_TYPES (no type counts). Metadata such as an effort, and
    summary, encrypted or other parts, never count."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [value["text"]] if isinstance(value.get("text"), str) and value.get("type") in REASONING_TEXT_TYPES \
            else []
    if isinstance(value, list):
        return [s for part in value for s in reasoning_strings(part)]
    return []


def reasoning_text(message: dict) -> str:
    """The reasoning a message returned: the text of its REASONING_FIELDS (a field whose text repeats an earlier
    field's, as Nebius returns reasoning and reasoning_content, counts once), then any content before a closing
    </think> without the <think> tag."""
    texts = ["".join(reasoning_strings(message.get(k))) for k in REASONING_FIELDS]
    fields = "".join(t for i, t in enumerate(texts) if t not in texts[:i])
    content = message.get("content") if isinstance(message.get("content"), str) else ""
    thought = content.split("</think>", 1)[0].replace("<think>", "") if "</think>" in content else ""
    return fields + thought


def text_chars(message: dict) -> int:
    """Characters of the content and of every distinct string in the reasoning* fields (the same reasoning returned in
    two fields counts once)."""
    reasoning = {s for k, v in message.items() if k.startswith("reasoning") for s in strings_in(v)}
    return sum(len(s) for s in strings_in(message.get("content"))) + sum(len(s) for s in reasoning)


def verified_messages(task) -> list[dict]:
    """``task_messages(task)``, refused with SpecChanged unless spec.md still hashes to the sha256 the loaded set holds
    (the one its digest, and any waiver of it, covers) and the prompt is built from exactly those bytes."""
    try:
        spec = (task.dir / "spec.md").read_bytes()
        messages = task_messages(task)
    except (OSError, UnicodeDecodeError) as error:
        raise SpecChanged(f"{task.id}: spec.md cannot be read ({type(error).__name__}); nothing sent") from None
    if hashlib.sha256(spec).hexdigest() != task.spec_sha256 \
            or messages != [{"role": "user", "content": spec.decode().strip() + INSTRUCTIONS}]:
        raise SpecChanged(f"{task.id}: spec.md no longer matches the sha256 {task.spec_sha256} the validated set "
                          "holds; nothing sent")
    return messages


def worst_case_usd(messages: list[dict], max_tokens: int, price_in: float, price_out: float) -> float:
    """The most one request can bill: every UTF-8 byte of the prompt a token, plus the chat template's own tokens,
    at ``price_in``, and ``max_tokens`` at ``price_out`` (prices per token, finite and non-negative)."""
    for value in (price_in, price_out):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value < float("inf"):
            raise SystemExit(f"price {value!r} is not a finite non-negative number")
    prompt = sum(len(m["content"].encode()) for m in messages) + TEMPLATE_TOKENS * (len(messages) + 1)
    return prompt * price_in + max_tokens * price_out


class NotReceived(RuntimeError):
    """The provider answered with a status that says the request was refused before any work (nothing billed)."""


class SpecChanged(NotReceived):
    """The prompt was refused before sending: its spec.md changed after the set was validated. Stops every model."""


@dataclass
class BillingStop:
    """What ``cost_of`` returns for an answer that must stop the run: its charge (None: charged its worst case) and
    why. The stop is written to the ledger and outlives the run until the owner clears it."""
    cost: float | None
    reason: str


def post(url: str, key: str, payload: dict, timeout: float) -> bytes:
    """One POST and its raw body; NotReceived for a refusal status in REFUSED_STATUSES, RuntimeError on any other
    failure (the key is never in the message)."""
    request = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}", "X-Title": "verilog-bakeoff"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(paid_requests.MAX_BODY_BYTES + 1)
    except urllib.error.HTTPError as error:
        body = error.read(500 + len(key)).decode(errors="replace").replace(key, "<redacted>")[:500]  # redact, then cut
        error.close()
        kind = NotReceived if error.code in REFUSED_STATUSES else RuntimeError
        raise kind(f"HTTP {error.code}: {body}") from None
    except (OSError, ValueError) as error:
        raise RuntimeError(f"{type(error).__name__}: {error}") from None
    if len(body) > paid_requests.MAX_BODY_BYTES:
        raise RuntimeError(f"response body over {paid_requests.MAX_BODY_BYTES} bytes; not read further")
    return body.replace(key.encode(), b"<redacted>")  # nothing downstream (raw log, parsing) ever holds the key


@dataclass
class Budget:
    """Dollars billed, reserved for requests in flight, and whether a cost went unknown. Used from one thread."""
    cap: float
    spent: float = 0.0
    reserved: float = 0.0
    unknown_cost: bool = False

    def admit(self, worst: float) -> bool:
        """Reserve ``worst`` for a request about to start; False (nothing reserved) if it could pass the cap."""
        if self.unknown_cost or self.spent + self.reserved + worst > self.cap:
            return False
        self.reserved += worst
        return True

    def settle(self, worst: float, cost: float | None) -> None:
        """Release a request's reservation and charge its cost; an unknown cost is charged as ``worst``."""
        self.reserved -= worst
        self.spent += worst if cost is None else cost


@dataclass
class Job:
    model: str
    task: object
    index: int
    seed: int
    worst: float


@dataclass
class ModelFiles:
    """One model's open files. The ledger holds an intent line, synced before each request is sent, and a settled
    line, synced after its answer, with the dollars charged; raw holds every returned body before it is read."""
    answers: object
    verdicts: object
    rejects: object
    ledger: object
    raw: object


@dataclass
class Ledger:
    """What a model's ledger says: dollars settled, slots whose request is outstanding (sent, never settled: charged
    at worst case and never bought again until reconciled), and attempts settled without an answer."""
    spent: float = 0.0
    outstanding: dict = None
    failed: int = 0
    paid_unanswered: set = None  # slots settled without an answer that may have been billed: never resent
    unknown_cost: bool = False  # a settlement whose cost the provider did not report, not cleared by the owner
    stops: dict = None  # slot -> why, for every stop line the owner has not cleared


def write_sidecar(path: Path, content: dict, uncompared=()) -> None:
    """Write ``content`` to ``path``, or SystemExit if ``path`` holds other content (a resume with other settings)."""
    if path.exists():
        saved = json.loads(path.read_text())
        if {k: v for k, v in saved.items() if k not in uncompared} != \
                {k: v for k, v in content.items() if k not in uncompared}:
            raise SystemExit(f"{path} holds other settings; use another --out or the same settings")
        return
    path.write_text(scrub(json.dumps(content, indent=1)))


def answered_slots(path: Path) -> set:
    """(task, sample_index) of every answer in ``path``, read line by line."""
    return {(r["task"], r["sample_index"]) for _, r in answers.records(path)} if path.exists() else set()


def read_ledger(path: Path) -> Ledger:
    """The ledger at ``path``, read line by line; SystemExit on a line it cannot account for."""
    ledger = Ledger(outstanding={}, paid_unanswered=set(), stops={})
    if not path.exists():
        return ledger
    unknown = set()
    for line_no, entry in answers.records(path):
        slot = tuple(entry.get("slot") or ())
        if "clear_stop" in entry:
            cleared = tuple(entry["clear_stop"] or ())
            if not isinstance(entry.get("note"), str) or not entry["note"].strip():
                raise SystemExit(f"{path}:{line_no}: a clear_stop line needs a note saying who checked what")
            if cleared not in ledger.stops and cleared not in unknown:
                raise SystemExit(f"{path}:{line_no}: clear_stop names {list(cleared)}, which holds no stop")
            ledger.stops.pop(cleared, None)
            unknown.discard(cleared)
        elif "stop" in entry:
            ledger.stops[slot] = str(entry["stop"])
        elif "intent" in entry:
            ledger.outstanding[slot] = ledger.outstanding.get(slot, []) + [float(entry["worst"])]
        elif "charged" in entry and ledger.outstanding.get(slot):
            ledger.outstanding[slot].pop()
            if not ledger.outstanding[slot]:
                del ledger.outstanding[slot]
            if not isinstance(entry["charged"], (int, float)) or isinstance(entry["charged"], bool):
                raise SystemExit(f"{path}:{line_no}: a settlement without a charge; the spend is unknown")
            ledger.spent += float(entry["charged"])
            ledger.failed += not entry.get("answered")
            if not entry.get("answered") and not entry.get("not_received"):
                ledger.paid_unanswered.add(slot)
            if entry.get("answered") and entry.get("cost_known") is False:
                unknown.add(slot)
        else:
            raise SystemExit(f"{path}:{line_no}: not an intent, the settlement of one, a stop or its clearing")
    ledger.unknown_cost = bool(unknown)
    return ledger


CLEAR_HOW = ('the owner checks the bill, then appends {"clear_stop": [task, sample_index], "note": "..."} to that '
             'ledger by hand')


def verify_no_unknown_cost(out: Path) -> None:
    """SystemExit if any ledger under ``out`` holds an answer without a cost or a billing stop: the stop outlives the
    run, for every model, until the owner clears it by hand (CLEAR_HOW)."""
    for path in sorted(out.glob("*.ledger.jsonl")):
        ledger = read_ledger(path)
        if ledger.unknown_cost:
            raise SystemExit(f"{path}: an earlier answer came back without a cost (a billing stop); no request is "
                             f"sent from {out} until {CLEAR_HOW}")
        if ledger.stops:
            slot, why = next(iter(ledger.stops.items()))
            raise SystemExit(f"{path}: billing stop at {list(slot)}: {why}; no request is sent from {out} until "
                             f"{CLEAR_HOW}")


def ledger_spend(ledger: Ledger) -> float:
    """Dollars a ledger commits: every settled charge plus every outstanding request at its worst case."""
    return ledger.spent + sum(sum(w) for w in ledger.outstanding.values())


def latest_notes(path: Path) -> list[dict]:
    """The last verdict note of each slot in ``path`` (a resumed slot's error is replaced by its answer)."""
    notes = {}
    if path.exists():
        for _, note in answers.records(path):
            notes[(note.get("model"), note["task"], note["sample_index"])] = note
    return list(notes.values())


def send_all(jobs, *, ask, cost_of, record_of, budget: Budget, files: dict, concurrency: int, max_errors: int,
             null_content_ok: bool = False):
    """Send ``jobs`` within the budget, at most ``concurrency`` in flight. ``ask(job)`` returns the raw body;
    ``cost_of(job, response)`` the billed dollars, None (unknown: a stop) or a BillingStop; ``record_of(job, response,
    cost)`` the answer record. A stop is written to the ledger before its answer is appended, and each answer is
    synced before it is scored. ``cost_of`` sees every chat completion, whatever its content; a content that is not a
    string is then refused as unusable, except a null one when ``null_content_ok`` (kept, scored as no answer). A
    SpecChanged refusal from ``ask`` stops every model. Returns (failures, why sending
    stopped or None); a stop on the last job is still reported."""
    why = []
    stopped = []  # why a stop or a refused spec ended the run, even with nothing left to send

    def admit(job) -> bool:
        if budget.admit(job.worst):
            append(files[job.model].ledger, json.dumps(
                {"intent": True, "slot": [job.task.id, job.index], "worst": job.worst}))
            return True
        why.append("a returned answer carried no cost" if budget.unknown_cost else
                   f"the ${budget.cap} cap (spent {budget.spent:.4f}, reserved {budget.reserved:.4f})")
        return False

    handled = set()

    def settle(job, cost, answered: bool, not_received: bool = False) -> None:
        budget.settle(job.worst, 0.0 if not_received else cost)
        append(files[job.model].ledger, json.dumps(
            {"slot": [job.task.id, job.index], "charged": 0.0 if not_received else job.worst if cost is None else cost,
             "cost_known": not_received or cost is not None, "answered": answered, "not_received": not_received}))

    def send(job):
        try:
            return ask(job), None, False, False
        except SpecChanged as error:
            return None, str(error)[:600], True, True
        except NotReceived as error:
            return None, str(error)[:600], True, False
        except RuntimeError as error:
            return None, str(error)[:600], False, False

    def stop(job, reason: str) -> None:
        budget.unknown_cost = True  # nothing new is admitted
        stopped.append(reason)
        append(files[job.model].ledger, json.dumps({"stop": reason, "slot": [job.task.id, job.index]}))
        print(scrub(f"stopping: {job.model} {job.task.id} #{job.index}: {reason}"), file=sys.stderr, flush=True)

    def handle(job, outcome) -> bool:
        # Once per job: after an interruption the dispatcher hands every in-flight outcome to handle again, and a job
        # whose settlement was written before the interruption must not be settled twice.
        if id(job) in handled:
            return False
        handled.add(id(job))
        body, error, not_received, spec_changed = outcome
        out = files[job.model]
        note = {"model": job.model, "task": job.task.id, "family": job.task.family, "sample_index": job.index}
        if body is None:
            settle(job, None, False, not_received)
            append(out.verdicts, json.dumps({**note, "error": error}))
            if spec_changed:
                budget.unknown_cost = True
                stopped.append(error)
            return True
        text = body.decode(errors="replace")
        try:
            decoded = json.loads(text)
            clean = scrub_decoded(decoded)  # decoded first, so an escaped key is caught
            raw = text if clean == decoded else json.dumps(clean)  # the exact body unless it held the key
        except ValueError:
            raw = scrub(text)
        append(out.raw, json.dumps({**note, "raw": raw}))
        try:
            response = json.loads(body)
            choice = response["choices"][0]
            content = choice["message"]["content"]
            cost = cost_of(job, response)
            if isinstance(cost, BillingStop):
                stop(job, cost.reason)
                cost = cost.cost
            if not isinstance(content, str) and not (content is None and null_content_ok):
                raise TypeError("message content is not a string")
            if cost is None:  # the settlement records it (cost_known false); that stop also outlives the run
                budget.unknown_cost = True
                stopped.append("a returned answer carried no cost")
                print(f"{job.model} {job.task.id} #{job.index}: no cost returned; charged its worst case "
                      f"${job.worst:.4f} and no new request starts", file=sys.stderr)
            record = record_of(job, response, cost)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
            settle(job, None, False)
            append(out.rejects, json.dumps({**note, "error": str(e)}))
            append(out.verdicts, json.dumps({**note, "error": f"unusable body: {e}"}))
            return True
        append(out.answers, json.dumps(record))
        settle(job, cost, True)
        try:
            if content is None:
                verdict = {"status": "no_content", "reward": 0.0, "passed": None, "total": None}
            else:
                verdict = score.score(job.task.rel_dir, content)
                verdict = {k: verdict.get(k) for k in ("status", "reward", "passed", "total")}
        except Exception as e:  # noqa: BLE001 - the answer is saved; the verdict records the scorer fault
            verdict = {"status": "score_error", "reward": None, "error": f"{type(e).__name__}: {e}"[:300]}
        usage = response.get("usage") if isinstance(response.get("usage"), dict) else {}
        details = usage.get("completion_tokens_details") if isinstance(usage.get("completion_tokens_details"),
                                                                       dict) else {}
        append(out.verdicts, json.dumps({
            **note, "finish_reason": choice.get("finish_reason"), "cost": cost,
            "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
            "reasoning_tokens": details.get("reasoning_tokens"), "verdict": verdict}))
        return False

    errors, dropped = paid_requests.dispatch(jobs, send, handle, concurrency, max_errors, admit)
    if stopped:
        return errors, stopped[0]
    if not dropped:
        return errors, None
    return errors, why[-1] if why else f"{errors} failed requests"


def open_model_files(path: Path) -> ModelFiles:
    return ModelFiles(*(open(p, "a") for p in (path, f"{path}.verdicts.jsonl", f"{path}.rejects.jsonl",
                                                 f"{path}.ledger.jsonl", f"{path}.raw.jsonl")))


def close_model_files(files: dict) -> None:
    for f in files.values():
        for handle in (f.answers, f.verdicts, f.rejects, f.ledger, f.raw):
            handle.close()


def planned_jobs(path: Path, model: str, questions, n: int, seed: int, worst_of) -> tuple[list, Ledger]:
    """The jobs still to buy for one model and its ledger: answered slots and outstanding ones are skipped."""
    ledger_path = Path(f"{path}.ledger.jsonl")
    started = [p for p in (path, Path(f"{path}.verdicts.jsonl"), Path(f"{path}.raw.jsonl"))
               if p.exists() and p.stat().st_size]
    if started and not ledger_path.exists():
        raise SystemExit(f"{path.parent} holds answers of {model} from before the spend ledger; its spend is unknown, "
                         "so it is never resumed: use a new --out")
    ledger = read_ledger(ledger_path)
    done = answered_slots(path) | set(ledger.outstanding) | ledger.paid_unanswered
    return [Job(model, q, i, request_seed(seed, q.id, i), worst_of(q))
            for q in questions for i in range(n) if (q.id, i) not in done], ledger


def summarise(model: str, notes: list[dict], ledger: Ledger) -> dict:
    """Pass counts of one model's latest notes; cost and attempts from its whole ledger (outstanding requests at
    their worst case)."""
    answered = [n for n in notes if "verdict" in n]
    passes = sum((n["verdict"] or {}).get("reward") == 1.0 for n in answered)
    cost = ledger_spend(ledger)
    per_family = {}
    for n in answered:
        row = per_family.setdefault(n["family"], [0, 0])
        row[0] += (n["verdict"] or {}).get("reward") == 1.0
        row[1] += 1
    return {"model": model, "answered": len(answered), "failed_attempts": ledger.failed,
            "outstanding_requests": sorted(f"{t}#{i}" for t, i in ledger.outstanding),
            "paid_unanswered": sorted(f"{t}#{i}" for t, i in ledger.paid_unanswered),
            "unknown_cost": sum(n.get("cost") is None for n in answered),
            "billing_stops": {f"{t}#{i}": why for (t, i), why in ledger.stops.items()},
            "truncated": sum(n.get("finish_reason") == "length" for n in answered), "passes": passes,
            "pass_rate": round(passes / len(answered), 3) if answered else None, "cost_usd": round(cost, 4),
            "passes_per_dollar": round(passes / cost, 1) if cost else None,
            "questions_with_a_pass": len({n["task"] for n in answered if (n["verdict"] or {}).get("reward") == 1.0}),
            "per_family": {k: f"{v[0]}/{v[1]}" for k, v in sorted(per_family.items())}}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--env-file", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--questions", type=int, default=50)
    ap.add_argument("--answers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=20261204)
    ap.add_argument("--estimate-only", action="store_true")
    ap.add_argument("--only", help="comma-separated model ids to run")
    ap.add_argument("--cap-usd", type=float, required=True,
                    help="per model: billed plus worst case in flight never passes this")
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--max-errors", type=int, default=3, help="failed requests per model before it stops")
    ap.add_argument("--isolation-report", type=Path, default=VERILOG / "data" / "isolation-report.json")
    a = ap.parse_args(argv)
    os.chdir(VERILOG)
    taskset = load_training_set(a.tasks, a.isolation_report)
    questions = pick_questions(taskset.tasks, a.questions, a.seed)
    teachers = [t for t in TEACHERS if not a.only or t["model"] in a.only.split(",")]
    calls = len(questions) * a.answers
    estimate = {t["model"]: round(calls * (EST_PROMPT * t["price"][0] + (EST_OUT_REASONING if t["reasoning"]
                else EST_OUT_PLAIN) * t["price"][1]) / 1e6, 2) for t in teachers}
    print(json.dumps({"questions": len(questions), "answers_each": a.answers, "calls_per_model": calls,
                      "estimate_usd": estimate, "estimate_total_usd": round(sum(estimate.values()), 2),
                      "worst_case_usd_at_max_tokens": round(sum(
                          worst_case_usd(task_messages(q), MAX_TOKENS, t["price"][0] / 1e6, t["price"][1] / 1e6)
                          * a.answers for q in questions for t in teachers), 2)}, indent=1))
    if a.estimate_only:
        return
    key = read_key(a.env_file)
    a.out.mkdir(parents=True, exist_ok=True)
    with paid_requests.output_lock(a.out / "run"):
        verify_no_unknown_cost(a.out)
        write_sidecar(a.out / "settings.json", {
            "taskset": taskset.name, "taskset_digest": taskset.digest, "role": taskset.role,
            "questions": [q.id for q in questions], "answers": a.answers, "seed": a.seed, "temperature": TEMPERATURE,
            "top_p": TOP_P, "max_tokens": MAX_TOKENS, "teachers": teachers, "cap_usd": a.cap_usd,
            "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, SETTINGS_UNCOMPARED)
        ranking = []
        for teacher in teachers:
            ranking.append(run_teacher(a, key, taskset, questions, teacher))
            print(json.dumps(ranking[-1]), flush=True)
            if ranking[-1]["unknown_cost"]:
                print("an answer came back without a cost: no further teacher is sampled", file=sys.stderr)
                break
    ranking.sort(key=lambda r: -(r["passes_per_dollar"] or 0))
    (a.out / "ranking.json").write_text(json.dumps(ranking, indent=1))
    incomplete = [r["model"] for r in ranking if r["stopped_early"] or r["outstanding_requests"]
                  or r["paid_unanswered"] or r["answered"] < len(questions) * a.answers]
    if incomplete or len(ranking) < len(teachers):
        raise SystemExit(f"incomplete: {incomplete or 'teachers after an unknown cost'} (see ranking.json)")


def run_teacher(a, key: str, taskset, questions, teacher: dict) -> dict:
    """Sample one teacher within its own cap; its summary over every answer on disk."""
    model = teacher["model"]
    path = a.out / (model.replace("/", "_") + ".jsonl")
    # The sidecar and record fields are the teacher schema train_intake.py reads (owned by build_sft_rows.py).
    write_sidecar(Path(f"{path}.settings.json"), {
        "origin": "teacher", "api": "openrouter", "model": model, "taskset_digest": taskset.digest,
        "prompt_version": PROMPT_VERSION, "tasks": [q.id for q in questions], "n": a.answers,
        "temperature": TEMPERATURE, "top_p": TOP_P, "max_tokens": MAX_TOKENS,
        "provider_pinned": teacher["provider"], "reasoning": teacher["reasoning"]})
    verdicts = Path(f"{path}.verdicts.jsonl")
    price_in, price_out = teacher["price"][0] / 1e6, teacher["price"][1] / 1e6
    jobs, ledger = planned_jobs(path, model, questions, a.answers, a.seed,
                                lambda q: worst_case_usd(task_messages(q), MAX_TOKENS, price_in, price_out))
    budget = Budget(a.cap_usd, spent=ledger_spend(ledger))

    def ask(job):
        payload = {"model": model, "messages": task_messages(job.task), "temperature": TEMPERATURE, "top_p": TOP_P,
                   "max_tokens": MAX_TOKENS, "seed": job.seed, "usage": {"include": True},
                   "provider": {"order": [teacher["provider"]], "allow_fallbacks": False}}
        if teacher["reasoning"]:
            payload["reasoning"] = {"enabled": True}
        return post(API, key, payload, 900)

    def cost_of(job, response):
        usage = response.get("usage")
        cost = usage.get("cost") if isinstance(usage, dict) else None
        if isinstance(cost, (int, float)) and not isinstance(cost, bool) and 0 <= cost < float("inf"):
            return float(cost)
        return None

    def record_of(job, response, cost):
        choice = response["choices"][0]
        message = choice["message"]
        usage = response.get("usage") if isinstance(response.get("usage"), dict) else {}
        kept = {"role": "assistant", "content": message["content"]}
        kept.update({k: v for k, v in message.items() if k.startswith("reasoning") and v})
        return {"task": job.task.id, "task_dir": job.task.rel_dir, "spec_sha256": job.task.spec_sha256,
                "completion_id": f"{job.task.id}/{model}/s{job.index}", "source": f"model:{model}",
                "sample_index": job.index, "request_seed": job.seed,
                "provider": response.get("provider") or teacher["provider"],
                "usage": {**{k: usage[k] for k in ("prompt_tokens", "completion_tokens") if k in usage},
                          "cost": cost},
                "message": kept, "finish_reason": choice.get("finish_reason"),
                "reasoning_chars": len(message.get("reasoning") or "")}

    files = {model: open_model_files(path)}
    try:
        _, why = send_all(jobs, ask=ask, cost_of=cost_of, record_of=record_of, budget=budget, files=files,
                          concurrency=a.concurrency, max_errors=a.max_errors)
    finally:
        close_model_files(files)
    if why:
        print(f"{model}: stopped early: {why}", file=sys.stderr)
    return {"provider": teacher["provider"], "licence": teacher["licence"],
            **summarise(model, latest_notes(verdicts), read_ledger(Path(f"{path}.ledger.jsonl"))),
            "stopped_early": why}


if __name__ == "__main__":
    run_main(main)
