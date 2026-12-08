#!/usr/bin/env python3
"""Frozen eval settings: the official eval runs only with settings chosen beforehand on the dev set.

eval/FROZEN_SETTINGS.json holds the settings chosen on dev: prompt version, n, max_tokens, thinking and its
chat_template_kwargs, temperature, top_p, top_k, min_p and repetition_penalty. Seeds and the model and its revision
are not restricted: judges run the same command on the base and on our model with their own seeds and fresh draws;
both are recorded in eval/RUNS.jsonl and nothing is checked about them. A run is official if its task set has role "eval" (the split in its manifest header, whatever the
folder is called) or it is run with --used-for official. An official run is sampled and scored only if the file
exists, is committed with no uncommitted change, says "frozen": true, and the run's settings equal it on every key in
EXACT. The committed file starts as
a template with "frozen": false, so every official run is refused until the lead freezes it. Dev, val, eval-params and
hand-heldout runs need no frozen file. Each official run's log line in eval/RUNS.jsonl carries the file's sha256.

Settings are chosen on dev only (owner rule): the file is written from a dev run that actually returned its answers:
its settings say role "dev", name the dev set registered in isolation_sets.json at its current digest and its whole
task list, and the answers file beside them holds one answer of this run for every slot. Then it is committed before
the first official run:

  python3 -m eval.frozen --from data/eval/dev-1234.jsonl.settings.json
"""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eval import answers  # noqa: E402
import isolation  # noqa: E402
from tasksets import load_taskset  # noqa: E402

FROZEN = Path(__file__).resolve().parent / "FROZEN_SETTINGS.json"
SETTINGS_SUFFIX = ".settings.json"
ATTESTATION = ROOT / ".committed.json"  # written by the launcher into an exported checkout; see committed_clean
OFFICIAL_ROLE = "eval"  # the role tasksets.load_taskset reads from the manifest header
SOURCE_ROLE = "dev"  # the only role settings may be chosen on
EXACT = ("prompt_version", "n", "max_tokens", "thinking", "chat_template_kwargs", "temperature", "top_p", "top_k",
         "min_p", "repetition_penalty")


def is_official(role: str, used_for: str) -> bool:
    return role == OFFICIAL_ROLE or used_for == "official"


def in_git_work_tree(folder: Path) -> bool:
    try:
        run = subprocess.run(["git", "-C", str(folder), "rev-parse", "--is-inside-work-tree"], capture_output=True,
                             text=True)
    except FileNotFoundError:  # no git: an exported checkout in a container
        return False
    return run.returncode == 0 and run.stdout.strip() == "true"


def committed_clean(path: Path) -> bool:
    """Whether ``path`` is tracked by git with no uncommitted change. Outside a git work tree (an export mounted in a
    rented container) the answer comes from ATTESTATION, which the launcher writes on its own machine from git before
    renting (chip/paid_preflight.attest_committed): the file must be listed there with its current sha256."""
    path = Path(path)
    if not in_git_work_tree(path.parent):
        return attested(path)
    folder = str(path.parent)
    tracked = subprocess.run(["git", "-C", folder, "ls-files", "--error-unmatch", path.name], capture_output=True)
    status = subprocess.run(["git", "-C", folder, "status", "--porcelain", "--", path.name], capture_output=True,
                            text=True)
    return tracked.returncode == 0 and status.returncode == 0 and not status.stdout.strip()


