"""Generator invariants: reproducible items, held-out families never in training, and the keep-checks reject bad items.
Run: python3 -m unittest discover -s tests -v (needs Icarus Verilog)"""

import contextlib
import dataclasses
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import generate  # noqa: E402
import isolation  # noqa: E402
import score  # noqa: E402
from vgen.families import FAMILIES, build_item, draw_params, seqdetect  # noqa: E402
from vgen.items import BuildRefused, InfraFailure, check_item, identity, item_rng, twin_key  # noqa: E402


def one_item(family: str, region: str, index: int = 0):
    fam = FAMILIES[family]
    params = draw_params(fam, item_rng("test", 5, index, "params"), region)
    return build_item(fam, params, item_rng("test", 5, index, "surface"), item_rng("test", 5, index, "stimulus"))


class Generate(unittest.TestCase):
    def test_same_seed_same_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            for run in ("a", "b"):
                subprocess.run(
                    [
                        sys.executable,
                        "generate.py",
                        "--split",
                        "eval-params",
                        "--seed",
                        "9",
                        "--n",
                        "4",
                        "--out",
                        f"{tmp}/{run}",
                        "--workers",
                        "2",
                    ],
                    cwd=ROOT,
                    check=True,
                    capture_output=True,
                )
            diff = subprocess.run(["diff", "-r", f"{tmp}/a", f"{tmp}/b"], capture_output=True, text=True)
            self.assertEqual(diff.returncode, 0, diff.stdout[:500])

    def test_heldout_family_refused_for_training(self):
        held = [name for name, fam in FAMILIES.items() if fam.HELDOUT]
        self.assertTrue(held)
        for name in held:
            with self.assertRaises(ValueError):
                draw_params(FAMILIES[name], item_rng("test", 1, 0, "params"), "train")

    def test_every_family_keeps_a_good_item(self):
        for name, fam in FAMILIES.items():
            with self.subTest(family=name):
                item = one_item(name, "eval" if fam.HELDOUT else "train")
                self.assertTrue(check_item(item), item.report)
                self.assertGreaterEqual(len(item.report["mutants_killed"]), 5)

    def test_wrong_reference_is_rejected(self):
        item = one_item("bitcount", "train")
        bad = dataclasses.replace(item, ref=next(iter(item.mutants.values())), report={})
        self.assertFalse(check_item(bad))
        self.assertIn("reference", bad.report["rejected"])

    def test_weak_bench_is_rejected(self):
        item = one_item("seqdetect", "eval", index=3)
        weak = dataclasses.replace(item, vectors=item.vectors[:20], report={})
        self.assertFalse(check_item(weak))
        self.assertRegex(weak.report["rejected"], "too weak|mutants killed")

    def run_generate(self, *args):
        return subprocess.run(
            [sys.executable, "generate.py", "--workers", "2", *map(str, args)], cwd=ROOT, capture_output=True, text=True
        )

    def test_exclude_manifest_removes_every_listed_identity(self):
        # 230 rows whose last one is the first item seed 5 draws: a reader that stopped at 200 rows would let it in.
        others = [(n, p) for _, n, p in generate.plan("val", 77, 230, generate.eligible("val"))]
        _, name, params = generate.plan("val", 5, 1, generate.eligible("val"))[0]
        collision = identity(name, params)
        self.assertNotIn(collision, {identity(n, p) for n, p in others})
        rows = others[:229] + [(name, params)]
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "manifest.jsonl"
            fixture.write_text(json.dumps({"split": "val", "kept": len(rows)}) + "\n" + "".join(
                json.dumps({"id": identity(n, p), "family": n, "params": p}) + "\n" for n, p in rows))
            listed = generate.manifest_identities(fixture)
            self.assertEqual(len(listed), 230)
            self.assertIn(collision, listed)
            # The negative control: excluding only the first 200 rows leaves the colliding identity in the draw.
            first_200 = frozenset(identity(n, p) for n, p in rows[:200])
            self.assertIn(collision, {identity(n, p) for _, n, p in generate.plan("val", 5, 3, generate.eligible("val"),
                                                                                   first_200)})
            drawn = {identity(n, p) for _, n, p in generate.plan("val", 5, 400, generate.eligible("val"), listed)}
            self.assertFalse(drawn & listed)
            out = Path(tmp) / "out"
            r = self.run_generate("--split", "val", "--seed", "5", "--n", "1", "--exclude-manifest", fixture,
                                  "--out", out)
            self.assertEqual(r.returncode, 0, r.stderr)
            kept = [json.loads(line) for line in (out / "manifest.jsonl").read_text().splitlines()]
            self.assertEqual(kept[0]["excluded"][0]["identities"], 230)
            self.assertEqual(len(kept), 2, "the same seed still draws an item past the excluded ones")
            self.assertNotIn(kept[1]["id"], listed)

    def test_exclude_manifest_keeps_out_reset_twins(self):
        _, name, params = next(c for c in generate.plan("eval", 5, 40, ["debounce"]))
        twin = {**params, "reset_low": not params["reset_low"]}
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "manifest.jsonl"
            fixture.write_text(json.dumps({"split": "eval", "kept": 1}) + "\n"
                               + json.dumps({"id": identity(name, twin), "family": name, "params": twin}) + "\n")
            drawn = [p for _, _, p in generate.plan("eval", 5, 40, ["debounce"],
                                                    generate.manifest_exclusions(fixture))]
            self.assertNotIn(params, drawn, "the reset twin of an excluded item is not drawn")
            self.assertEqual(len(drawn), 40, "nothing else is kept out")
            ids_only = [p for _, _, p in generate.plan("eval", 5, 40, ["debounce"],
                                                       generate.manifest_identities(fixture))]
            self.assertIn(params, ids_only, "negative control: identity alone lets the twin in")

    def test_official_plan_holds_no_reset_twin_of_the_dev_source(self):
        archives = sorted((ROOT / "items" / "retired-0b63d4ba").glob("*.manifest.jsonl"))
        dev = ROOT / "data" / "dev-source.manifest.jsonl"
        twins = {twin_key(r["family"], r["params"]) for r in generate.manifest_rows(dev)}
        exclude = frozenset().union(*(generate.manifest_exclusions(m) for m in [*archives, dev]))
        drawn = generate.plan("eval", 5, 220, generate.eligible("eval"), exclude)
        self.assertEqual(len(drawn), 220)
        self.assertEqual([p for _, f, p in drawn if twin_key(f, p) in twins], [])
        # With identities alone the first 200 held 18 reset twins of dev items.
        ids = frozenset().union(*(generate.manifest_identities(m) for m in archives))
        old = generate.plan("eval", 5, 200, generate.eligible("eval"), ids)
        self.assertEqual(sum(twin_key(f, p) in twins for _, f, p in old), 18)

    def test_exclude_manifest_refuses_a_bad_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "manifest.jsonl"
            bad.write_text(json.dumps({"split": "eval", "kept": 1}) + "\n"
                           + json.dumps({"id": "0" * 16, "family": "gray", "params": {"dir": "b2g", "n": 5}}) + "\n")
            r = self.run_generate("--split", "eval", "--seed", "5", "--n", "2", "--exclude-manifest", bad,
                                  "--out", Path(tmp) / "out")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("not the identity", r.stderr)
            self.assertFalse((Path(tmp) / "out").exists())

    def test_a_missing_manifest_is_named_not_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            for flag in ("--exclude-manifest", "--from-manifest"):
                with self.subTest(flag=flag):
                    r = self.run_generate("--split", "eval", "--seed", "5", "--n", "1", flag, Path(tmp) / "none.jsonl",
                                          "--out", Path(tmp) / "out")
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn("no such manifest", r.stderr)
                    self.assertNotIn("Traceback", r.stderr)

    def test_committed_sets_share_no_identity(self):
        # Every generated set the isolation registry lists must be on disk with its role; every saved manifest under
        # items/, the nested archives included, joins the check.
        registry = json.loads((ROOT / "isolation_sets.json").read_text())
        manifests = sorted((ROOT / "items").rglob("manifest.jsonl")) + sorted((ROOT / "items").rglob("*.manifest.jsonl"))
        sets = {str(m.relative_to(ROOT)): generate.manifest_identities(m) for m in manifests}
        roles = {name: json.loads((ROOT / name).read_text().splitlines()[0])["split"] for name in sets}
        self.assertTrue({m for m in registry["historical"]["manifests"]} <= set(sets), "an archive is missing")
        for role, entries in registry["active"].items():
            for entry in entries:
                if entry["set"].startswith("hand-"):
                    continue
                name = f"{entry['set']}/manifest.jsonl"
                with self.subTest(set=entry["set"]):
                    self.assertIn(name, sets, "missing manifest")
                    self.assertEqual(roles[name], isolation.HEADER_ROLE[role])
        # The registered dev set is rebuilt from archived rows (data/dev-source.manifest.jsonl): it must lie inside the
        # archives and is exempt from sharing with them; every other pair is disjoint.
        archived = set(registry["historical"]["manifests"])
        dev = {f"{e['set']}/manifest.jsonl" for e in registry["active"]["dev"]}
        for name in dev & set(sets):
            self.assertLessEqual(sets[name], frozenset().union(*(sets[m] for m in archived)), f"{name} not from archives")
        names = sorted(sets)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if {a, b} & dev and {a, b} & archived:
                    continue
                self.assertFalse(sets[a] & sets[b], f"{a} and {b} share identities")

    def run_refusing_first_two(self, out: Path, *extra) -> int:
        """generate.main in this process for one counter item, with the first two planned counter draws refused as
        too large while being built (the workers are forked, so they see the patch); returns the exit status."""
        counter, real = FAMILIES["counter"], FAMILIES["counter"].build
        refused = [p for _, _, p in generate.plan("train", 1, 2, ["counter"])]

        def build(p, *a, **k):
            if p in refused:
                raise BuildRefused("refused for the test")
            return real(p, *a, **k)

        argv = ["generate.py", "--split", "train", "--seed", "1", "--n", "1", "--families", "counter", "--workers",
                "2", "--out", str(out), *extra]
        with patch.object(counter, "build", build), patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                generate.main()
            except SystemExit as e:
                return 1 if e.code else 0
        return 0

    def test_rejected_draws_are_replaced_until_n_are_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            self.assertEqual(self.run_refusing_first_two(out), 0)
            rows = [json.loads(line) for line in (out / "manifest.jsonl").read_text().splitlines()]
            self.assertEqual((rows[0]["kept"], rows[0]["drawn"]), (1, 3))
            third = generate.plan("train", 1, 3, ["counter"])[2]
            self.assertEqual(rows[1]["id"], identity("counter", third[2]))
            rejected = [json.loads(line) for line in (out / "rejected.jsonl").read_text().splitlines()]
            self.assertEqual(len(rejected), 2)
            self.assertTrue(all(row["rejected"].startswith("build refused") for row in rejected), rejected)
            self.assertEqual(sorted(p.name for p in out.iterdir() if p.is_dir()), [rows[1]["id"]])
            self.assertFalse(Path(f"{out}.staging").exists())

    def test_a_shortfall_fails_and_leaves_no_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            self.assertEqual(self.run_refusing_first_two(out, "--max-replacements", "1"), 1)
            self.assertFalse(out.exists())
            self.assertEqual(len((Path(f"{out}.staging") / "done.jsonl").read_text().splitlines()), 2)

    def test_an_item_past_its_deadline_is_retried_then_stops_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            r = self.run_generate("--split", "eval-params", "--seed", "9", "--n", "1", "--max-replacements", "1",
                                  "--item-timeout", "0.01", "--out", out)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(f"failed {generate.INFRA_ATTEMPTS} times for infrastructure reasons", r.stderr)
            self.assertEqual(r.stderr.count("infrastructure failure"), generate.INFRA_ATTEMPTS)
            done = Path(f"{out}.staging") / "done.jsonl"
            self.assertFalse(done.exists() and done.read_text().strip(), "a timeout is never recorded as rejected")
            self.assertFalse(out.exists())

    def test_item_timeout_must_be_finite_and_positive(self):
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ("0", "-1", "nan", "inf"):
                with self.subTest(bad=bad):
                    r = self.run_generate("--split", "eval-params", "--seed", "9", "--n", "1", "--item-timeout", bad,
                                          "--out", Path(tmp) / "out")
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn("--item-timeout must be", r.stderr)

    def test_an_interrupted_run_resumes_to_the_same_set(self):
        args = [sys.executable, "generate.py", "--workers", "2", "--split", "eval-params", "--seed", "9", "--n", "4"]
        with tempfile.TemporaryDirectory() as tmp:
            straight, resumed = Path(tmp) / "a" / "out", Path(tmp) / "b" / "out"
            straight.parent.mkdir()
            resumed.parent.mkdir()
            subprocess.run(args + ["--out", straight], cwd=ROOT, check=True, capture_output=True, timeout=600)
            done = Path(f"{resumed}.staging") / "done.jsonl"
            first = subprocess.Popen(args + ["--out", resumed], cwd=ROOT, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, start_new_session=True)
            deadline = time.monotonic() + 300
            while not (done.exists() and done.read_text().strip()) and time.monotonic() < deadline:
                time.sleep(0.05)
            os.killpg(first.pid, 9)  # the run and its workers, as a watchdog would
            first.wait()
            self.assertFalse(resumed.exists(), "the run finished before it could be interrupted")
            finished = len(done.read_text().splitlines())
            self.assertGreaterEqual(finished, 1)
            r = subprocess.run(args + ["--out", resumed], cwd=ROOT, capture_output=True, text=True, timeout=600)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("resuming", r.stderr)
            diff = subprocess.run(["diff", "-r", straight, resumed], capture_output=True, text=True)
            self.assertEqual(diff.returncode, 0, diff.stdout[:500])

    def test_a_generator_error_stops_the_run(self):
        # A sequential item without reset metadata is a generator bug, not a rejection to replace.
        counter = FAMILIES["counter"]
        real = counter.build

        def without_reset(*a, **k):
            return dataclasses.replace(real(*a, **k), reset=None)

        jobs = [("train", 1, i, "counter", draw_params(counter, item_rng("train", 1, i, "params"), "train"))
                for i in range(2)]
        with tempfile.TemporaryDirectory() as tmp, patch.object(counter, "build", without_reset), \
                contextlib.redirect_stderr(io.StringIO()):
            staging = generate.Staging(Path(tmp) / "out", {"test": 1}, jobs)
            with self.assertRaisesRegex(SystemExit, "failed with exit code"):
                generate.run_jobs(jobs, 2, staging, 1, 120)
            self.assertEqual(staging.done, {})

    def test_resume_refuses_other_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            staging = Path(f"{out}.staging")
            (staging / "items").mkdir(parents=True)
            (staging / "run.json").write_text(json.dumps({"split": "eval-params", "seed": 8}))
            r = self.run_generate("--split", "eval-params", "--seed", "9", "--n", "1", "--out", out)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("other settings", r.stderr)

    def test_missing_simulator_stops_before_any_item(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            env = {**os.environ, "PATH": tmp, "HALO_ICARUS": "path"}
            r = subprocess.run([sys.executable, "generate.py", "--split", "eval-params", "--seed", "9", "--n", "1",
                                "--out", out], cwd=ROOT, capture_output=True, text=True, env=env, timeout=120)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("preflight failed", r.stderr)
            self.assertFalse(Path(f"{out}.staging").exists())

    def test_default_workers_are_capped(self):
        self.assertTrue(1 <= generate.default_workers() <= 4)

    def test_seqdetect_identity_is_canonical(self):
        rng = item_rng("test", 3, 0, "params")
        seen = 0
        for _ in range(400):
            p = seqdetect.draw(rng, "eval")
            if not seqdetect.has_border(p["pattern"]):
                seen += 1
                self.assertFalse(p["overlap"], p)
        self.assertGreater(seen, 50)
        self.assertTrue(seqdetect.has_border("101") and seqdetect.has_border("0000"))
        self.assertFalse(seqdetect.has_border("1100") or seqdetect.has_border("011"))


def run_main(argv: list, *patches) -> tuple[int, str]:
    """generate.main in this process (forked workers see the patches); (exit status, stderr)."""
    err = io.StringIO()
    with contextlib.ExitStack() as stack:
        for p in patches:
            stack.enter_context(p)
        stack.enter_context(patch.object(sys, "argv", ["generate.py", *map(str, argv)]))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(contextlib.redirect_stderr(err))
        try:
            generate.main()
        except SystemExit as e:
            if e.code:
                print(e.code, file=err)
                return 1, err.getvalue()
    return 0, err.getvalue()


ARGS = ["--split", "eval-params", "--seed", "9", "--n", "2", "--workers", "2"]


class Publication(unittest.TestCase):
    """One writer per --out; recorded items are checked before they count; every crash window resumes."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.tmp = Path(tmp.name)
        cls.straight = cls.tmp / "straight"
        status, err = run_main([*ARGS, "--out", cls.straight])
        assert status == 0, err

    def same_as_straight(self, out: Path):
        diff = subprocess.run(["diff", "-r", self.straight, out], capture_output=True, text=True)
        self.assertEqual(diff.returncode, 0, diff.stdout[:500])

    def staged(self, name: str) -> Path:
        """A run stopped just before publication: every candidate recorded, nothing published."""
        out = self.tmp / name / "out"

        def stop(*a, **k):
            raise SystemExit("stopped for the test")

        status, _ = run_main([*ARGS, "--out", out], patch.object(generate, "publish", stop))
        self.assertEqual(status, 1)
        self.assertFalse(out.exists())
        return out

    def test_an_item_without_its_done_line_and_a_torn_line_resume(self):
        # A stop between moving a kept item in and recording it leaves the directory and maybe half a line.
        out = self.staged("torn")
        done = Path(f"{out}.staging") / "done.jsonl"
        lines = done.read_text().splitlines(keepends=True)
        done.write_text("".join(lines[:-1]) + lines[-1][:25])
        status, err = run_main([*ARGS, "--out", out])
        self.assertEqual(status, 0, err)
        self.same_as_straight(out)

    def test_a_malformed_progress_line_is_refused(self):
        out = self.staged("malformed")
        done = Path(f"{out}.staging") / "done.jsonl"
        lines = done.read_text().splitlines(keepends=True)
        done.write_text(lines[0][:25] + "\n" + "".join(lines[1:]))
        status, err = run_main([*ARGS, "--out", out])
        self.assertEqual(status, 1)
        self.assertIn("done.jsonl:1: malformed progress line", err)
        self.assertFalse(out.exists())

    def test_a_start_cut_short_before_run_json_recovers(self):
        out = self.tmp / "early" / "out"
        leftover = out.with_name("out.staging.new-1")
        (leftover / "items").mkdir(parents=True)  # created, stopped before run.json and the rename
        status, err = run_main([*ARGS, "--out", out])
        self.assertEqual(status, 0, err)
        self.same_as_straight(out)
        self.assertFalse(leftover.exists())

    def test_resume_refuses_changed_run_conditions(self):
        out = self.staged("conditions")
        changes = {
            "item timeout": ([*ARGS, "--item-timeout", "200"], ()),
            "replacement budget": ([*ARGS, "--max-replacements", "3"], ()),
            "Icarus version": (ARGS, (patch.object(score, "tool_versions", return_value={"iverilog": "other"}),)),
            "hand goldens": (ARGS, (patch.object(generate, "hand_goldens_digest", return_value="other"),)),
        }
        for name, (argv, patches) in changes.items():
            with self.subTest(name):
                status, err = run_main([*argv, "--out", out], *patches)
                self.assertEqual(status, 1)
                self.assertIn("other settings", err)

    def test_a_second_run_at_the_same_out_is_refused(self):
        out = self.tmp / "locked" / "out"
        out.parent.mkdir()
        lock = generate.take_lock(out.with_name("out.lock"))
        try:
            status, err = run_main([*ARGS, "--out", out])
        finally:
            os.close(lock)
        self.assertEqual(status, 1)
        self.assertIn("is held", err)
        self.assertFalse(out.exists() or Path(f"{out}.staging").exists(), "refused before touching anything")

    def test_a_missing_kept_directory_is_built_again(self):
        out = self.staged("missing")
        items = Path(f"{out}.staging") / "items"
        victim = sorted(items.iterdir())[0]
        shutil.rmtree(victim)
        done = (Path(f"{out}.staging") / "done.jsonl").read_bytes()
        status, err = run_main([*ARGS, "--out", out], patch.object(generate, "publish", self.keep_done(out, done)))
        self.assertEqual(status, 1, err)
        self.assertIn(f"built again: {victim.name}: directory missing", err)
        self.assertTrue((items / victim.name).is_dir())

    def keep_done(self, out: Path, before: bytes):
        """A publish stand-in asserting done.jsonl only grew from ``before``, then stopping."""
        def check(*a, **k):
            now = (Path(f"{out}.staging") / "done.jsonl").read_bytes()
            self.assertTrue(now.startswith(before) and len(now) > len(before), "done.jsonl is appended, not rewritten")
            raise SystemExit("stopped for the test")
        return check

    def test_an_edited_kept_file_is_built_again(self):
        out = self.staged("edited")
        victim = sorted((Path(f"{out}.staging") / "items").iterdir())[0]
        (victim / "spec.md").write_text("edited")
        status, err = run_main([*ARGS, "--out", out])
        self.assertEqual(status, 0, err)
        self.assertIn(f"built again: {victim.name}: files or hashes differ", err)
        self.same_as_straight(out)

    def test_a_stop_after_the_manifest_is_written_resumes(self):
        out = self.tmp / "renamed" / "out"
        real = Path.rename

        def stop_rename(path, target):
            if Path(target) == out:
                raise SystemExit("stopped before the rename")
            return real(path, target)

        status, _ = run_main([*ARGS, "--out", out], patch.object(Path, "rename", stop_rename))
        self.assertEqual(status, 1)
        self.assertTrue((Path(f"{out}.staging") / "items" / "manifest.jsonl").is_file())
        status, err = run_main([*ARGS, "--out", out])
        self.assertEqual(status, 0, err)
        self.same_as_straight(out)
        self.assertFalse(Path(f"{out}.staging").exists() or Path(f"{out}.lock").exists())

    def test_a_stop_after_the_rename_is_finished(self):
        out = self.tmp / "cleanup" / "out"
        real = shutil.rmtree

        def stop_cleanup(path, *a, **k):
            if Path(path) == Path(f"{out}.staging") and out.exists():
                raise SystemExit("stopped before the cleanup")
            return real(path, *a, **k)

        status, _ = run_main([*ARGS, "--out", out], patch.object(generate.shutil, "rmtree", stop_cleanup))
        self.assertEqual(status, 1)
        self.assertTrue(out.is_dir() and Path(f"{out}.staging").is_dir())
        status, err = run_main([*ARGS, "--out", out])
        self.assertEqual(status, 0, err)
        self.assertIn("already published", err)
        self.assertFalse(Path(f"{out}.staging").exists())
        self.same_as_straight(out)

    def test_a_set_failing_the_strict_loader_is_not_published(self):
        out = self.tmp / "unloadable" / "out"
        real = generate.write_dir

        def stray(path, files):
            real(path, {**files, "extra.txt": "not an item file"})

        status, err = run_main([*ARGS, "--out", out], patch.object(generate, "write_dir", stray))
        self.assertEqual(status, 1)
        self.assertIn("fails the strict loader", err)
        self.assertFalse(out.exists())
        self.assertFalse((Path(f"{out}.staging") / "items" / "manifest.jsonl").exists())


class InfrastructureFailures(unittest.TestCase):
    """A failure of the tools or the host is retried and can stop the run, but is never a rejection."""

    def test_an_unscored_check_is_an_infrastructure_failure(self):
        item = one_item("bitcount", "train")
        unscored = {"status": "unscored", "reason": "iverilog timed out twice", "reward": None}
        with patch.object(score, "score", return_value=unscored), self.assertRaisesRegex(InfraFailure, "reference"):
            check_item(item)

    def test_an_unscored_reference_stops_the_run_without_a_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            unscored = {"status": "unscored", "reason": "simulated outage", "reward": None, "passed": None,
                        "total": 1}
            status, err = run_main(["--split", "eval-params", "--seed", "9", "--n", "1", "--workers", "1", "--out",
                                    out], patch.object(score, "score", return_value=unscored),
                                   patch.object(score, "require_simulator", lambda: None))
            self.assertEqual(status, 1)
            self.assertIn("simulated outage", err)
            self.assertIn("for infrastructure reasons", err)
            done = Path(f"{out}.staging") / "done.jsonl"
            self.assertFalse(done.exists() and done.read_text().strip())

    def test_the_deadline_kills_the_worker_tree_and_its_scratch(self):
        counter = FAMILIES["counter"]
        with tempfile.TemporaryDirectory() as tmp:
            record = Path(tmp) / "pids"

            def hang(*a, **k):
                # A child, and a grandchild that a kill of the worker and its children alone would miss.
                child = subprocess.Popen(["sleep", "60"])
                shell = subprocess.Popen(["sh", "-c", "sleep 61 & echo $!; wait"], stdout=subprocess.PIPE, text=True)
                grandchild = shell.stdout.readline().strip()
                scratch = tempfile.mkdtemp(prefix="vgen-")
                with record.open("a") as f:
                    f.write(f"{child.pid} {shell.pid} {grandchild} {scratch}\n")
                time.sleep(60)

            jobs = [("train", 1, 0, "counter", draw_params(counter, item_rng("train", 1, 0, "params"), "train"))]
            staging = generate.Staging(Path(tmp) / "out", {"test": 1}, jobs)
            with patch.object(counter, "build", hang), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaisesRegex(SystemExit, "infrastructure reasons, last: no result within 1 s"):
                    generate.run_jobs(jobs, 1, staging, 1, 1)
            lines = record.read_text().split("\n")[:-1]
            self.assertEqual(len(lines), generate.INFRA_ATTEMPTS)
            time.sleep(0.2)
            for line in lines:
                *pids, scratch = line.split()
                for pid in pids:
                    state = subprocess.run(["ps", "-o", "stat=", "-p", pid], capture_output=True, text=True).stdout
                    self.assertIn(state.strip()[:1], ("", "Z"), f"process {pid} survived its worker's deadline")
                self.assertTrue(Path(scratch).is_relative_to(staging.work), scratch)
                self.assertFalse(Path(scratch).exists(), "scratch left behind")
            self.assertEqual(staging.done, {})


if __name__ == "__main__":
    unittest.main()
