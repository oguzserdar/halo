"""The one intake both training-row builders read through (build_offline_grpo.py for GRPO, build_sft_rows.py for SFT).

``load(...)`` reads a completions file written by eval/sample_completions.py, refuses anything that may not become a
training row, scores every completion with score.py, and returns the scored records with a manifest. The builders then
only choose rows; they cannot skip a guard.

Refused (SystemExit), in this order per line:
  * a task set whose role is not train ("train" or "hand-train"; "val", "eval", "dev", "eval-params" and
    "hand-heldout" are all refused), and any item whose own folder is not a train split (a generated folder's
    manifest header must say split "train"; a hand task must be in splits.json "train");
  * a completion for a held-out family or a hand held-out task, or for a task outside the set;
  * a task_dir that is not the set's directory for the task, or a spec_sha256 that is not that spec.md now;
  * a source other than "model:<name>" or "fixture:<name>" (a "reference" source included); fixtures need
    allow_fixture;
  * a missing or repeated completion_id, and a repeated sample slot (task, source, sample_index);
  * a model record without its sampler settings (<completions>.settings.json): the settings must name this task set
    (digest), this prompt version, thinking off ({"enable_thinking": false}), token ids on, the record's model, the
    task, and a sample_index below n; the record's request_seed must equal the seed derived from the run seed;
  * model records without a model revision (the sampler does not record one, so the operator states it);
  * an assistant message without string content, or one carrying reasoning while the run is thinking-off;
  * a non-model completion whose design equals a reference (a model completion that does is kept and flagged).
Dropped and recorded: a completion that did not end its turn on its own (finish_reason other than "stop"; "length"
is recorded as truncated), one the sampler marked
"token_ids_missing" (its slot was answered, but the render gate cannot check it), an answer that, comments and
strings blanked, declares the task's module more than once (an escaped spelling included), declares any name twice,
or holds another number of endmodules than of declarations ("dropped_multiple_modules": a second design or a
correction would leave the verdict about another design), one whose raw text holds "endmodule" outside the design
the scorer extracts ("dropped_module_outside_scored_design": every module ends with one, so a module before or after
the simulated design, however written, would be trained unscored), one with more than one code fence, a fence that
is not exactly the extracted design, or a ";", "~~~", "```" or directive outside it
("dropped_extra_code_outside_scored_design": nothing compilable may sit outside the simulated design), and an unscored completion. Thinking on, a turn whose reasoning fields
(reasoning_content, reasoning) both hold text that differs is refused. A thinking-on base record is read
from its emitted_text (annotate_emitted.py: the decoded sampled ids), not the reasoning parser's fields, which drop
whitespace around </think>; one whose ids are not the text's canonical encoding trains that
encoding of the model's own text (its token_check is "text", the render gate then checks the text), and an unannotated
one is refused: which one the model emitted is unknown.
Both loaders read the completions file one line at a time.

``repair_failed(intake)`` turns base answers that failed to compile only through the output declaration habit into
repair candidates (decl_repair.py: the fix, checked to change declarations only, then re-scored and the row guards
applied again); build_sft_rows.py --repair-failed keeps those that pass as origin "repaired".

``load_teacher(...)`` reads one teacher file (answers a stronger open-weight model gave over OpenRouter) for the SFT
arm only, through its own explicit schema; the base checks above are not loosened for it. Teacher settings sidecar
(<completions>.settings.json):
    {"origin": "teacher", "api": "openrouter", "model": "<openrouter id>", "taskset_digest": ..., "prompt_version": ...,
     "tasks": [...], "n": <samples per task>, "temperature": ..., "top_p": ..., "max_tokens": ...}
Teacher record:
    {"task", "task_dir", "spec_sha256", "completion_id", "source": "model:<openrouter id>", "sample_index": 0..n-1,
     "provider": "<OpenRouter provider name>", "usage": {"prompt_tokens": int, "completion_tokens": int, ...},
     "message": {"role": "assistant", "content": str, reasoning fields allowed}, "finish_reason": "stop"}
The item checks (train role, held-out, task_dir, spec_sha256, references, ids and slots) are the base ones. A teacher
record has no Lightning token ids (it came from an API; a record carrying them is refused, so base samples cannot
enter through this schema). Optional integers: request_seed (the seed sent to OpenRouter, recorded, not checked
against a derivation) and reasoning_chars (the length of the reasoning the sampler saw). The base
loader refuses teacher settings, so GRPO cannot read a teacher file. Reasoning is removed before scoring (reasoning fields, every <think>...</think> block, text up to a lone
</think>), and the stripped text is what is scored and what becomes the row. Dropped and recorded: finish_reason
other than "stop", an unclosed <think>, and an answer empty after stripping.
"""

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import decl_repair  # noqa: E402
import score  # noqa: E402
from eval import answers  # noqa: E402
from eval.answers import SEED_DERIVATION, request_seed  # noqa: E402
from prompts import PROMPT_VERSION  # noqa: E402
from tasksets import TaskSet, hand_splits, heldout_families, load_taskset, resolve_recorded  # noqa: E402

# The builder's own list: training rows come only from these roles, whatever tasksets.py adds later.
ALLOWED_ROLES = frozenset({"train", "hand-train"})
SOURCE_KINDS = ("model", "fixture")
# What the server prefills after "<|im_start|>assistant\n" with thinking on (Lightning's chat template, a9904d24):
# a row's thinking-on assistant turn starts with it, then the reasoning as the model emits it.
THINK_OPEN = "<think>\n"
CUT_FINISH_REASONS = {"length"}
MAX_SAVES = 8  # save_total_limit in the real configs
REASONING_KEYS = ("reasoning_content", "reasoning")
# With thinking off and no reasoning parser, a template that still thinks would leave its block in the content.
THINK_TAG = re.compile(r"</?think>")
THINK_BLOCK = re.compile(r"<think>.*?</think>", re.S)
# A declaration: module or macromodule, an optional lifetime, a name (simple or escaped), then #, ( or ;. Prose such
# as "Here is the module." is not one.
MODULE_DECLARATION = re.compile(r"(?<![A-Za-z0-9_$\\])(?:macro)?module\s+(?:(?:automatic|static)\s+)?"
                                r"(\\\S+|[A-Za-z_][A-Za-z0-9_$]*)\s*[#(;]")
