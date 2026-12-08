#!/usr/bin/env python3
"""Generate fresh, simulator-checked Verilog task items.

    python3 generate.py --split eval --seed 5 --n 200 --out items/eval-seed5 \
        --exclude-manifest items/retired-0b63d4ba/eval-seed2.manifest.jsonl \
        --exclude-manifest items/retired-0b63d4ba/dev-seed3.manifest.jsonl \
        --exclude-manifest data/dev-source.manifest.jsonl

Splits (a family's split comes from the operation it computes, operations.json):
  train        training families, training parameter region (the training pool uses seed 1)
  eval         official held-out families only: no operation here is ever generated for training (the official set: seed 5)
  dev          held-out families, for choosing max_tokens, prompt wording and thinking on/off only; rebuilt from the
               identities of the retired sets (--from-manifest), never scored as a result
  val          validation families: never trained on and never in the official eval; checkpoint and KL decisions
               use only these (the validation set: seed 4)
  eval-params  training families in their held-out parameter region (reported separately: same circuits as
               training items at other sizes, so their specs are close to training specs by construction)
Fresh items of the same kind as the official set:

    python3 generate.py --split eval --seed <seed> --exclude-manifest items/eval-seed5/manifest.jsonl \
        --exclude-manifest items/val-seed4/manifest.jsonl --exclude-manifest data/dev-source.manifest.jsonl \
        --n 100 --out items/fresh-<seed>

--exclude-manifest M (repeatable) drops every canonical identity (family and parameters) listed in the saved manifest
M, all of its rows, and every reset twin of them (the same parameters with the other reset polarity), before any item
is built, so the fresh items share no circuit with the official, validation or development sets. After
generation the kept items are checked again against every excluded identity. They score with
`python3 -m eval.run_eval --tasks items/fresh-<seed> --model ... --seed <decoding seed>`.

Every item kept has passed the checks in vgen/items.py (reference passes, constants earn no credit, planted bugs are
caught). Each item directory holds spec.md, ref.v, tb.v, vectors.hex, meta.json and item.json, and scores with
`python3 score.py <item dir> <answer file>`. manifest.jsonl lists the kept items; rejected.jsonl says why the others
were dropped.

--n is the number of items kept: the run keeps the first n candidates in plan order that pass, replacing rejected
ones from further down the plan (at most --max-replacements, default max(10, n // 10)) or, with --from-manifest, from
the later rows; it exits non-zero if fewer than n pass. --from-manifest reads each source with the strict manifest
reader (tasksets.read_rows) and refuses a row it cannot rebuild for the split instead of skipping it; filter_manifest.py
makes the deliberate, logged removals first.

Each candidate is one forked process (at most --workers at a time, default min(cpus - 1, 4)) whose simulator runs stay
in the run's process group, where an external watchdog measures and kills them; at --item-timeout seconds (default
300) the worker and every process below it are killed. A
timeout, a worker killed by a signal, or a scorer that gives no verdict (unscored, as when the reference itself cannot
be simulated) is an infrastructure failure, never a rejection: the candidate runs again, and after INFRA_ATTEMPTS
failures the run stops non-zero with nothing recorded for it. A worker's scratch files live in its job directory.

The run works in <out>.staging under a lock (<out>.lock: a second run at the same --out is refused). done.jsonl is
appended once per finished candidate and never rewritten; a later line for an index supersedes an earlier one. A
resumed run (the same command, the same generator source) checks every recorded kept item against the plan's
identity at its index, its files and their recorded hashes and the strict item loader before counting it, and builds
again any that fail. The finished set is checked with the strict task-set loader (tasksets.load_taskset) before one
rename publishes it at <out>; a run stopped after the manifest is written, or after the rename, is completed by
running the command again. This script sets no memory limit of its own: run it under an external watchdog that kills
the process tree, as every run on the 16 GB development machine is.
"""

