"""Task sets: the hand-written tasks (splits.json) or a folder written by generate.py, as one verified list of tasks.
The one loader for sampling, scoring, overlap.py, funcdedupe.py and isolation.py.

    load_taskset("hand-train")       # the 16 hand-written training tasks
    load_taskset("hand-heldout")     # the 7 hand-written held-out tasks: the only human-written eval
    load_taskset("items/fresh-1234") # a generate.py output folder (manifest.jsonl lists the kept items)

A generated folder must hold exactly the items its manifest lists, each with exactly the files generate.py writes,
and parameters that are a draw of its family in its role's region (shape and dimensions checked before anything is
built from them).
Every manifest row must be unique, match the header's kept count, carry the identity of its family and parameters,
and agree with the item's item.json (family, parameters, checks, constant ceiling) and meta.json (id, family, check
count); every family must be one vgen registers. Every task's spec.md, tb.v and vectors.hex must match the sha256 in its
meta.json. The set's digest covers each task's id, those three hashes, its ref.v, its meta.json (scoring metadata and
reward ceiling) and its item.json: two runs with the same digest saw the same prompts, benches and references.

Roles: "train" and "hand-train" may feed training rows; "eval", "val", "eval-params" and "hand-heldout" may be
evaluated. "dev" (held-out families, the retired official draw) only chooses max_tokens, prompt wording and thinking
on/off. "val" (validation families: neither trained on nor in the official eval) is the only set training decisions
such as the checkpoint pick and KL use. "eval-params" (training families at held-out sizes) is a diagnostic, never a
headline number. Each family's split comes from operations.json.

read_generated and read_manifest load without the role check, so isolation.py can report a set in the wrong role, an
interrupted folder (read_generated(..., partial=True), never accepted as a complete set) or an archived manifest.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from vgen.families import FAMILIES, OPERATION, OPERATIONS, SPLIT, Refused, validate_params
from vgen.items import identity

ROOT = Path(__file__).resolve().parent
HAND = {"hand-train": "train", "hand-heldout": "heldout"}
SPLIT_ROLE = {"train": "train", "eval": "eval", "dev": "dev", "val": "val", "eval-params": "eval-params"}
TRAIN_ROLES = frozenset({"train", "hand-train"})
EVAL_ROLES = frozenset({"eval", "dev", "val", "eval-params", "hand-heldout"})
ROLE_FAMILY_SPLIT = {"train": "train", "eval": "eval", "dev": "eval", "val": "val", "eval-params": "train",
                     "hand-train": "train", "hand-heldout": "eval"}
HASHED = ("spec.md", "tb.v", "vectors.hex")
ITEM_FILES = frozenset({"item.json", "meta.json", "ref.v", "spec.md", "tb.v", "vectors.hex"})
FOLDER_FILES = frozenset({"manifest.jsonl", "rejected.jsonl"})
HAND_OPERATION = {task: op for op, row in OPERATIONS.items() for task in row["hand_tasks"]}
# The parameter region each set role is drawn from (generate.py draws and rebuilds with the same map).
ROLE_REGION = {"train": "train", "eval": "eval", "dev": "eval", "val": "eval", "eval-params": "eval"}


@dataclass(frozen=True)
class Task:
    id: str
    dir: Path
    family: str
    module: str
    kind: str
    spec_sha256: str
    params: str = ""  # canonical JSON of the generator parameters; "" for a hand-written task
    operation: str = ""

    @property
    def rel_dir(self) -> str:
        return display_path(self.dir)


@dataclass(frozen=True)
class Listed:
    """A manifest row without its files (an archived manifest): enough for identity and operation checks."""

    id: str
    family: str
    params: str
    operation: str


@dataclass(frozen=True)
class TaskSet:
    name: str
    role: str
    tasks: tuple
    digest: str
    complete: bool = True  # False only for a folder read with partial=True (no manifest: an interrupted run)

    @property
    def ids(self) -> list[str]:
        return [t.id for t in self.tasks]

    def get(self, task_id: str) -> Task | None:
        return next((t for t in self.tasks if t.id == task_id), None)


def display_path(path: Path) -> str:
    """Relative to this folder when inside it (so records stay portable), else absolute."""
    path = Path(path).resolve()
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def resolve_dir(path: str | Path) -> Path:
    """A path as given (absolute or relative to the working directory), else relative to this folder."""
    p = Path(path)
    if not p.is_absolute() and not p.exists() and (ROOT / p).exists():
        p = ROOT / p
    return p.resolve()


def resolve_recorded(path: str) -> Path:
    """A path written by display_path (relative to this folder, or absolute), whatever the working directory."""
    return (ROOT / path).resolve()


def hand_splits() -> dict:
    return json.loads((ROOT / "splits.json").read_text())


def heldout_families() -> set[str]:
    """Every family that may never enter training: vgen's eval and val families and those of the hand held-out
    tasks."""
    held = {name for name, split in SPLIT.items() if split != "train"}
    for task_id in hand_splits()["heldout"]:
        held.add(json.loads((ROOT / "tasks" / task_id / "meta.json").read_text())["family"])
    return held


def canonical(params) -> str:
    return json.dumps(params, sort_keys=True)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(manifest: Path) -> tuple[dict, list[dict]]:
    """A generate.py manifest's header and rows; ValueError on a missing header, a malformed or duplicate row, a row
    whose id is not the identity of its family and parameters, an unknown family or a kept count that disagrees."""
    lines = [json.loads(line) for line in manifest.read_text().splitlines() if line.strip()]
    if not lines or "split" not in lines[0] or "id" in lines[0]:
        raise ValueError(f"{manifest}: no generate.py header row")
    header, rows = lines[0], lines[1:]
    if SPLIT_ROLE.get(header["split"]) is None:
        raise ValueError(f"{manifest}: unknown split {header['split']!r} in the header")
    seen = set()
    for row in rows:
        if not {"id", "family", "params"} <= row.keys():
            raise ValueError(f"{manifest}: row {row.get('id')!r} lacks id, family or params")
        if row["id"] in seen:
            raise ValueError(f"{manifest}: row {row['id']} is listed twice")
        seen.add(row["id"])
        if row["family"] not in FAMILIES:
            raise ValueError(f"{manifest}: row {row['id']} has family {row['family']!r}, which vgen does not register")
        if identity(row["family"], row["params"]) != row["id"]:
            raise ValueError(f"{manifest}: row {row['id']} is not the identity of its family and parameters")
    if header.get("kept") != len(rows):
        raise ValueError(f"{manifest}: header says kept {header.get('kept')!r}, the manifest lists {len(rows)} rows")
    if not rows:
        raise ValueError(f"{manifest} lists no item")
    return header, rows


def read_manifest(manifest: Path) -> tuple[str, list[Listed]]:
    """An archived manifest without its folder: (header role, verified rows)."""
    header, rows = read_rows(manifest)
    return SPLIT_ROLE[header["split"]], [
        Listed(r["id"], r["family"], canonical(r["params"]), OPERATION[r["family"]]) for r in rows
    ]


def verify_hashes(d: Path, meta: dict) -> None:
    for name in HASHED:
        want = meta.get("sha256", {}).get(name)
        if want is None or sha256_file(d / name) != want:
            raise ValueError(f"{d}/{name} does not match the sha256 in meta.json (edited or stale)")


def load_task(task_id: str, d: Path) -> Task:
    """A hand-written task: tasks/<id>, its operation from operations.json's hand_tasks."""
    meta = json.loads((d / "meta.json").read_text())
    if meta.get("id") != task_id:
        raise ValueError(f"{d}/meta.json has id {meta.get('id')!r}, expected {task_id!r}")
    if task_id not in HAND_OPERATION:
        raise ValueError(f"{task_id}: no operation in operations.json lists this hand task")
    verify_hashes(d, meta)
    return Task(task_id, d.resolve(), meta["family"], meta["module"], meta["kind"], meta["sha256"]["spec.md"],
                "", HAND_OPERATION[task_id])