ENDMODULE_KEYWORD = re.compile(r"(?<![A-Za-z0-9_$\\])endmodule(?![A-Za-z0-9_$])")
# Outside the scored design: a ";" (every compilable item needs one), another fence, or a directive.
OUTSIDE_CODE = re.compile(r";|~~~|```|`[A-Za-z]")
COMMENT_OR_STRING = re.compile(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"', re.S)
# The design, comments and strings removed, ends with the keyword endmodule (an optional ": name" label allowed): the
# explicit end the owner requires of every row, whichever way the design was extracted.
ENDS_WITH_ENDMODULE = re.compile(r"\bendmodule\s*(:\s*[A-Za-z_][A-Za-z0-9_$]*\s*)?\Z")
TEACHER_APIS = ("openrouter", "nebius")  # the two teacher bake-offs (chip/bakeoff.py, chip/nebius_bakeoff.py)
TEACHER_REASONING_KEYS = ("reasoning_content", "reasoning", "reasoning_details")
TEACHER_REFUSED_FIELDS = ("prompt_token_ids", "completion_token_ids")
# The base model's own samples: vLLM on the pinned weights ("base"), or Nebius Token Factory's raw completions
# endpoint ("base-nebius", chip/nebius_lightning.py: same tokenizer and prompt ids, weights not checkable).
BASE_ORIGINS = ("base", "base-nebius")
# Context distillation (owner, 8 Dec): a base-nebius run may be sampled with a system prompt (nebius_lightning.py
# --system-file), recorded in its settings under these keys. The rows never carry it: build_sft_rows.py renders every
# row from task_messages (the user turn alone), and the builder must be given the same text (--sampling-system-file),
# or the file is refused. A settings file that records a system prompt is never read as a plain base run.
SYSTEM_PROMPT_KEYS = ("system_prompt", "system_prompt_sha256", "system_prompt_use")
SYSTEM_PROMPT_USE = "sampling only: stripped from training rows (context distillation)"


def system_prompt_sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def system_prompt_problem(settings: dict, sampling_system: str | None) -> str | None:
    """Why a run's settings and the builder's --sampling-system-file disagree: a run sampled with a system prompt read
    without the same text, the text given for a run sampled without one, a non-Nebius run with one, or recorded fields
    that do not match each other. None when they agree (both absent included)."""
    recorded = {k: settings[k] for k in SYSTEM_PROMPT_KEYS if k in settings}
    if not recorded and sampling_system is None:
        return None
    if not recorded:
        return "--sampling-system-file was given, but this run was sampled without a system prompt"
    if sampling_system is None:
        return ("this run was sampled with a system prompt (sha256 "
                f"{recorded.get('system_prompt_sha256')}); give the same text with --sampling-system-file")
    if settings.get("origin") != "base-nebius":
        return f"only a base-nebius run may record a system prompt, not origin {settings.get('origin', 'base')!r}"
    text = recorded.get("system_prompt")
    if not isinstance(text, str) or not text.strip():
        return "the recorded system_prompt is not a non-empty string"
    if recorded.get("system_prompt_sha256") != system_prompt_sha256(text):
        return "the recorded system_prompt_sha256 is not the sha256 of the recorded system_prompt"
    if recorded.get("system_prompt_use") != SYSTEM_PROMPT_USE:
        return f"system_prompt_use is {recorded.get('system_prompt_use')!r}, not {SYSTEM_PROMPT_USE!r}"
    if text != sampling_system:
        return (f"the run's system prompt (sha256 {recorded['system_prompt_sha256']}) is not the "
                f"--sampling-system-file text (sha256 {system_prompt_sha256(sampling_system)})")
    return None
NEBIUS_MODEL = "nvidia/Nemotron-3_5-Lightning"  # the serving name Nebius records
NEBIUS_TOKENIZER_SHA256 = "623c34567aebb18582765289fbe23d901c62704d6518d71866e0e58db892b5b7"  # step F's tokenizer.json
NEBIUS_IM_END = 11  # <|im_end|>: an exact Nebius turn ends with it
NEBIUS_NON_CANONICAL = "its sampled ids are not its text's canonical encoding"
# Whether a Nebius answer whose sampled ids are not its text's canonical encoding may give a repair row (a vLLM one
# may). On (owner, 6 Dec: "repair rows are rebuilt from text anyway and step f repairs already accept such sources, so
# its the same gate"); such an answer never gives a base row, and a pass among them marks the question solved.
NEBIUS_REPAIR_NON_CANONICAL = True
# The pinned tokenizer.json (sha256 NEBIUS_TOKENIZER_SHA256) the intake decodes and re-encodes a Nebius answer's ids
# with; build_sft_rows.py --nebius-tokenizer sets it. Canonicality is derived from the ids, never taken from the
# record's emitted_canonical flag (which must agree).
nebius_tokenizer_path: Path | None = None
_nebius_tokenizer: list = []


def nebius_ids_canonical(record: dict) -> bool:
    """Whether a Nebius record's sampled completion ids (without the end-of-turn id) are their decoded text's
    canonical encoding under the pinned tokenizer; SystemExit when no pinned tokenizer is set, its file is another, or
    the ids do not decode to the record's emitted_text."""
    ids = list(record["completion_token_ids"][:-1])
    if not _nebius_tokenizer:
        if nebius_tokenizer_path is None:
            raise SystemExit("a base-nebius source needs --nebius-tokenizer (the pinned tokenizer.json): canonicality "
                             "is derived from the sampled ids")
        if hashlib.sha256(Path(nebius_tokenizer_path).read_bytes()).hexdigest() != NEBIUS_TOKENIZER_SHA256:
            raise SystemExit(f"{nebius_tokenizer_path} is not the pinned tokenizer (sha256 {NEBIUS_TOKENIZER_SHA256})")
        import tokenizers  # noqa: PLC0415 - optional: only a Nebius build needs it (the venv with tokenizers)
        _nebius_tokenizer.append(tokenizers.Tokenizer.from_file(str(nebius_tokenizer_path)))
    tok = _nebius_tokenizer[0]
    if any(not 0 <= i < tok.get_vocab_size(with_added_tokens=True) for i in ids):  # decode would skip it silently
        raise SystemExit(f"{record.get('completion_id')}: a sampled id outside the pinned tokenizer's vocabulary")
    text = tok.decode(ids, skip_special_tokens=False)
    if text != record.get("emitted_text"):  # the ids are what was scored and ranked: they must be the text
        raise SystemExit(f"{record.get('completion_id')}: its sampled ids do not decode to its emitted_text")
    return tok.encode(text, add_special_tokens=False).ids == ids


def module_outside_scored_design_problem(answer: str, module: str) -> str | None:
    """"module_outside_scored_design" when the raw answer (no comment or string blanking, which an escaped name can
    fool) holds more "endmodule" substrings than the design score.extract_design takes from it: every module ends with
    one, so some module, before or after the design, wherever and however written, is text the row trains and the
    simulator never ran. None otherwise, and for an answer the extractor finds no design in (left to the scorer)."""
    text = re.sub(r"<think>.*?</think>", "", answer, flags=re.S)
    if "</think>" in text:
        text = text.split("</think>")[-1]
    design, _ = score.extract_design(text, module)
    if design is None or text.count("endmodule") == design.count("endmodule"):
        return None
    return "module_outside_scored_design"


def extra_code_problem(answer: str, module: str) -> str | None:
    """"extra_code_outside_scored_design" when the answer holds more than one code fence, holds one whose content is
    not exactly the design score.extract_design takes, or, outside that design and its fence markers, holds a ";",
    "~~~", "```" or a backtick and a letter (a directive): every compilable Verilog or SystemVerilog item needs a ";",
    so nothing the row trains outside the simulated design can be code. None otherwise, and for an answer the
    extractor finds no design in (left to the scorer)."""
    text = re.sub(r"<think>.*?</think>", "", answer, flags=re.S)
    if "</think>" in text:
        text = text.split("</think>")[-1]
    design, _ = score.extract_design(text, module)
    if design is None:
        return None
    fences = list(score.FENCE_RE.finditer(text))
    if text.count("```") > 2 or len(fences) > 1:
        return "extra_code_outside_scored_design"
    if fences:
        if fences[0].group(2).strip() + "\n" != design:
            return "extra_code_outside_scored_design"
        outside = text[:fences[0].start()] + text[fences[0].end():]
    else:
        start = text.find(design.strip())
        outside = text[:start] + text[start + len(design.strip()):]
    return "extra_code_outside_scored_design" if OUTSIDE_CODE.search(outside) else None


def module_count_problem(answer: str, module: str) -> str | None:
    """"multiple_modules" when the answer, comments and strings blanked, declares ``module`` more than once (an
    escaped name \\m is m), declares any name twice, or holds another count of endmodule keywords than of
    declarations; None otherwise (an answer with no module is left to the scorer). Helper modules with their own
    names stay allowed: some references have one. A second design or a correction of the task's module cannot then
    leave the row's verdict about another design."""
    text = re.sub(r"<think>.*?</think>", "", answer, flags=re.S)
    if "</think>" in text:
        text = text.split("</think>")[-1]
    code = COMMENT_OR_STRING.sub(" ", text)
    names = [name.removeprefix("\\") for name in MODULE_DECLARATION.findall(code)]
    ends = len(ENDMODULE_KEYWORD.findall(code))
    if not names and not ends:
        return None
    if names.count(module) == 1 and len(set(names)) == len(names) == ends:
        return None
    return "multiple_modules"


def normalise(code: str) -> str:
    return re.sub(r"\s+", "", score.strip_comments_and_strings(code))


def normalised_sha(code: str) -> str:
    return hashlib.sha256(normalise(code).encode()).hexdigest()


def reference_hashes(taskset: TaskSet) -> dict[str, str]:
    return {normalised_sha((t.dir / "ref.v").read_text()): t.id for t in taskset.tasks}


def record_family(c: dict) -> str | None:
    """The family in the meta.json of the record's task directory, if it names one."""
    if not isinstance(c.get("task_dir"), str):
        return None
    meta = resolve_recorded(c["task_dir"]) / "meta.json"
    return json.loads(meta.read_text()).get("family") if meta.is_file() else None


def item_role(task_dir: Path) -> str | None:
    """The split an item was written for, read from where it lives, not from the set that lists it: "hand-train" or
    "hand-heldout" for a hand task, else the "split" in the header of its folder's manifest.jsonl."""
    task_dir = Path(task_dir).resolve()
    if task_dir.parent == (ROOT / "tasks").resolve():
        s = hand_splits()
        return "hand-train" if task_dir.name in s["train"] else "hand-heldout" if task_dir.name in s["heldout"] else None
    manifest = task_dir.parent / "manifest.jsonl"
    if not manifest.is_file():
        return None
    with manifest.open() as f:
        first = f.readline()
    return json.loads(first).get("split") if first.strip() else None


def load_train_set(tasks: str) -> TaskSet:
    try:
        taskset = load_taskset(tasks)
    except ValueError as e:
        raise SystemExit(f"task set {tasks}: {e}") from None
    if taskset.role not in ALLOWED_ROLES:
        raise SystemExit(f"task set {taskset.name} has role {taskset.role}; training rows come only from "
                         f"{sorted(ALLOWED_ROLES)} sets")
    for t in taskset.tasks:
        role = item_role(t.dir)
        if role not in ALLOWED_ROLES:
            raise SystemExit(f"task {t.id} lives in a {role!r} folder ({t.rel_dir}); training rows come only from "
                             f"train items")
    return taskset


def source_kind(source) -> str | None:
    if not isinstance(source, str) or ":" not in source:
        return None
    kind, name = source.split(":", 1)
    return kind if kind in SOURCE_KINDS and name.strip() else None


@dataclass
class Intake:
    taskset: TaskSet
    origin: str = "base"                             # "base" (load) or "teacher" (load_teacher)
    scored: list = field(default_factory=list)       # one dict per scored completion (reward not None)
    manifest: list = field(default_factory=list)     # one verdict per completion read
    requested: list = field(default_factory=list)    # every (task, sample_index or completion_id) slot asked for
    received: set = field(default_factory=set)
    run: dict = field(default_factory=dict)          # run seed, model, revision, sampler settings, input hashes
    group_completion_ids: dict = field(default_factory=dict)  # task -> completion ids of its group, in row order
    repairs: list = field(default_factory=list)      # repair_failed's entries, one per failing answer tried
    keep_diagnostics: bool = False                   # score with full_log and keep each whole compile log
    prompt_ids: dict = field(default_factory=dict)   # task -> the prompt ids its model records were sent

    @property
    def missing(self) -> list:
        return [s for s in self.requested if s not in self.received]

    def family(self, task_id: str) -> str:
        return self.taskset.get(task_id).family


def verify_outputs_apart(outputs: list[Path], inputs: list[Path]) -> None:
    """SystemExit if an output path is an input, one of an input's sidecars (<input>.*), or another output: a builder
    never truncates paid answers."""
    taken = [Path(p).resolve() for p in inputs if p is not None]
    seen = []
    for out in (Path(p).resolve() for p in outputs):
        if out in seen or any(out == i or str(out).startswith(str(i) + ".") for i in taken):
            raise SystemExit(f"{out} is an input, an input's sidecar or another output; choose another path")
        seen.append(out)


def read_settings(completions_path: Path, settings_path: Path | None) -> tuple[dict | None, Path]:
    path = settings_path or Path(str(completions_path) + ".settings.json")
    return (json.loads(path.read_text()) if path.is_file() else None), path


def check_settings(settings: dict, path: Path, taskset: TaskSet, thinking: bool = False,
                   sampling_system: str | None = None):
    problem = system_prompt_problem(settings, sampling_system)
    if problem:
        raise SystemExit(f"{path}: {problem}")
    origin = settings.get("origin", "base")
    if origin not in BASE_ORIGINS:
        raise SystemExit(f"{path}: origin {settings.get('origin')!r}; this loader reads the base model's own samples "
                         "only (teacher files go to build_sft_rows.py --teacher-completions)")
    want = {"taskset_digest": taskset.digest, "prompt_version": PROMPT_VERSION,
            "chat_template_kwargs": {"enable_thinking": thinking},
            "seed_derivation": SEED_DERIVATION, "token_ids": True}
    if origin == "base-nebius":  # chip/nebius_lightning.py's accepted.jsonl: thinking on, the pinned tokenizer
        if not thinking:
            raise SystemExit(f"{path}: a base-nebius run is sampled thinking on; build with --thinking on")
        # prompt_form "ids": Nebius was sent the prompt ids themselves, so the ids recorded are the ones served
        # (with "text" the server tokenizes and returns only a count, so the served ids would be unknown).
        want.update(token_ids="required for export", api="nebius", model=NEBIUS_MODEL, prompt_form="ids",
                    tokenizer_model=REPAIR_MODEL, tokenizer_revision=REPAIR_REVISION,
                    tokenizer_sha256=NEBIUS_TOKENIZER_SHA256)
    for key, value in want.items():
        if settings.get(key) != value:
            raise SystemExit(f"{path}: {key} is {settings.get(key)!r}, expected {value!r}; these completions were not "
                             f"sampled from this task set with the thinking-{'on' if thinking else 'off'} prompt "
                             "this builder renders")
    for key in ("seed", "n", "model", "tasks"):
        if key not in settings:
            raise SystemExit(f"{path}: no {key!r}; the sampling run cannot be identified")


def nebius_record_problem(c: dict, check_end: bool = True, require_canonical: bool = True) -> str | None:
    """Why a base-nebius record is not an exact turn as chip/nebius_lightning.py exports one: the serving name, the
    provider, the rebuild verdict "exact", the pinned tokenizer, integer prompt and completion ids (the completion's
    ending with <|im_end|>), emitted_text and emitted_canonical. None when it is one. ``check_end`` False
    leaves the last id to a caller that checks it against its own tokenizer's end-of-turn ids
    (render_gate.check_repaired_tokens); ``require_canonical`` False accepts ids that are not their text's canonical
    encoding (a repair source: its row is rendered from text, as a vLLM repair's is)."""
    def ints(v):
        return isinstance(v, list) and v and all(isinstance(t, int) and not isinstance(t, bool) for t in v)
    checks = (
        (c.get("served_model") == NEBIUS_MODEL, f"served_model {c.get('served_model')!r} is not {NEBIUS_MODEL}"),
        (c.get("provider") == "nebius", f"provider {c.get('provider')!r} is not nebius"),
        ((c.get("rebuild") or {}).get("status") == "exact", "its rebuild verdict is not exact"),
        (c.get("emitted_tokenizer_sha256") == NEBIUS_TOKENIZER_SHA256, "another tokenizer decoded it"),
        (ints(c.get("prompt_token_ids")), "no integer prompt_token_ids"),
        (ints(c.get("completion_token_ids")) and (not check_end or c["completion_token_ids"][-1] == NEBIUS_IM_END),
         "no integer completion_token_ids ending with <|im_end|>"),
        (not c.get("token_ids_missing"), "token_ids_missing"),
        (isinstance(c.get("emitted_text"), str) and isinstance(c.get("emitted_canonical"), bool),
         "no emitted_text and emitted_canonical"),
        # Owner rule: Nebius rows train exactly the ids Lightning sampled, so only canonical tokenizations are used
        # (a non-canonical one would train its text's canonical encoding instead).
        (not require_canonical or c.get("emitted_canonical") is True, NEBIUS_NON_CANONICAL))
    return next((why for ok, why in checks if not ok), None)


def check_item(n: int, c: dict, taskset: TaskSet, hand_heldout: set, held_families: set):
    """The checks every record passes, base or teacher: not held out, in the set, its task_dir and spec, no reference
    source. Returns the set's task."""
    task_id, source = c.get("task"), c.get("source")
    family = record_family(c)
    if task_id in hand_heldout or family in held_families:
        raise SystemExit(f"line {n}: task {task_id} (family {family}) is held out; it may not enter training rows")
    task = taskset.get(task_id)
    if task is None:
        raise SystemExit(f"line {n}: task {task_id} is not in the task set {taskset.name}")
    if not isinstance(c.get("task_dir"), str) or resolve_recorded(c["task_dir"]) != task.dir:
        raise SystemExit(f"line {n}: task_dir {c.get('task_dir')!r} is not {task.rel_dir}, the set's directory "
                         f"for {task_id}")
    if c.get("spec_sha256") != hashlib.sha256((task.dir / "spec.md").read_bytes()).hexdigest():
        raise SystemExit(f"line {n}: spec_sha256 differs from {task.rel_dir}/spec.md; the completion was sampled "
                         "from another prompt")
    if isinstance(source, str) and source.startswith("reference"):
        raise SystemExit(f"line {n}: reference solutions may not enter training rows")
    return task


def score_into(out: "Intake", n: int, task, kind: str, entry: dict, msg: dict, refs: dict):
    """Score msg["content"] with score.py, record the verdict in out.manifest and, if scored, the record in out.scored.
    An answer whose final module is not the extracted one is dropped unscored. A non-model completion equal to a
    reference is refused; a model one is kept and flagged."""
    problem = (module_outside_scored_design_problem(msg["content"], task.module)
               or module_count_problem(msg["content"], task.module)
               or extra_code_problem(msg["content"], task.module))
    if problem:
        out.manifest.append({**entry, "status": f"dropped_{problem}", "reward": None})
        return
    # Only a repair-enabled base intake asks for the compiler's whole log; every other build scores as before.
    verdict = score.score(task.dir, msg["content"], full_log=True) if out.keep_diagnostics \
        else score.score(task.dir, msg["content"])
    design, _ = score.extract_design(msg["content"], verdict["module"])
    endmodule = design is not None and ENDS_WITH_ENDMODULE.search(score.strip_comments_and_strings(design)) is not None
    norm = normalised_sha(design) if design is not None else None
    if norm in refs:
        if kind != "model":
            raise SystemExit(f"line {n}: completion {entry['completion_id']} reproduces the reference of "
                             f"{refs[norm]}; references may not enter training rows")
        entry["matches_reference"] = refs[norm]
    out.manifest.append({**entry, "status": verdict["status"], "reward": verdict["reward"],
                         "passed": verdict["passed"], "total": verdict["total"],
                         "design_sha256": verdict["design_sha256"], "design_normalised_sha256": norm,
                         "reason": verdict["reason"][:300]})
    if verdict["reward"] is None:
        return
    out.scored.append({"task": task.id, "completion_id": entry["completion_id"], "source": entry["source"],
                       "message": msg, "reward": float(verdict["reward"]), "status": verdict["status"],
                       "passed": verdict["passed"], "total": verdict["total"], "design_norm": norm,
                       "design": design, "design_module": verdict["module"], "endmodule": endmodule,
                       **({"diagnostic": verdict.get("compile_log"), "reason": verdict["reason"]}
                          if out.keep_diagnostics else {})})


def load(completions_path: Path, allow_fixture: bool, tasks: str = "hand-train", model_revision: str | None = None,
         settings_path: Path | None = None, thinking: bool = False, keep_diagnostics: bool = False,
         sampling_system: str | None = None) -> Intake:
    """The base intake (see the module docstring); ``keep_diagnostics`` (repair rows only) keeps each compile
    failure's whole compiler log on its scored record as "diagnostic" (None when the log was cut);
    ``sampling_system`` is the system prompt a base-nebius run was sampled with (system_prompt_problem)."""
    taskset = load_train_set(tasks)
    hand_heldout = set(hand_splits()["heldout"])
    held_families = heldout_families()
    refs = reference_hashes(taskset)
    settings, settings_file = read_settings(completions_path, settings_path)
    settings_checked = False
    seen_ids, seen_slots = set(), set()
    out = Intake(taskset, keep_diagnostics=keep_diagnostics)
    kinds = Counter()
    for n, c in answers.records(completions_path):
        non_canonical = False
        task_id, source = c.get("task"), c.get("source")
        task = check_item(n, c, taskset, hand_heldout, held_families)
        kind = source_kind(source)
        if kind is None:
            raise SystemExit(f"line {n}: source {source!r} is not model:<name> or fixture:<name>")
        if kind == "fixture" and not allow_fixture:
            raise SystemExit(f"line {n}: fixture completion without --allow-fixture")
        kinds[kind] += 1
        cid = c.get("completion_id")
        if not isinstance(cid, str) or not cid:
            raise SystemExit(f"line {n}: no completion_id")
        if cid in seen_ids:
            raise SystemExit(f"line {n}: completion_id {cid} appears twice")
        seen_ids.add(cid)
        slot = (task_id, c["sample_index"]) if "sample_index" in c else (task_id, cid)
        if (task_id, source, slot[1]) in seen_slots:
            raise SystemExit(f"line {n}: sample slot {task_id} #{slot[1]} from {source} appears twice")
        seen_slots.add((task_id, source, slot[1]))
        if kind == "model":
            if settings is None:
                raise SystemExit(f"line {n}: model completions need the sampler's settings file {settings_file}; it "
                                 "binds them to one run (seed, model, task set, thinking off)")
            if not settings_checked:
                check_settings(settings, settings_file, taskset, thinking, sampling_system)
                settings_checked = True
                out.origin = settings.get("origin", "base")
            if out.origin == "base" and ("provider" in c or "served_model" in c):
                raise SystemExit(f"line {n}: a record with a provider or served_model (a Nebius export's) in a "
                                 "vLLM base file")
            if out.origin == "base-nebius":
                problem = nebius_record_problem(c, require_canonical=False)
                # A well-formed exact turn whose sampled ids are not canonical is scored (it can be repaired, as a
                # vLLM answer can, and it shows whether Lightning solved the question) but never gives a base row
                # (owner rule: Nebius base rows train exactly the ids Lightning sampled); any other problem means
                # the file is not the exporter's.
                non_canonical = not nebius_ids_canonical(c) \
                    if not problem else None
                if problem:
                    raise SystemExit(f"line {n}: a base-nebius record must be an exact turn: {problem}")
                if non_canonical == (c["emitted_canonical"] is True):
                    raise SystemExit(f"line {n}: emitted_canonical says {c['emitted_canonical']}, but the sampled ids "
                                     f"are{'' if not non_canonical else ' not'} their text's canonical encoding")
                out.prompt_ids[task_id] = c["prompt_token_ids"]
            elif isinstance(c.get("prompt_token_ids"), list):  # vLLM's, for comparing a base-nebius file's
                out.prompt_ids.setdefault(task_id, c["prompt_token_ids"])
            if source != f"model:{settings['model']}":
                raise SystemExit(f"line {n}: source {source} is not model:{settings['model']}, the settings' model")
            if task_id not in settings["tasks"]:
                raise SystemExit(f"line {n}: task {task_id} was not in the sampling run")
            idx = c.get("sample_index")
            if not isinstance(idx, int) or not 0 <= idx < settings["n"]:
                raise SystemExit(f"line {n}: sample_index {idx!r} is not in 0..{settings['n'] - 1}")
            if c.get("request_seed") != request_seed(settings["seed"], task_id, idx):
                raise SystemExit(f"line {n}: request_seed {c.get('request_seed')!r} is not the seed run seed "
                                 f"{settings['seed']} gives slot {task_id} #{idx}; the record is from another run")
        out.received.add(slot)
        msg = c.get("message")
        if not isinstance(msg, dict) or msg.get("role") != "assistant" or not isinstance(msg.get("content"), str):
            raise SystemExit(f"line {n}: message must be an assistant turn with string content")
        if not thinking and (any(msg.get(k) for k in REASONING_KEYS) or THINK_TAG.search(msg["content"])):
            raise SystemExit(f"line {n}: the message carries reasoning (a reasoning field or a think tag in its "
                             "content), but rows are rendered thinking-off")
        entry = {"completion_id": cid, "task": task_id, "source": source, "slot": slot[1]}
        if c.get("finish_reason") != "stop":  # only an answer that ended its turn on its own
            status = "dropped_truncated" if c.get("finish_reason") in CUT_FINISH_REASONS else "dropped_finish_reason"
            out.manifest.append({**entry, "status": status, "finish_reason": c.get("finish_reason"), "reward": None})
            continue
        if c.get("token_ids_missing"):
            out.manifest.append({**entry, "status": "dropped_no_token_ids", "reward": None})
            continue
        if thinking and kind == "model":
            msg, problem = emitted_message(c, f"line {n}")
            if problem:
                out.manifest.append({**entry, "status": f"dropped_{problem}", "reward": None})
                continue
            entry["token_check"] = "ids" if c["emitted_canonical"] else "text"
        ids = c.get("completion_token_ids")
        scored_before = len(out.scored)
        score_answer(out, n, task, kind, entry, msg, refs, thinking,
                     len(ids) if isinstance(ids, list) else (c.get("usage") or {}).get("completion_tokens"))
        if non_canonical and len(out.scored) > scored_before:
            out.scored[-1]["no_base_row"] = "nebius_non_canonical"  # build_sft_rows never picks it as a base row
    if out.origin == "base-nebius" and kinds["fixture"]:
        raise SystemExit("a base-nebius file holds Nebius records only, no fixtures")
    if kinds["model"] and not model_revision and out.origin == "base":
        raise SystemExit("model completions need --model-revision (the hub revision of the sampled model); the "
                         "sampler does not record it")
    if out.origin == "base" and settings is not None and settings.get("model_revision") not in (None, model_revision):
        raise SystemExit(f"--model-revision {model_revision} differs from the settings' {settings['model_revision']}")
    if sampling_system is not None and not settings_checked:
        raise SystemExit(f"{completions_path}: --sampling-system-file needs model completions with their settings")
    if settings_checked:
        out.requested = [(t, i) for t in settings["tasks"] for i in range(settings["n"])]
    else:
        out.requested = sorted(out.received, key=str)
    out.run = {"origin": out.origin, "completions_file": str(completions_path), "completions_sha256": answers.file_sha256(completions_path),
               "sources": dict(kinds), "model_revision": model_revision if out.origin == "base" else None,
               "thinking": thinking}
    if out.origin == "base-nebius":  # Nebius serves its own copy: the revision known is the tokenizer's
        out.run.update(api="nebius", tokenizer_model=settings["tokenizer_model"],
                       tokenizer_revision=settings["tokenizer_revision"])
    if settings_checked:
        out.run.update({"settings_file": str(settings_file), "settings_sha256": answers.file_sha256(settings_file),
                        "run_seed": settings["seed"], "model": settings["model"], "n": settings["n"],
                        **{k: settings.get(k) for k in ("temperature", "top_p", "max_tokens", "chat_template_kwargs",
                                                        "taskset_digest", "prompt_version", "seed_derivation")}})
        if sampling_system is not None:
            out.run.update(sampling_system_prompt=sampling_system,
                           sampling_system_prompt_sha256=system_prompt_sha256(sampling_system),
                           sampling_system_prompt_use=SYSTEM_PROMPT_USE)
    return out


def fenced_design(design: str) -> str:
    """The answer of an SFT row: the design the simulator passed, as one verilog fence, nothing else."""
    return f"```verilog\n{design}```"


def row_content(design: str, reasoning: str | None = None, lead: str = "") -> str:
    """An SFT row's assistant turn: the fenced design; thinking on, preceded by THINK_OPEN, the reasoning as the model
    emitted it, </think> and the whitespace the model put before its answer. Lightning's template renders a final
    turn holding think tags as it is (trimmed), so the trained tokens are the served prefill's tail and then the
    model's own output."""
    if reasoning is None:
        return fenced_design(design)
    return f"{THINK_OPEN}{reasoning}</think>{lead}{fenced_design(design)}"


def emitted_message(c: dict, where) -> tuple[dict | None, str | None]:
    """(message, problem) of a thinking-on base record from its emitted_text, the decoded sampled ids
    annotate_emitted.py adds: vLLM's reasoning parser drops whitespace around </think>, so its fields are not what the
    model emitted. problem "no_reasoning" without one </think>; ids that are not the text's canonical encoding are
    kept (the row trains that encoding of the model's own text) and the record's check is "text", else "ids". SystemExit for a record not annotated, or annotated with text
    that does not match its reasoning and content apart from surrounding whitespace."""
    text = c.get("emitted_text")
    if not isinstance(text, str) or not isinstance(c.get("emitted_canonical"), bool):
        raise SystemExit(f"{where}: a thinking-on base record needs emitted_text and emitted_canonical "
                         "(annotate_emitted.py): vLLM's reasoning parser drops whitespace around </think>")
    if text.count("</think>") != 1:
        return None, "no_reasoning"
    reasoning, answer = text.split("</think>")
    msg = c.get("message") or {}
    content = msg.get("content") if isinstance(msg.get("content"), str) else ""
    fields = {msg[k] for k in REASONING_KEYS if isinstance(msg.get(k), str) and msg[k].strip()}
    if len(fields) > 1:
        raise SystemExit(f"{where}: reasoning fields {list(REASONING_KEYS)} that disagree; which reasoning the model "
                         "emitted is unknown")
    field = next(iter(fields), None)
    parsed = (field, content) if field is not None else tuple(content.split("</think>", 1)) if "</think>" in content \
        else (None, content)
    if parsed[0] is None or (parsed[0].strip(), parsed[1].strip()) != (reasoning.strip(), answer.strip()):
        raise SystemExit(f"{where}: emitted_text does not match the record's reasoning and content")
    return {"role": "assistant", "content": answer, "reasoning": reasoning}, None


def split_reasoning(msg: dict) -> tuple[str | None, str | None, str | None]:
    """(reasoning, answer, problem) of a thinking-on assistant turn. The reasoning is a reasoning field (vLLM's
    reasoning parser, a provider's reasoning_content), else the content up to its </think> (a leading <think> and one
    newline after it removed: the served prefill holds them). problem names why the turn is unusable: no reasoning,
    reasoning fields that disagree, reasoning given twice, think tags left in the answer, or reasoning that opens with
    a newline (it cannot keep its own token after the prefill's newline)."""
    content = msg["content"]
    fields = {msg[k] for k in REASONING_KEYS if isinstance(msg.get(k), str) and msg[k].strip()}
    if len(fields) > 1:
        return None, None, "reasoning_fields_disagree"
    field = next(iter(fields), None)
    if field is not None:
        reasoning, answer = field, content
        if THINK_TAG.search(answer):
            return None, None, "reasoning_twice"
    elif "</think>" in content:
        reasoning, answer = content.split("</think>", 1)
        if reasoning.startswith("<think>"):
            reasoning = reasoning[len("<think>"):]
            reasoning = reasoning[1:] if reasoning.startswith("\n") else reasoning
    else:
        return None, None, "no_reasoning"
    if THINK_TAG.search(reasoning) or THINK_TAG.search(answer):
        return None, None, "think_tags_in_answer"
    if not reasoning.strip():
        return None, None, "no_reasoning"
    if reasoning.startswith("\n"):
        # Lightning's pre-tokenizer (\s*[\r\n]+) joins it with the served prefill's last "\n" into one token on
        # re-tokenizing, so the row could not train the ids the model emitted after the prefill.
        return None, None, "reasoning_opens_with_newline"
    return reasoning, answer, None


def score_answer(out: "Intake", n: int, task, kind: str, entry: dict, msg: dict, refs: dict, thinking: bool,
                 trace_tokens: int | None = None):
    """score_into for one turn; thinking on, the answer after the reasoning is scored and the reasoning (and the
    whitespace before the answer) kept on the scored record with ``trace_tokens`` (the tokens the turn took), a turn
    without usable reasoning dropped and recorded."""
    if not thinking:
        score_into(out, n, task, kind, entry, msg, refs)
        return
    reasoning, answer, problem = split_reasoning(msg)
    if problem == "reasoning_fields_disagree":
        raise SystemExit(f"line {n}: completion {entry['completion_id']} has reasoning fields {list(REASONING_KEYS)} "
                         "that disagree; which reasoning the model emitted is unknown")
    if problem:
        out.manifest.append({**entry, "status": f"dropped_{problem}", "reward": None})
        return
    if out.origin in BASE_ORIGINS and answer != answer.rstrip():
        # A base row is the answer as emitted, and the template trims a turn's trailing whitespace.
        out.manifest.append({**entry, "status": "dropped_answer_ends_with_whitespace", "reward": None})
        return
    before = len(out.scored)
    score_into(out, n, task, kind, entry, {"role": "assistant", "content": answer}, refs)
    if len(out.scored) > before:
        out.scored[-1].update(reasoning=reasoning, lead=answer[:len(answer) - len(answer.lstrip())],
                              trace_tokens=trace_tokens, **({"answer": answer} if out.origin in BASE_ORIGINS else {}),
                              **({"token_check": entry["token_check"]} if "token_check" in entry else {}))


def record_turn(record: dict, origin: str, module: str, thinking: bool = False) -> tuple | None:
    """(reasoning, lead, answer, design) of a raw sampled record as the intake reads it: thinking on, a base turn
    from its emitted_text, the reasoning split off and the whitespace before the answer as ``lead``; thinking off,
    a teacher's reasoning stripped (reasoning None). The answer passes the row guards (one module, nothing outside
    the scored design). None if no design or no usable reasoning is found."""
    msg = record.get("message") or {}
    if thinking and origin in BASE_ORIGINS:
        try:
            msg, problem = emitted_message(record, record.get("completion_id"))
        except SystemExit:
            return None
        if problem:
            return None
    if not isinstance(msg.get("content"), str):
        return None
    reasoning, lead, content = None, "", msg["content"]
    if thinking:
        reasoning, content, problem = split_reasoning(msg)
        if problem:
            return None
        lead = content[:len(content) - len(content.lstrip())]
    elif origin == "teacher":
        content = strip_reasoning(content)[0]
        if content is None:
            return None
    if (module_outside_scored_design_problem(content, module) or module_count_problem(content, module)
            or extra_code_problem(content, module)):
        return None
    design, _ = score.extract_design(content, module)
    if design is None:
        return None
    return reasoning, lead, content, design


def record_answer(record: dict, origin: str, module: str, thinking: bool = False) -> str | None:
    """The SFT assistant turn a raw sampled record yields, as the builder derives it: thinking off, reasoning
    stripped (teacher records) and the design fenced; thinking on, the reasoning kept before it (row_content), and a
    base turn kept whole as the model emitted it. None if no design or no usable reasoning is found."""
    turn = record_turn(record, origin, module, thinking)
    if turn is None:
        return None
    reasoning, lead, content, design = turn
    if thinking and origin in BASE_ORIGINS:
        return None if content != content.rstrip() else f"{THINK_OPEN}{reasoning}</think>{content}"
    return row_content(design, reasoning, lead)


def text_sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# Repair rows come from this model's own samples only (owner, 6 Dec): the approved base model at its pinned revision.
REPAIR_MODEL = "nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16"
REPAIR_REVISION = "a9904d24bcc1d289a1950fa9d2b978c47cf903b9"


def repair_source_problem(settings: dict | None, source) -> str | None:
    """Why a base record may not give a repair row: its run's own settings sidecar (not a revision given on the
    command line) does not name the approved model at the approved revision, or the record's source is not that
    model (a fixture included). A base-nebius run (owner, 6 Dec) must state the Nebius api, Nebius's serving name
    for Lightning and the pinned tokenizer (model, revision, sha256), and its records that serving name."""
    settings = settings or {}
    if settings.get("origin") == "base-nebius":  # owner, 6 Dec: Nebius answers give repair rows too
        want = {"api": "nebius", "prompt_form": "ids", "model": NEBIUS_MODEL, "tokenizer_model": REPAIR_MODEL,
                "tokenizer_revision": REPAIR_REVISION, "tokenizer_sha256": NEBIUS_TOKENIZER_SHA256}
        bad = next((k for k, v in want.items() if settings.get(k) != v), None)
        if bad:
            return f"the base-nebius settings give {bad} {settings.get(bad)!r}, not {want[bad]!r}"
        if source != f"model:{NEBIUS_MODEL}":
            return f"the record's source {source!r} is not model:{NEBIUS_MODEL}"
        return None
    if settings.get("origin", "base") != "base":
        return f"the source settings state origin {settings.get('origin')!r}, not a base model's own samples"
    if (settings.get("model"), settings.get("model_revision")) != (REPAIR_MODEL, REPAIR_REVISION):
        return (f"the source settings name {settings.get('model')!r} at {settings.get('model_revision')!r}; repair "
                f"rows come only from {REPAIR_MODEL} at {REPAIR_REVISION}, stated in the sampler's settings")
    if source != f"model:{REPAIR_MODEL}":
        return f"the record's source {source!r} is not model:{REPAIR_MODEL}"
    return None


def repaired_answer(answer: str, module: str, diagnostic: str) -> tuple[str | None, str | None, dict]:
    """(answer, problem, facts) for a failing base answer (the text after </think>, as the model emitted it) and the
    compiler's whole diagnostic: the declaration fix (decl_repair.repair with the names the diagnostic reports)
    applied inside the answer text, on the scored design's one occurrence there, so the fence, its language and any
    prose stay byte for byte; accepted only when decl_repair.declaration_only_change confirms the design changed at
    the declaration alone and the fixed answer still extracts the fixed design. facts: kind, the names reported, the
    design sha256 before (and after, the outputs made reg and a unified diff when a fix applies). problem:
    "not_this_error", "other_compile_errors" (only answers failing with these two errors alone are repaired),
    "design_not_located", "no_fix", "not_declaration_only" or "fix_not_extracted"."""
    design, _ = score.extract_design(answer, module)
    kind = decl_repair.repair_target(diagnostic)
    redeclared, l_value = decl_repair.diagnostic_names(diagnostic)
    facts = {"kind": kind, "redeclared": sorted(redeclared), "l_value": sorted(l_value),
             "design_sha256_before": text_sha(design) if design else None}
    if kind is None or design is None:
        return None, "not_this_error", facts
    if decl_repair.other_errors(diagnostic):
        facts["other_errors"] = decl_repair.other_errors(diagnostic)[:3]
        return None, "other_compile_errors", facts
    core = design.strip()
    if answer.count(core) != 1:
        return None, "design_not_located", facts
    fixed = decl_repair.repair(core, redeclared, l_value, module)
    if fixed is None:
        return None, "no_fix", facts
    problem, names = decl_repair.declaration_only_change(core, fixed, redeclared | l_value, module)
    at = answer.index(core)
    out = answer[:at] + fixed + answer[at + len(core):]
    new_design, _ = score.extract_design(out, module)
    facts.update(design_sha256_after=text_sha(new_design) if new_design else None, outputs_made_reg=names,
                 diff=decl_repair.unified_diff(design, new_design or ""))
    if problem:
        facts["change_problem"] = problem
        return None, "not_declaration_only", facts
    if new_design != fixed + "\n":
        return None, "fix_not_extracted", facts
    return out, None, facts


def repaired_turn(answer: str, reasoning: str | None) -> str:
    """A repaired row's assistant turn: thinking on, THINK_OPEN, the reasoning and </think> as the model emitted
    them, then the fixed answer; thinking off, the fixed answer alone. Everything but the declaration lines is the
    model's own text."""
    return answer if reasoning is None else f"{THINK_OPEN}{reasoning}</think>{answer}"


def repair_failed(intake: Intake) -> tuple[list, list]:
    """Repair rows from a base intake of the approved model (repair_source_problem): every scored answer that failed
    to compile only because an output was declared twice or assigned procedurally as a net (the compiler's whole
    diagnostic) gets the declaration fix inside its own text (repaired_answer); the fixed answer passes the row guards
    and is re-scored by score.py. Returns (candidates, entries): one candidate (a scored-record dict, origin
    "repaired", "turn" its row text) per answer that now passes every check with an explicit endmodule, and one
    manifest entry per answer tried: completion_id, task, the original status, the whole diagnostic, kind and names,
    design sha256 before and after, the diff, the verdict after, and the outcome ("repaired" or why not)."""
    if intake.origin not in BASE_ORIGINS:
        raise SystemExit("repair rows come from the base model's own answers only")
    settings = None
    if intake.run.get("settings_file"):
        settings_file = Path(intake.run["settings_file"])
        if answers.file_sha256(settings_file) != intake.run.get("settings_sha256"):
            raise SystemExit(f"--repair-failed: {settings_file} changed since the intake read it")
        settings = json.loads(settings_file.read_text())
    if (settings or {}).get("origin", "base") != intake.origin:
        raise SystemExit(f"--repair-failed: the settings state origin {(settings or {}).get('origin')!r}, the intake "
                         f"{intake.origin!r}")
    problem = repair_source_problem(
        settings, f"model:{NEBIUS_MODEL if intake.origin == 'base-nebius' else REPAIR_MODEL}")
    if problem:
        raise SystemExit(f"--repair-failed: {problem}")
    if not intake.keep_diagnostics:
        raise SystemExit("repair_failed needs an intake loaded with keep_diagnostics (the whole compiler logs)")
    refs = reference_hashes(intake.taskset)
    candidates, entries = [], []
    for x in intake.scored:
        if x["status"] != "compile_fail" or x["design"] is None or decl_repair.repair_target(x["reason"]) is None:
            continue
        if x.get("no_base_row") == "nebius_non_canonical" and not NEBIUS_REPAIR_NON_CANONICAL:
            entries.append({"completion_id": x["completion_id"], "task": x["task"], "original_status": x["status"],
                            "kind": decl_repair.repair_target(x["reason"]), "outcome": "not_tried_nebius_non_canonical"})
            continue
        source = repair_source_problem(settings, x["source"])
        if source:
            raise SystemExit(f"--repair-failed: {x['completion_id']}: {source}")
        task = intake.taskset.get(x["task"])
        answer = x["answer"] if "answer" in x else x["message"]["content"]
        entry = {"completion_id": x["completion_id"], "task": x["task"], "original_status": x["status"],
                 "original_diagnostic": x["diagnostic"], "kind": decl_repair.repair_target(x["reason"])}
        entries.append(entry)
        if x["diagnostic"] is None:  # the compiler's output was cut: what else it reported is unknown
            entry["outcome"] = "diagnostic_incomplete"
            continue
        fixed, problem, facts = repaired_answer(answer, task.module, x["diagnostic"])
        entry.update(facts)
        if problem:
            entry["outcome"] = problem
            continue
        guard = (module_outside_scored_design_problem(fixed, task.module) or module_count_problem(fixed, task.module)
                 or extra_code_problem(fixed, task.module)
                 or ("answer_ends_with_whitespace" if fixed != fixed.rstrip() else None))
        if guard:
            entry["outcome"] = f"dropped_{guard}"
            continue
        verdict = score.score(task.dir, fixed)
        entry["verdict_after"] = {k: verdict[k] for k in ("status", "reward", "passed", "total", "design_sha256")}
        design, _ = score.extract_design(fixed, verdict["module"])
        if verdict["design_sha256"] != facts["design_sha256_after"] or text_sha(design) != facts["design_sha256_after"]:
            entry["outcome"] = "dropped_fixed_design_not_scored"
            continue
        if ENDS_WITH_ENDMODULE.search(score.strip_comments_and_strings(design)) is None:
            entry["outcome"] = "dropped_no_endmodule"
            continue
        if verdict["reward"] != 1.0 or verdict["passed"] != verdict["total"]:
            entry["outcome"] = "fails_after_repair"
            continue
        entry["outcome"] = "repaired"
        norm = normalised_sha(design)
        if norm in refs:
            entry["matches_reference"] = refs[norm]
        candidates.append({**{k: v for k, v in x.items() if k not in ("answer", "token_check", "no_base_row")},
                           "turn": repaired_turn(fixed, x.get("reasoning")), "design": design, "design_norm": norm,
                           "reward": 1.0, "status": verdict["status"], "passed": verdict["passed"],
                           "total": verdict["total"], "origin": "repaired", "repair": entry})
    return candidates, entries


def strip_reasoning(content: str) -> tuple[str | None, int, str | None]:
    """The final answer of a teacher turn: every <think>...</think> block removed, then text up to a lone </think>
    (a template that opened the block in the prompt), then surrounding whitespace. Returns (text, characters removed,
    problem); text is None when the answer is unusable (an unclosed <think>, or nothing left)."""
    text = THINK_BLOCK.sub("", content)
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1]
    if "<think>" in text:
        return None, 0, "unclosed_think"
    text = text.strip()
    if not text:
        return None, len(content), "empty_after_stripping"
    return text, len(content) - len(text), None