def attested(path: Path) -> bool:
    """Whether ATTESTATION lists ``path`` (relative to this checkout) at its current sha256."""
    try:
        rel = str(Path(path).resolve().relative_to(ROOT.resolve()))
        files = json.loads(ATTESTATION.read_text())["files"]
    except (ValueError, OSError, KeyError):
        return False
    return files.get(rel) == hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(settings: dict, role: str, used_for: str, path: Path | None = None,
          registry: Path | None = None) -> str | None:
    """None for a run that is not official; for an official run the frozen file's sha256, or SystemExit. role is the
    task set's role; path defaults to FROZEN and registry to isolation.REGISTRY, read at call time. The frozen file
    must still name the registered dev set's current digest."""
    if not is_official(role, used_for):
        return None
    path = FROZEN if path is None else path
    if not path.exists():
        raise SystemExit(f"official eval refused: {path} does not exist (freeze the settings on dev first)")
    if not committed_clean(path):
        raise SystemExit(f"official eval refused: {path} is not committed or has uncommitted changes")
    frozen = json.loads(path.read_text())
    if frozen.get("frozen") is not True:
        raise SystemExit(f"official eval refused: {path} is not frozen yet (a template until the lead freezes it "
                         "from a dev run with python3 -m eval.frozen)")
    dev = registered_dev_set(isolation.REGISTRY if registry is None else registry)
    if frozen.get("dev_taskset_digest") != dev.digest:
        raise SystemExit(f"official eval refused: {path} was frozen on another version of the dev set than "
                         f"{dev.name} (digest {dev.digest[:16]}); freeze again on the current dev set")
    problems = [f"{k}: run {settings.get(k)!r}, frozen {frozen.get(k)!r}" for k in EXACT
                if k not in frozen or settings.get(k) != frozen[k]]
    if problems:
        raise SystemExit("official eval refused, settings differ from the frozen ones: " + "; ".join(problems))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def registered_dev_set(registry: Path):
    """The dev set the registry names, loaded; SystemExit unless there is exactly one and it loads with role dev."""
    names = [name for role, name, _ in isolation.roster(json.loads(registry.read_text())) if role == SOURCE_ROLE]
    if len(names) != 1:
        raise SystemExit(f"{registry.name} registers {len(names)} dev sets; settings are chosen on exactly one")
    try:
        taskset = load_taskset(names[0])
    except ValueError as e:
        raise SystemExit(f"the dev set {names[0]} does not load ({e})") from None
    if taskset.role != SOURCE_ROLE:
        raise SystemExit(f"the registered dev set {names[0]} loads with role {taskset.role!r}")
    return taskset


def verify_dev_run(source: Path, registry: Path) -> tuple[dict, Path]:
    """(settings, answers path) of a registered dev run that returned an answer for every slot; SystemExit
    otherwise."""
    settings = json.loads(source.read_text())
    if settings.get("role") != SOURCE_ROLE:
        raise SystemExit(f"{source} is a {settings.get('role')!r} run; settings are chosen on {SOURCE_ROLE} only")
    missing = [k for k in (*EXACT, "taskset", "taskset_digest", "tasks", "seed", "model") if k not in settings]
    if missing:
        raise SystemExit(f"{source} lacks {missing}")
    if type(settings["n"]) is not int or settings["n"] < 1:
        raise SystemExit(f"{source}: n must be a positive integer")
    taskset = registered_dev_set(registry)
    name = settings["taskset"]
    if name != taskset.name:
        raise SystemExit(f"{source}: task set {name!r} is not the dev set registered in {registry.name}")
    if settings["taskset_digest"] != taskset.digest or settings["tasks"] != taskset.ids:
        raise SystemExit(f"{source}: the run covers another version or part of {name}")
    if not str(source).endswith(SETTINGS_SUFFIX):
        raise SystemExit(f"{source}: not a sampler settings file (<answers>{SETTINGS_SUFFIX})")
    answers_path = Path(str(source)[:-len(SETTINGS_SUFFIX)])
    if not answers_path.is_file():
        raise SystemExit(f"{source}: no answers file {answers_path.name} beside it; the dev run returned nothing")
    answered = answers.answered_slots(answers_path, settings, taskset)
    want = len(taskset.ids) * settings["n"]
    if len(answered) != want:
        raise SystemExit(f"{answers_path}: {len(answered)} of {want} slots answered; finish the dev run first")
    return settings, answers_path


def freeze(source: Path, out: Path, registry: Path = isolation.REGISTRY) -> None:
    """Write the frozen settings file from a verified dev run."""
    settings, answers_path = verify_dev_run(source, registry)
    frozen = {"frozen": True} | {k: settings[k] for k in EXACT} | {
        "frozen_from": str(source), "dev_taskset_digest": settings["taskset_digest"],
        "dev_answers_sha256": answers.file_sha256(answers_path)}
    out.write_text(json.dumps(frozen, indent=2) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--from", dest="source", type=Path, required=True, help="a dev run's .settings.json")
    ap.add_argument("--out", type=Path, default=FROZEN)
    args = ap.parse_args(argv)
    freeze(args.source, args.out)
    print(f"wrote {args.out}; commit it before the first official run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