def load_item(d: Path, row: dict | None) -> Task:
    """A generated item directory, reconciled with its manifest row (None for a folder without a manifest)."""
    files = {p.name for p in d.iterdir()}
    if files != ITEM_FILES:
        raise ValueError(f"{d}: holds {sorted(files ^ ITEM_FILES)} beyond or short of {sorted(ITEM_FILES)}")
    info = json.loads((d / "item.json").read_text())
    meta = json.loads((d / "meta.json").read_text())
    family, params = info.get("family"), info.get("params")
    if family not in FAMILIES:
        raise ValueError(f"{d}: family {family!r} is not one vgen registers")
    if not (info.get("id") == meta.get("id") == d.name == identity(family, params)):
        raise ValueError(f"{d}: item.json, meta.json, the folder name and the identity of family {family} and its "
                         "parameters disagree")
    if meta.get("family") != family or meta.get("module") != info.get("module"):
        raise ValueError(f"{d}: meta.json and item.json disagree on family or module")
    checks = info.get("checks", {})
    if checks.get("checks") != meta.get("checks"):
        raise ValueError(f"{d}: item.json records {checks.get('checks')} checks, meta.json {meta.get('checks')}")
    ceiling = meta.get("constant_ceiling_checks")
    if not (type(ceiling) is int and 0 <= ceiling <= meta["checks"]
            and checks.get("constant_ceiling") == round(ceiling / meta["checks"], 4)):
        raise ValueError(f"{d}: meta.json constant_ceiling_checks {ceiling!r} disagrees with the item report's "
                         f"constant_ceiling {checks.get('constant_ceiling')!r} over {meta['checks']} checks")
    if row is not None:
        recorded = {k: v for k, v in row.items() if k not in ("id", "family", "params")}
        if (row["family"], canonical(row["params"])) != (family, canonical(params)) or recorded != checks:
            raise ValueError(f"{d}: the manifest row and item.json disagree (family, parameters, checks or ceiling)")
    verify_hashes(d, meta)
    return Task(d.name, d.resolve(), family, meta["module"], meta["kind"], meta["sha256"]["spec.md"],
                canonical(params), OPERATION[family])