def check_teacher_settings(settings: dict | None, path: Path, taskset: TaskSet):
    if settings is None:
        raise SystemExit(f"{path}: a teacher file needs its settings file (origin, api, model, task set, n)")
    want = {"origin": "teacher", "taskset_digest": taskset.digest, "prompt_version": PROMPT_VERSION}
    for key, value in want.items():
        if settings.get(key) != value:
            raise SystemExit(f"{path}: {key} is {settings.get(key)!r}, expected {value!r} for a teacher file of this "
                             "task set and prompt")
    if settings.get("api") not in TEACHER_APIS:
        raise SystemExit(f"{path}: api is {settings.get('api')!r}, expected one of {TEACHER_APIS}")
    model = settings.get("model")
    if not isinstance(model, str) or "/" not in model.strip("/"):
        raise SystemExit(f"{path}: model {model!r} is not an OpenRouter model id (<org>/<name>)")
    if not isinstance(settings.get("n"), int) or settings["n"] < 1 or not isinstance(settings.get("tasks"), list):
        raise SystemExit(f"{path}: needs n (a positive integer) and tasks (a list)")


def load_teacher(completions_path: Path, tasks: str = "hand-train", settings_path: Path | None = None,
                 thinking: bool = False) -> Intake:
    """One teacher file, for the SFT arm only. See the module docstring for the schema."""
    taskset = load_train_set(tasks)
    hand_heldout = set(hand_splits()["heldout"])
    held_families = heldout_families()
    refs = reference_hashes(taskset)
    settings, settings_file = read_settings(completions_path, settings_path)
    check_teacher_settings(settings, settings_file, taskset)
    source_want = f"model:{settings['model']}"
    seen_ids, seen_slots = set(), set()
    out = Intake(taskset, origin="teacher")
    providers, usage = Counter(), Counter()
    for n, c in answers.records(completions_path):
        task_id, source = c.get("task"), c.get("source")
        task = check_item(n, c, taskset, hand_heldout, held_families)
        if source != source_want:
            raise SystemExit(f"line {n}: source {source!r} is not {source_want}, the teacher settings' model")
        if task_id not in settings["tasks"]:
            raise SystemExit(f"line {n}: task {task_id} was not in the teacher run")
        present = [k for k in TEACHER_REFUSED_FIELDS if k in c]
        if present:
            raise SystemExit(f"line {n}: a teacher record carries {present}; token ids belong to the base model's "
                             "vLLM samples, which go in --completions")
        cid = c.get("completion_id")
        if not isinstance(cid, str) or not cid:
            raise SystemExit(f"line {n}: no completion_id")
        if cid in seen_ids:
            raise SystemExit(f"line {n}: completion_id {cid} appears twice")
        seen_ids.add(cid)
        idx = c.get("sample_index")
        if not isinstance(idx, int) or not 0 <= idx < settings["n"]:
            raise SystemExit(f"line {n}: sample_index {idx!r} is not in 0..{settings['n'] - 1}")
        if (task_id, idx) in seen_slots:
            raise SystemExit(f"line {n}: sample slot {task_id} #{idx} from {source} appears twice")
        seen_slots.add((task_id, idx))
        for k in ("request_seed", "reasoning_chars"):
            if k in c and (not isinstance(c[k], int) or isinstance(c[k], bool)):
                raise SystemExit(f"line {n}: {k} {c[k]!r} is not an integer")
        provider, use = c.get("provider"), c.get("usage")
        if not isinstance(provider, str) or not provider.strip():
            raise SystemExit(f"line {n}: no provider; every teacher answer names the OpenRouter provider that served it")
        if not isinstance(use, dict) or not all(isinstance(use.get(k), int) for k in ("prompt_tokens",
                                                                                      "completion_tokens")):
            raise SystemExit(f"line {n}: no OpenRouter usage block with integer prompt_tokens and completion_tokens")
        providers[provider] += 1
        for k in ("prompt_tokens", "completion_tokens"):
            usage[k] += use[k]
        if isinstance(use.get("cost"), (int, float)) and not isinstance(use["cost"], bool):
            usage["cost"] += use["cost"]
        else:
            usage["answers_without_cost"] += 1
        out.received.add((task_id, idx))
        msg = c.get("message")
        cut_without_content = (isinstance(msg, dict) and msg.get("content") is None
                               and c.get("finish_reason") in CUT_FINISH_REASONS)  # billed, kept, dropped below
        if not isinstance(msg, dict) or msg.get("role") != "assistant" or not (
                isinstance(msg.get("content"), str) or cut_without_content):
            raise SystemExit(f"line {n}: message must be an assistant turn with string content")
        entry = {"completion_id": cid, "task": task_id, "source": source, "slot": idx, "provider": provider,
                 **{k: c[k] for k in ("request_seed", "reasoning_chars") if k in c},
                 "reasoning_fields_dropped": sorted(k for k in TEACHER_REASONING_KEYS if msg.get(k))}
        if c.get("finish_reason") != "stop":
            status = "dropped_truncated" if c.get("finish_reason") in CUT_FINISH_REASONS else "dropped_finish_reason"
            out.manifest.append({**entry, "status": status, "finish_reason": c.get("finish_reason"), "reward": None})
            continue
        if thinking:
            score_answer(out, n, task, "model", entry, msg, refs, thinking, use["completion_tokens"])
            continue
        text, removed, problem = strip_reasoning(msg["content"])
        if text is None:
            out.manifest.append({**entry, "status": f"dropped_{problem}", "reward": None})
            continue
        entry["content_chars_stripped"] = removed
        score_into(out, n, task, "model", entry, {"role": "assistant", "content": text}, refs)
    out.requested = [(t, i) for t in settings["tasks"] for i in range(settings["n"])]
    out.run = {"origin": "teacher", "completions_file": str(completions_path),
               "completions_sha256": answers.file_sha256(completions_path), "settings_file": str(settings_file),
               "settings_sha256": answers.file_sha256(settings_file), "api": settings["api"], "model": settings["model"],
               "n": settings["n"], "providers": dict(sorted(providers.items())),
               "usage": {**usage, "cost": usage["cost"] if not usage["answers_without_cost"] else None},
               "thinking": thinking,
               **{k: settings.get(k) for k in ("temperature", "top_p", "max_tokens", "taskset_digest",
                                               "prompt_version")}}
    return out