import argparse
import fcntl
import hashlib
import json
import math
import multiprocessing
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import score
import tasksets
from tasksets import ROLE_FAMILY_SPLIT, ROLE_REGION
from vgen.families import FAMILIES, SPLIT, build_item, draw_params, is_admissible, validate_params
from vgen.items import BuildRefused, InfraFailure, check_item, identity, item_files, item_rng, twin_key, write_dir
from vgen.machines import hand_goldens_digest

ROOT = Path(__file__).resolve().parent
# Seconds one candidate may take. Items finish in seconds (the slowest measured, a traffic controller, in 1.2 s) and
# every simulator call inside one has its own 30 s limits, so a worker still running at 300 s is stuck; a timeout is
# retried, not held against the item.
ITEM_DEADLINE_S = 300.0
INFRA_ATTEMPTS = 3  # tries per candidate before an infrastructure failure stops the run
# The source a run's items depend on: a resumed run must use the same.
GENERATOR_SOURCES = ("generate.py", "gen_bench.py", "score.py", "benchlib.py", "operations.json", "splits.json", "vgen")


def eligible(split: str) -> list[str]:
    return sorted(name for name in FAMILIES if SPLIT[name] == ROLE_FAMILY_SPLIT[split])


def plan(
    split: str, seed: int, n: int, families: list[str], exclude: frozenset = frozenset()
) -> list[tuple[int, str, dict]]:
    """(index, family, params) for up to n distinct items whose identity and reset-twin key (twin_key) are not in
    ``exclude``, round-robin over families; stops when the space runs dry. Checked before any item is built, so an
    excluded set's reset twins never take a place in the plan."""
    chosen, seen, index, misses = [], set(exclude), 0, 0
    while len(chosen) < n and misses < 200 * len(families):
        name = families[index % len(families)]
        params = draw_params(FAMILIES[name], item_rng(split, seed, index, "params"), ROLE_REGION[split])
        key = identity(name, params)
        if key in seen or twin_key(name, params) in exclude or not is_admissible(FAMILIES[name], params):
            misses += 1
        else:
            seen.add(key)
            chosen.append((index, name, params))
            misses = 0  # count consecutive repeats only, so a big pool does not stop early
        index += 1
    return chosen


def manifest_rows(path: Path) -> list:
    """The verified rows of a saved manifest (tasksets.read_rows: header, unique rows, identities, kept count)."""
    return tasksets.read_rows(path)[1]


def manifest_identities(path: Path) -> frozenset:
    """Every item identity a saved manifest lists."""
    return frozenset(r["id"] for r in manifest_rows(path))


def manifest_exclusions(path: Path) -> frozenset:
    """Every identity a saved manifest lists and the reset-twin key of each: what --exclude-manifest keeps out."""
    return frozenset(k for r in manifest_rows(path) for k in (r["id"], twin_key(r["family"], r["params"])))


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_sources(path: Path, header: dict, rows: list) -> None:
    """A manifest written by filter_manifest.py: every manifest its header lists, and the drop list it records, still
    have the recorded sha256, and every row's source names one of them, with that sha256, and a row there with the
    same identity. ValueError otherwise; nothing to check for a manifest without ``filtered_from``."""
    if "filtered_from" not in header:
        return
    sources, digests = {}, {}
    for entry in header["filtered_from"]:
        src = tasksets.resolve_recorded(entry["manifest"])
        if sha256_of(src) != entry["sha256"]:
            raise ValueError(f"{path}: source {entry['manifest']} changed since it was filtered (sha256 differs)")
        sources[entry["manifest"]], digests[entry["manifest"]] = manifest_rows(src), entry["sha256"]
    if "dropped_ids" in header:
        drop = header["dropped_ids"]
        listed_file = tasksets.resolve_recorded(drop["file"])
        if not listed_file.is_file() or sha256_of(listed_file) != drop["sha256"]:
            raise ValueError(f"{path}: drop list {drop['file']} is missing or changed since it was applied")
    for r in rows:
        src = r.get("source") or {}
        listed = sources.get(src.get("manifest"))
        at = src.get("row")
        if listed is None or src.get("sha256") != digests[src["manifest"]] or type(at) is not int \
                or not 1 <= at <= len(listed) or listed[at - 1]["id"] != r["id"]:
            raise ValueError(f"{path}: row {r['id']} has no verifiable source ({src})")