def digest_of(tasks, header: dict | None) -> str:
    """The set's digest: its manifest header (role, seed and the rest; None for a folder read without one) and, per
    task, its id, the hashes of spec.md, tb.v and vectors.hex, and of ref.v, meta.json and item.json."""
    rows = []
    for t in tasks:
        sha = json.loads((t.dir / "meta.json").read_text())["sha256"]
        extra = [sha256_file(t.dir / name) for name in ("ref.v", "meta.json", "item.json") if (t.dir / name).is_file()]
        rows.append([t.id, sha["spec.md"], sha["tb.v"], sha["vectors.hex"], *extra])
    body = {"header": header, "items": sorted(rows)}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read_generated(spec: str | Path, partial: bool = False) -> TaskSet:
    """A generate.py folder, verified, without the role check. With partial=True a folder without a manifest (an
    interrupted run) loads as an incomplete set of role "train" if every item is a training family's, else "eval";
    a folder with a manifest never loads as partial."""
    folder = resolve_dir(spec)
    if not folder.is_dir():
        raise ValueError(f"{spec}: no such folder (and not hand-train or hand-heldout)")
    manifest = folder / "manifest.jsonl"
    subdirs = {p.name for p in folder.iterdir() if p.is_dir()}
    stray = {p.name for p in folder.iterdir() if not p.is_dir()} - FOLDER_FILES
    if stray:
        raise ValueError(f"{folder}: unexpected files {sorted(stray)}")
    if manifest.is_file():
        header, rows = read_rows(manifest)
        listed = {r["id"] for r in rows}
        if listed != subdirs:
            raise ValueError(f"{manifest}: lists {len(listed)} items, the folder holds {len(subdirs)} "
                             f"({len(listed - subdirs)} missing, {len(subdirs - listed)} unlisted)")
        tasks = [load_item(folder / r["id"], r) for r in rows]
        role, complete = SPLIT_ROLE[header["split"]], True
    elif partial:
        tasks = [load_item(folder / name, None) for name in sorted(subdirs)]
        if not tasks:
            raise ValueError(f"{folder}: holds no item")
        role = "train" if all(SPLIT[t.family] == "train" for t in tasks) else "eval"
        complete = False
    else:
        raise ValueError(f"{spec}: no manifest.jsonl, so not a complete generate.py set (an interrupted run, or not "
                         "a generate.py folder); finish or regenerate it")
    for t in tasks:
        if OPERATIONS[t.operation]["split"] != ROLE_FAMILY_SPLIT[role]:
            continue  # a family in the wrong role: role_problems names it
        try:
            validate_params(FAMILIES[t.family], json.loads(t.params), ROLE_REGION[role])
        except Refused:
            pass  # a well-formed draw the family now refuses: isolation.py reports it and fails the run
        except ValueError as e:
            raise ValueError(f"{folder / t.id}: parameters outside the {ROLE_REGION[role]} region of a {role} set "
                             f"({e})") from None
    return TaskSet(display_path(folder), role, tuple(tasks), digest_of(tasks, header if complete else None), complete)


def role_problems(taskset: TaskSet, role: str) -> list[str]:
    """Every task whose family's split does not belong in a set of ``role``."""
    want = ROLE_FAMILY_SPLIT[role]
    return [f"{t.id}: family {t.family} (operation {t.operation}, split {OPERATIONS[t.operation]['split']}) does not "
            f"belong in a {role} set" for t in taskset.tasks if OPERATIONS[t.operation]["split"] != want]


def load_taskset(spec: str) -> TaskSet:
    """Load and verify a complete task set; ValueError on any integrity problem or a family in the wrong role."""
    if spec in HAND:
        tasks = [load_task(t, ROOT / "tasks" / t) for t in hand_splits()[HAND[spec]]]
        taskset = TaskSet(spec, spec, tuple(tasks), digest_of(tasks, {"hand": spec, "tasks": [t.id for t in tasks]}))
    else:
        taskset = read_generated(spec)
    ids = taskset.ids
    if len(set(ids)) != len(ids):
        raise ValueError(f"{spec}: duplicate task ids")
    problems = role_problems(taskset, taskset.role)
    if problems:
        raise ValueError(f"{spec}: {len(problems)} items in the wrong role, e.g. {problems[0]}. A set whose families "
                         "moved split must be regenerated (generate.py --split <role> --from-manifest <manifest>)")
    return taskset