def producer_problems(intake: Intake) -> list[str]:
    """Why a teacher file's producer run is not known complete: its summary.json (beside the file) is missing, says the
    run stopped early, does not list this model or has requests outstanding or paid and unanswered, or slots the
    settings asked for are missing from the file. Empty for a complete run."""
    summary_path = Path(intake.run["completions_file"]).parent / "summary.json"
    if not summary_path.is_file():
        return [f"no {summary_path} (the producer writes it when its run ends)"]
    summary = json.loads(summary_path.read_text())
    problems = []
    if summary.get("stopped_early") is not None:
        problems.append(f"the producer run stopped early: {summary['stopped_early']!r}")
    entry = next((m for m in summary.get("models", []) if m.get("model") == intake.run.get("model")), None)
    if entry is None:
        problems.append(f"{summary_path} does not list {intake.run.get('model')}")
    elif entry.get("outstanding_requests") or entry.get("paid_unanswered"):
        problems.append(f"{len(entry.get('outstanding_requests') or [])} requests outstanding and "
                        f"{len(entry.get('paid_unanswered') or [])} paid but unanswered")
    if intake.missing:
        problems.append(f"{len(intake.missing)} of {len(intake.requested)} requested slots missing")
    return problems


def slot_counts(intake: Intake) -> dict:
    """Every requested slot accounted for: received (scored, truncated, unscored) or missing."""
    statuses = Counter(m["status"] for m in intake.manifest)
    prompts = len({t for t, _ in intake.requested})
    return {"prompts": prompts, "requested_slots": len(intake.requested),
            "completions_per_prompt": intake.run.get("n"), "received": len(intake.received),
            "missing": len(intake.missing), "missing_slots": [f"{t}#{i}" for t, i in intake.missing],
            "scored": len(intake.scored), "truncated": statuses.get("dropped_truncated", 0),
            "no_token_ids": statuses.get("dropped_no_token_ids", 0),
            "unscored": statuses.get("unscored", 0), "verdicts": dict(sorted(statuses.items()))}