def replacement_budget(n: int) -> int:
    """Rejected draws a plain run may replace from further down the plan before it gives up."""
    return max(10, n // 10)


def default_workers() -> int:
    return max(1, min(multiprocessing.cpu_count() - 1, 4))


def generator_digest() -> str:
    """sha256 over GENERATOR_SOURCES (every file below a listed directory, __pycache__ aside)."""
    digest = hashlib.sha256()
    for name in GENERATOR_SOURCES:
        top = ROOT / name
        files = [top] if top.is_file() else sorted(p for p in top.rglob("*") if p.is_file() and p.suffix != ".pyc")
        for f in files:
            digest.update(str(f.relative_to(ROOT)).encode() + b"\0" + hashlib.sha256(f.read_bytes()).digest())
    return digest.hexdigest()


def file_hashes(d: Path) -> dict:
    return {p.name: sha256_of(p) for p in sorted(d.iterdir())}


def build_one(job: tuple):
    """Build and check one candidate (split, seed, index, family, params) in this process: (Item, kept). Raises
    BuildRefused for parameters past the machine or bench budgets, InfraFailure when the scorer gives no verdict."""
    split, seed, index, name, params = job
    item = build_item(
        FAMILIES[name], params, item_rng(split, seed, index, "surface"), item_rng(split, seed, index, "stimulus")
    )
    return item, check_item(item)


def _work(job: tuple, work: Path) -> None:
    """Worker body: keep every simulator run in the run's process group (where an external watchdog measures and
    kills it) and scratch files under ``work``/tmp, build and check one item, write its files (if kept) under
    ``work``/item, then ``work``/row.json last, so a row on disk means a finished job. BuildRefused is a rejection,
    InfraFailure a retry; any other error ends the worker with a traceback and stops the run."""
    score.share_process_group()
    (work / "tmp").mkdir()
    tempfile.tempdir = str(work / "tmp")
    _, _, _, name, params = job
    row = {"id": identity(name, params), "family": name, "params": params}
    try:
        item, ok = build_one(job)
        row.update(item.report)
        result = {"kept": ok, "row": row}
        if ok:
            write_dir(work / "item", item_files(item))
    except BuildRefused as e:
        row["rejected"] = f"build refused: {e}"[:500]
        result = {"kept": False, "row": row}
    except InfraFailure as e:
        result = {"infra": str(e)[:500]}
    tmp = work / "row.json.tmp"
    tmp.write_text(json.dumps(result, sort_keys=True))
    tmp.replace(work / "row.json")


def take_lock(path: Path) -> int:
    """An exclusive lock on ``path`` held until this process (and its forked workers) end; SystemExit if another
    process holds it."""
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        raise SystemExit(f"{path} is held: another generate.py run uses this --out; let it finish or stop it") from None
    return fd


def _remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def _write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    tmp.replace(path)


class Staging:
    """The run's working directory beside --out: run.json (the settings), done.jsonl (one line per finished candidate,
    appended, never rewritten), items/ (kept item directories) and work/ (jobs in flight). ``jobs`` is the run's plan;
    a recorded candidate whose identity is not the plan's at its index stops the run, and a recorded kept item whose
    directory, files or hashes do not check out is built again."""

    def __init__(self, out: Path, settings: dict, jobs: list):
        self.root = out.with_name(out.name + ".staging")
        self.items, self.work, self.done_path = self.root / "items", self.root / "work", self.root / "done.jsonl"
        for leftover in self.root.parent.glob(self.root.name + ".new-*"):  # a start cut short before its rename
            shutil.rmtree(leftover)
        if self.root.exists():
            try:
                saved = json.loads((self.root / "run.json").read_text())
            except (OSError, ValueError) as e:
                raise SystemExit(f"{self.root} has no readable run.json ({e}); inspect and remove it") from None
            if saved != settings:
                raise SystemExit(f"{self.root} holds a run with other settings ({saved}); remove it or use them")
            shutil.rmtree(self.work, ignore_errors=True)  # jobs an interruption cut short start again
            for name in tasksets.FOLDER_FILES:  # written just before a publication the run did not finish
                (self.items / name).unlink(missing_ok=True)
        else:
            # Built beside and renamed into place, so a stop leaves either no staging or one with its run.json.
            fresh = self.root.with_name(f"{self.root.name}.new-{os.getpid()}")
            (fresh / "items").mkdir(parents=True)
            _write_atomic(fresh / "run.json", json.dumps(settings, sort_keys=True))
            fresh.rename(self.root)
        self.work.mkdir(exist_ok=True)
        self.done, self.dropped = {}, []
        planned = {j[2]: identity(j[3], j[4]) for j in jobs}
        for entry in self._read_done():
            if planned.get(entry["index"]) != entry["id"]:
                raise SystemExit(f"{self.done_path}: candidate {entry['index']} is {entry['id']}, the plan has "
                                 f"{planned.get(entry['index'])}; remove {self.root} to start again")
            problem = self._check_kept(entry) if entry["kept"] else None
            if problem:
                self.dropped.append(f"{entry['id']}: {problem}")
                self.done.pop(entry["index"], None)
            else:
                self.done[entry["index"]] = entry
        listed = {d["id"] for d in self.done.values() if d["kept"]}
        for d in self.items.iterdir():
            if d.name not in listed:  # moved in just before a stop without its done line, or failed its check
                _remove(d)

    def _read_done(self) -> list:
        """Entries of done.jsonl in order. A last line cut short by a stop (no newline) is moved to done.jsonl.torn
        and its candidate runs again; any other malformed line stops the run."""
        if not self.done_path.exists():
            return []
        data = self.done_path.read_bytes()
        if data and not data.endswith(b"\n"):
            cut = data.rfind(b"\n") + 1
            with self.done_path.with_name("done.jsonl.torn").open("ab") as torn:
                torn.write(data[cut:] + b"\n")
            with self.done_path.open("r+b") as f:
                f.truncate(cut)
            data = data[:cut]
        entries = []
        for line_no, line in enumerate(data.decode(errors="replace").splitlines(), 1):
            try:
                entry = json.loads(line)
                if not (type(entry) is dict and type(entry["index"]) is int and type(entry["id"]) is str
                        and type(entry["kept"]) is bool and type(entry["row"]) is dict):
                    raise ValueError("not an index, id, kept, row record")
            except (ValueError, KeyError) as e:
                raise SystemExit(f"{self.done_path}:{line_no}: malformed progress line ({e}); the record of finished "
                                 f"candidates cannot be trusted, remove {self.root} to start again") from None
            entries.append(entry)
        return entries

    def _check_kept(self, entry: dict) -> str | None:
        """What is wrong with a recorded kept item's directory, or None."""
        d = self.items / entry["id"]
        if not d.is_dir():
            return "directory missing"
        if file_hashes(d) != entry.get("files"):
            return "files or hashes differ from the record"
        try:
            tasksets.load_item(d, entry["row"])
        except (ValueError, OSError, KeyError) as e:
            return f"fails the item loader: {e}"
        return None

    def record(self, index: int, kept: bool, row: dict) -> None:
        entry = {"index": index, "id": row["id"], "kept": kept, "row": row}
        if kept:
            entry["files"] = file_hashes(self.items / row["id"])
        with self.done_path.open("a") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
        self.done[index] = entry


def run_jobs(jobs: list, n: int, staging: Staging, workers: int, timeout: float) -> None:
    """Run ``jobs`` (candidates in plan order) until n are kept or none is left: one forked process per job, at most
    ``workers`` at once and never more than n minus kept in flight, so the kept items are the first n that pass in
    plan order whatever the timing. A job past ``timeout`` seconds, a worker killed by a signal or an unscored check
    is retried at the front of the queue, up to INFRA_ATTEMPTS tries. Results come back as files; the parent holds
    rows only."""
    ctx = multiprocessing.get_context("fork")
    running, todo = {}, [j for j in jobs if j[2] not in staging.done]
    failures = {}

    def kept_count():
        return sum(1 for d in staging.done.values() if d["kept"])

    def stop(message):
        for other, *_ in running.values():
            score.kill_tree(other.pid)
            other.join()
        raise SystemExit(message)

    while todo or running:
        while todo and len(running) < workers and kept_count() + len(running) < n:
            job = todo.pop(0)
            work = staging.work / str(job[2])
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir()
            proc = ctx.Process(target=_work, args=(job, work))
            proc.start()
            running[job[2]] = (proc, job, work, time.monotonic() + timeout)
        if not running:
            break
        time.sleep(0.2)
        for index, (proc, job, work, deadline) in list(running.items()):
            if proc.is_alive() and time.monotonic() < deadline:
                continue
            timed_out = proc.is_alive()
            if timed_out:
                score.kill_tree(proc.pid)
            proc.join()
            del running[index]
            result = work / "row.json"
            saved = json.loads(result.read_text()) if result.exists() and not timed_out else None
            if saved is None and not timed_out and proc.exitcode > 0:
                # A Python error in the generator is a bug, not a property of this item: stop the run.
                stop(f"worker for candidate {index} ({job[3]} {job[4]}) failed with exit code {proc.exitcode}; its "
                     f"traceback is above; finished candidates stay in {staging.root}")
            if saved is None or "infra" in saved:
                why = (f"no result within {timeout:g} s" if timed_out else saved["infra"] if saved
                       else f"worker killed by signal {-proc.exitcode} without a result")
                failures[index] = failures.get(index, 0) + 1
                shutil.rmtree(work, ignore_errors=True)
                print(f"candidate {index} ({job[3]}): infrastructure failure {failures[index]} of {INFRA_ATTEMPTS}: "
                      f"{why}", file=sys.stderr)
                if failures[index] >= INFRA_ATTEMPTS:
                    stop(f"candidate {index} ({job[3]} {job[4]}) failed {INFRA_ATTEMPTS} times for infrastructure "
                         f"reasons, last: {why}; nothing is recorded for it; finished candidates stay in "
                         f"{staging.root}, and the same command resumes once the cause is fixed")
                todo.insert(0, job)
                continue
            kept, row = saved["kept"], saved["row"]
            if kept:
                (work / "item").replace(staging.items / row["id"])
            staging.record(index, kept, row)
            shutil.rmtree(work, ignore_errors=True)


def rebuild_jobs(sources: list[Path], split: str, families: list[str], exclude: frozenset):
    """(drawn, row_sources) for --from-manifest: every row of every source, in order, read strictly. SystemExit on a
    duplicate identity, a row in an excluded manifest, a family not eligible for the split or parameters the split
    cannot draw; filter_manifest.py removes such rows deliberately, with a log, before a rebuild."""
    drawn, row_sources, seen = [], {}, set()
    for m in sources:
        try:
            header, rows = tasksets.read_rows(m)
            verify_sources(m, header, rows)
        except (OSError, ValueError, KeyError, TypeError) as e:
            sys.exit(f"cannot read source manifest {m}: {e}")
        for r in rows:
            where = f"source manifest {m} row {r['id']} ({r['family']})"
            if r["id"] in seen:
                sys.exit(f"{where} is listed twice across the source manifests")
            if r["id"] in exclude or twin_key(r["family"], r["params"]) in exclude:
                sys.exit(f"{where} is in an excluded manifest, or a reset twin of one of its items")
            if r["family"] not in families:
                sys.exit(f"{where}: family not eligible for split {split}; drop it with filter_manifest.py first")
            try:
                # Rebuilt parameters must be ones this split could draw: a held-size item must not enter train,
                # and a hand-edited row must not reach a family's build with parameters it never bounds.
                validate_params(FAMILIES[r["family"]], r["params"], ROLE_REGION[split])
            except ValueError as e:
                sys.exit(f"{where} cannot be rebuilt for split {split}: {e}")
            seen.add(r["id"])
            if "source" in r:
                row_sources[r["id"]] = r["source"]
            drawn.append((len(drawn), r["family"], r["params"]))
    return drawn, row_sources


def finish_publication(out: Path, settings: dict) -> bool:
    """True after removing the staging left by a run stopped between publishing ``out`` and cleaning up, when ``out``
    loads with the strict loader and records these settings; False when there is nothing of the kind to finish."""
    root = out.with_name(out.name + ".staging")
    if not root.is_dir() or (root / "items").exists():
        return False
    try:
        header = tasksets.read_rows(out / "manifest.jsonl")[0]
        tasksets.load_taskset(str(out))
    except (OSError, ValueError) as e:
        sys.exit(f"{out} exists beside a finished staging directory but does not load ({e}); inspect both")
    if header.get("settings_sha256") != settings_sha256(settings):
        sys.exit(f"{out} was published with other settings; remove {root} or use them")
    shutil.rmtree(root)
    return True


def settings_sha256(settings: dict) -> str:
    return hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()


def publish(out: Path, staging: Staging, header: dict, kept: list, rejected: list) -> None:
    """Write the manifest and rejection list into the staged folder, check it with the strict task-set loader, then
    rename it to ``out`` in one step and remove the staging. A failed check removes the two files again and
    publishes nothing."""
    _write_atomic(staging.items / "manifest.jsonl", "".join(json.dumps(r, sort_keys=True) + "\n"
                                                            for r in [header] + kept))
    _write_atomic(staging.items / "rejected.jsonl", "".join(json.dumps(r, sort_keys=True) + "\n" for r in rejected))
    try:
        taskset = tasksets.load_taskset(str(staging.items))
        if taskset.ids != [r["id"] for r in kept]:
            raise ValueError("the loaded set's items differ from the kept rows")
    except (ValueError, OSError, KeyError) as e:
        for name in tasksets.FOLDER_FILES:
            (staging.items / name).unlink(missing_ok=True)
        sys.exit(f"the finished set fails the strict loader ({e}); nothing moved to {out}; the run stays in "
                 f"{staging.root}")
    staging.items.rename(out)
    shutil.rmtree(staging.root)


def _locked_run(args, families: list[str], lock_path: Path) -> None:
    """The run under the --out lock: build, check and publish the set (or finish a publication's cleanup)."""
    try:
        exclude = frozenset().union(*(manifest_exclusions(m) for m in args.exclude_manifest))
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"cannot read an excluded manifest: {e}")
    row_sources = {}
    if args.from_manifest:
        drawn, row_sources = rebuild_jobs(args.from_manifest, args.split, families, exclude)
        budget = len(drawn) - min(args.n, len(drawn))
    else:
        budget = replacement_budget(args.n) if args.max_replacements is None else args.max_replacements
        drawn = plan(args.split, args.seed, args.n + budget, families, exclude)
    jobs = [(args.split, args.seed, i, name, p) for i, name, p in drawn]
    if len(jobs) < args.n:
        sys.exit(f"only {len(jobs)} distinct items to build for {args.n} asked (parameter space or source rows)")

    score.require_simulator()  # once, before any worker builds an item; the workers inherit the tool paths
    settings = {
        "split": args.split, "seed": args.seed, "n": args.n, "families": families,
        "excluded": [{"manifest": str(m), "sha256": sha256_of(m)} for m in args.exclude_manifest],
        "rebuilt_from": [{"manifest": str(m), "sha256": sha256_of(m)} for m in args.from_manifest],
        "generator": generator_digest(),
        "hand_goldens": hand_goldens_digest(),
        "tools": score.tool_versions(),
        "item_timeout": args.item_timeout,
        "replacement_budget": budget,
    }
    if args.out.exists():
        if finish_publication(args.out, settings):
            lock_path.unlink()
            print(f"{args.out} was already published; removed its leftover staging", file=sys.stderr)
            return
        sys.exit(f"{args.out} exists; choose a new directory so items from two runs never mix")
    staging = Staging(args.out, settings, jobs)
    for problem in staging.dropped:
        print(f"recorded item built again: {problem}", file=sys.stderr)
    if staging.done:
        print(f"resuming {staging.root}: {len(staging.done)} candidates already finished", file=sys.stderr)
    run_jobs(jobs, args.n, staging, args.workers, args.item_timeout)

    finished = [staging.done[i] for i in sorted(staging.done)]
    kept = [d["row"] for d in finished if d["kept"]]
    rejected = [d["row"] for d in finished if not d["kept"]]
    if len(kept) < args.n:
        sys.exit(f"kept {len(kept)} of {args.n} after {len(finished)} candidates ({len(rejected)} rejected, "
                 f"replacement budget {budget}); the partial run stays in {staging.root}")
    hits = sorted(r["id"] for r in kept if r["id"] in exclude or twin_key(r["family"], r["params"]) in exclude)
    if hits:
        sys.exit(f"kept items {hits} are in an excluded manifest; nothing moved to {args.out}")
    header = {
        "split": args.split,
        "seed": args.seed,
        "excluded": [
            {"manifest": str(m), "sha256": sha256_of(m), "identities": len(manifest_identities(m))}
            for m in args.exclude_manifest
        ],
        **({"rebuilt_from": [{"manifest": str(m), "sha256": sha256_of(m)} for m in args.from_manifest],
            "row_sources": {r["id"]: row_sources[r["id"]] for r in kept if r["id"] in row_sources}}
           if args.from_manifest else {}),
        "asked": args.n,
        "drawn": len(finished),
        "kept": len(kept),
        "settings_sha256": settings_sha256(settings),
    }
    publish(args.out, staging, header, kept, rejected)
    lock_path.unlink()
    by_family = {}
    for row in kept:
        by_family[row["family"]] = by_family.get(row["family"], 0) + 1
    print(json.dumps({**{k: v for k, v in header.items() if k != "row_sources"}, "by_family": by_family,
                      "rejected": len(rejected)}))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--split", choices=sorted(ROLE_REGION), required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n", type=int, required=True,
                    help="items to keep; rejected draws are replaced from further down the plan (or the source "
                    "manifests' later rows), and the run fails if n are not kept")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--families", nargs="*", help="limit to these families (default: all eligible for the split)")
    ap.add_argument(
        "--exclude-manifest",
        type=Path,
        action="append",
        default=[],
        help="drop every identity listed in this saved manifest.jsonl (repeatable); pass the official, val and dev "
        "manifests for fresh items",
    )
    ap.add_argument(
        "--from-manifest",
        type=Path,
        action="append",
        default=[],
        help="rebuild exactly the identities these saved manifests list (repeatable; every row must be rebuildable "
        "for the split: filter_manifest.py drops the others first) instead of drawing new ones; the first --n rows "
        "that pass are kept",
    )
    ap.add_argument("--max-replacements", type=int, default=None,
                    help="rejected draws a plain run may replace (default max(10, n // 10))")
    ap.add_argument("--workers", type=int, default=default_workers(),
                    help="parallel item jobs (default min(cpus-1, 4))")
    ap.add_argument("--item-timeout", type=float, default=ITEM_DEADLINE_S,
                    help=f"seconds one candidate may take before it and its simulator runs are killed and it is "
                    f"retried (default {ITEM_DEADLINE_S:g})")
    args = ap.parse_args()

    if args.n < 1 or args.workers < 1:
        sys.exit("--n and --workers must be at least 1")
    if not (math.isfinite(args.item_timeout) and args.item_timeout > 0):
        sys.exit("--item-timeout must be a finite number of seconds above 0")
    missing = [str(m) for m in args.exclude_manifest + args.from_manifest if not m.is_file()]
    if missing:
        sys.exit(f"no such manifest: {', '.join(missing)}")
    families = args.families or eligible(args.split)
    wrong = sorted(set(families) - set(eligible(args.split)))
    if wrong:
        sys.exit(f"families {wrong} are not eligible for split {args.split} (held out, or unknown)")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    lock_path = args.out.with_name(args.out.name + ".lock")
    lock = take_lock(lock_path)
    try:
        _locked_run(args, families, lock_path)
    finally:
        os.close(lock)


if __name__ == "__main__":
    main()
