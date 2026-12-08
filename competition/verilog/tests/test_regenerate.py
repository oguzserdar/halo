"""regenerate.py converges by the checker itself: it drops each conflicting held item, refills the set from the next
candidates of the same source, reruns isolation, and stops with an error when it cannot converge.
Run: python3 -m unittest discover -s tests -v (needs Icarus Verilog)"""

import hashlib
import json
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import funcdedupe  # noqa: E402
import isolation  # noqa: E402
import regenerate  # noqa: E402
from tasksets import load_taskset  # noqa: E402
from test_tasksets import generated_set  # noqa: E402
from vgen.items import identity  # noqa: E402

# Gray encode at 6 bits is hand-heldout gray_encode6: a dev copy fails dev_vs_hand_heldout.
CONFLICT = ("gray", {"dir": "b2g", "n": 6})
SPARE = [("gray", {"dir": "b2g", "n": 5}), ("gray", {"dir": "b2g", "n": 7})]
# A child process runs the loop and SIGKILLs itself at one step of the refill: no handler or finally block runs.
KILLED_AT = """
import os, signal, sys
from pathlib import Path
sys.path.insert(0, {root!r})
import regenerate

def die(*args, **kwargs):
    os.kill(os.getpid(), signal.SIGKILL)

step = {step!r}
real = getattr(regenerate, step)
def after_real(*args, **kwargs):
    real(*args, **kwargs)
    die()
setattr(regenerate, step, after_real if {after!r} else die)
regenerate.regenerate(Path({sets!r}), Path({items!r}), 1)
"""


def source_manifest(path: Path, rows: list) -> Path:
    lines = [{"split": "dev", "kept": len(rows)}] + [{"id": identity(f, p), "family": f, "params": p} for f, p in rows]
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in lines))
    return path