def distinct_accuracies(items) -> int:
    """How many different check accuracies (passed / total) the designs that RAN reached; compile failures and other
    non-running designs do not count, so one compile failure beside one full pass is 1, not 2."""
    return len({x["passed"] / x["total"] for x in items if x["status"] == "ran" and x["total"]})


def by_task(intake: Intake) -> dict:
    out = defaultdict(list)
    for x in intake.scored:
        out[x["task"]].append(x)
    return out


def cap_family_share(items: list, family_of, drop_key, share: float | None) -> tuple[list, dict]:
    """Drop items until no family holds more than `share` of what is left. From the largest family the item with the
    largest drop_key goes first. Deterministic; refuses a cap that cannot be met with the families present."""
    if share is None:
        return items, {}
    if not 0 < share <= 1:
        raise SystemExit(f"--max-family-share {share} is not in (0, 1]")
    families = {family_of(x) for x in items}
    if items and len(families) * share < 1:
        raise SystemExit(f"--max-family-share {share} needs at least {int(-(-1 // share))} families; "
                         f"{len(families)} present ({sorted(families)})")
    kept = list(items)
    dropped = Counter()
    while kept:
        counts = Counter(family_of(x) for x in kept)
        fam, top = max(counts.items(), key=lambda kv: (kv[1], kv[0]))
        if top <= share * len(kept):
            break
        victim = max((x for x in kept if family_of(x) == fam), key=drop_key)
        kept.remove(victim)
        dropped[fam] += 1
    return kept, dict(dropped)