class Regenerate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.src = Path(tmp.name) / "src"
        generated_set(cls.src / "train", "train", [("bitcount", {"n": 4, "count": "ones"})])
        generated_set(cls.src / "official", "eval", [("gray", {"dir": "b2g", "n": 4})])
        generated_set(cls.src / "val", "val", [("oneshot", {"k": 3, "retrigger": False, "done": False,
                                                            "reset_low": False})])
        generated_set(cls.src / "dev", "dev", [CONFLICT])
        (cls.src / "retired").mkdir()
        shutil.copy(cls.src / "official" / "manifest.jsonl", cls.src / "retired" / "official.manifest.jsonl")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.items = self.root / "items"
        shutil.copytree(self.src, self.items)
        journal = patch.object(funcdedupe, "DROP_JOURNAL", self.root / ".funcdedupe-drop.json")
        journal.start()
        self.addCleanup(journal.stop)
        archive = self.items / "retired" / "official.manifest.jsonl"
        self.registry = {
            "active": {
                "train": [{"set": str(self.items / "train"), "count": 1}],
                "hand-train": [{"set": "hand-train", "count": 16}],
                "official": [{"set": str(self.items / "official"), "count": 1}],
                "hand-heldout": [{"set": "hand-heldout", "count": 7}],
                "val": [{"set": str(self.items / "val"), "min": 1, "max": 1}],
                "dev": [{"set": str(self.items / "dev"), "count": 1}],
            },
            "historical": {"manifests": [str(archive)], "once_official": [str(archive)],
                           "pinned": {str(archive): isolation.file_sha256(archive)}},
            "text_threshold": 0.5,
            "wire_bits": json.loads((ROOT / "isolation_sets.json").read_text())["wire_bits"],
            "allowed_partial": json.loads((ROOT / "isolation_sets.json").read_text())["allowed_partial"],
        }

    def rebuilt_from(self, rows: list) -> None:
        """Record the dev set as rebuilt from a source manifest holding ``rows``."""
        source = source_manifest(self.root / "dev-source.manifest.jsonl", rows)
        manifest = self.items / "dev" / "manifest.jsonl"
        lines = manifest.read_text().splitlines()
        header = {**json.loads(lines[0]), "rebuilt_from": [{"manifest": str(source), "sha256": hashlib.sha256(
            source.read_bytes()).hexdigest()}]}
        manifest.write_text("\n".join([json.dumps(header, sort_keys=True), *lines[1:]]) + "\n")

    def run_loop(self, max_passes: int = regenerate.MAX_PASSES) -> dict:
        sets = self.root / "sets.json"
        sets.write_text(json.dumps(self.registry))
        return regenerate.regenerate(sets, self.items, 1, max_passes)

    def test_converges_by_dropping_and_refilling_from_the_source(self):
        self.rebuilt_from([CONFLICT, *SPARE])
        report = self.run_loop()
        self.assertEqual(report["verdict"]["active"], "pass")
        dev = load_taskset(str(self.items / "dev"))
        self.assertEqual(dev.ids, [identity(*SPARE[0])], "the next source row, same seed and region")
        rejected = [json.loads(line)["id"] for line in (self.items / "dev" / "rejected.jsonl").read_text().splitlines()]
        self.assertEqual(rejected, [identity(*CONFLICT)])
        self.assertEqual(load_taskset(str(self.items / "train")).ids, load_taskset(str(self.src / "train")).ids,
                         "training is never touched for a held conflict")

    def test_stops_when_the_candidates_run_out(self):
        self.rebuilt_from([CONFLICT])
        with self.assertRaisesRegex(SystemExit, "ran out of candidates"):
            self.run_loop()

    def test_stops_when_the_passes_do_not_converge(self):
        self.rebuilt_from([CONFLICT, *SPARE])
        with self.assertRaisesRegex(SystemExit, "did not pass after 1 passes"):
            self.run_loop(max_passes=1)

    def test_stops_on_a_problem_it_cannot_fix(self):
        self.rebuilt_from([CONFLICT, *SPARE])
        self.registry["active"]["official"][0]["count"] = 2
        with self.assertRaisesRegex(SystemExit, "cannot fix"):
            self.run_loop()
        self.assertEqual(load_taskset(str(self.items / "dev")).ids, [identity(*CONFLICT)], "nothing was dropped")

    def test_a_dev_item_official_also_holds_stays_and_official_refills_from_its_seed(self):
        official_before = load_taskset(str(self.items / "official")).ids
        shutil.rmtree(self.items / "dev")
        generated_set(self.items / "dev", "dev", [("gray", {"dir": "b2g", "n": 4})])
        dev_before = load_taskset(str(self.items / "dev")).ids
        self.assertEqual(dev_before, official_before, "the fixture shares one identity")
        report = self.run_loop()
        self.assertEqual(report["verdict"]["active"], "pass")
        self.assertEqual(load_taskset(str(self.items / "dev")).ids, dev_before, "dev keeps its item")
        official = load_taskset(str(self.items / "official"))
        self.assertEqual(len(official.tasks), 1)
        self.assertNotEqual(official.ids, official_before, "official was refilled from its own seed")

    def test_a_kill_at_any_refill_step_leaves_a_loadable_set_and_the_next_run_finishes(self):
        self.rebuilt_from([CONFLICT, *SPARE])
        sets = self.root / "sets.json"
        sets.write_text(json.dumps(self.registry))
        old, new = [identity(*CONFLICT)], [identity(*SPARE[0])]
        stage = self.items / ".dev.refill"
        for step, after, live in (("write_dir", True, old),   # a replacement written into the stage
                                  ("exchange", False, old),   # the stage built and verified, not swapped in
                                  ("exchange", True, new)):   # swapped in, the old set not yet removed
            with self.subTest(step=step, after=after):
                child = subprocess.run([sys.executable, "-c", KILLED_AT.format(
                    root=str(ROOT), step=step, after=after, sets=str(sets), items=str(self.items))],
                    cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(child.returncode, -signal.SIGKILL, child.stderr[-2000:])
                self.assertEqual(load_taskset(str(self.items / "dev")).ids, live)
                self.assertTrue(stage.exists(), "killed with the stage on disk")
                report = self.run_loop()
                self.assertEqual(report["verdict"]["active"], "pass")
                self.assertFalse(stage.exists())
                self.assertEqual(load_taskset(str(self.items / "dev")).ids, new)
                shutil.rmtree(self.items / "dev")
                shutil.copytree(self.src / "dev", self.items / "dev")
                self.rebuilt_from([CONFLICT, *SPARE])


class Conflicts(unittest.TestCase):
    """Which side regenerate drops, from a report alone."""
    SETS = [{"name": "items/train-seed1", "role": "train"}, {"name": "items/eval-seed5", "role": "official"},
            {"name": "items/val-seed4", "role": "val"}, {"name": "items/dev-x", "role": "dev"}]

    def drops(self, *problems) -> dict:
        drops, unfixable = regenerate.conflicts({"sets": self.SETS, "problems": list(problems)})
        self.assertEqual(unfixable, [])
        return {s: sorted(d) for s, d in drops.items()}

    def test_an_identity_two_held_sets_share_leaves_one_side_only(self):
        dev_official = {"kind": "identity", "id": "abc", "sets": ["items/dev-x", "items/eval-seed5"]}
        self.assertEqual(self.drops(dev_official), {"items/eval-seed5": ["abc"]})
        val_official = {"kind": "identity", "id": "abc", "sets": ["items/eval-seed5", "items/val-seed4"]}
        self.assertEqual(self.drops(val_official), {"items/val-seed4": ["abc"]})
        with_train = {"kind": "identity", "id": "abc", "sets": ["items/eval-seed5", "items/train-seed1"]}
        self.assertEqual(self.drops(with_train), {"items/eval-seed5": ["abc"]})

    def test_dev_against_official_drops_official_and_val_against_official_drops_val(self):
        def held(category, kind, **rest):
            return {"kind": kind, "category": category, **rest}
        self.assertEqual(self.drops(
            held("dev_vs_official", "held_function", eval="items/dev-x/d1", train="items/eval-seed5/o1", full=True),
            held("dev_vs_official", "held_identity", item="items/dev-x/d2"),
            held("dev_vs_official", "held_reset_polarity", item="items/dev-x/d3", other="items/eval-seed5/o3")),
            {"items/eval-seed5": ["d2", "o1", "o3"]})
        self.assertEqual(self.drops(
            held("val_vs_official", "held_function", eval="items/val-seed4/v1", train="items/eval-seed5/o1", full=True),
            held("val_vs_official", "held_identity", item="items/val-seed4/v2"),
            held("val_vs_official", "held_reset_polarity", item="items/val-seed4/v3", other="items/eval-seed5/o3"),
            held("val_vs_hand_heldout", "held_function", eval="hand-heldout/h1", train="items/val-seed4/v4", full=True)),
            {"items/val-seed4": ["v1", "v2", "v3", "v4"]})


if __name__ == "__main__":
    unittest.main()