def sizing(rows: int, rows_per_step: int, passes=(2, 3), saves=7) -> dict:
    """Optimizer steps from the rows written (dataloader_drop_last: a partial last batch is dropped), for 2 and 3
    passes, with save_steps giving 6-8 saves."""
    per_pass = rows // rows_per_step
    out = {"rows": rows, "rows_per_step": rows_per_step, "steps_per_pass": per_pass}
    for p in passes:
        steps = per_pass * p
        # the save interval whose count of saves is nearest `saves` without passing 8, the configs' save_total_limit
        # (6-8 once a run has 42 steps or more)
        save = min((k for k in range(1, steps + 1) if steps // k <= MAX_SAVES),
                   key=lambda k: (abs(steps // k - saves), k)) if steps else 0
        out[f"{p}_passes"] = {"max_steps": steps, "save_steps": save, "saves": steps // save if save else 0,
                              "cli": f"--max_steps={steps} --save_steps={save}"}
    if per_pass == 0:
        out["warning"] = f"fewer than {rows_per_step} rows: not one optimizer step"
    return out


def base_summary(intake: Intake) -> dict:
    t = intake.taskset
    return {"prompt_version": PROMPT_VERSION, "provenance": score.provenance(), "taskset": t.name,
            "taskset_role": t.role, "taskset_digest": t.digest, "run": intake.run, "slots": slot_counts(intake)}
