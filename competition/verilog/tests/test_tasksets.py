"""Task sets load verified, their digest moves with any prompt or bench edit, and request seeds never repeat across
items or run seeds."""

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eval.answers import request_seed  # noqa: E402
import generate  # noqa: E402
import tasksets  # noqa: E402
from tasksets import load_taskset, read_generated  # noqa: E402
from vgen.items import item_files, write_dir  # noqa: E402


class RequestSeeds(unittest.TestCase):
    def test_derivation_is_pinned(self):
        # Pinned: changing the derivation changes every sample, so it must be a deliberate edit.
        self.assertEqual(request_seed(1, "gray_encode6", 0), 1936521816)
        self.assertTrue(all(0 <= request_seed(s, "x", i) < 2**31 for s in range(5) for i in range(50)))

    def test_distinct_across_items_samples_and_run_seeds(self):
        ids = load_taskset("hand-heldout").ids + load_taskset("hand-train").ids + ["b7983b33788e65db"]
        seeds = [request_seed(run, t, i) for run in (1, 2, 3) for t in ids for i in range(16)]
        self.assertEqual(len(set(seeds)), len(seeds))


class Sets(unittest.TestCase):
    def test_hand_sets(self):
        heldout, train = load_taskset("hand-heldout"), load_taskset("hand-train")
        splits = json.loads((ROOT / "splits.json").read_text())
        self.assertEqual((heldout.role, heldout.ids), ("hand-heldout", splits["heldout"]))
        self.assertEqual((train.role, train.ids), ("hand-train", splits["train"]))
        self.assertNotEqual(heldout.digest, train.digest)

    def test_unknown_spec_refused(self):
        with self.assertRaises(ValueError):
            load_taskset("heldout")

    def test_edited_file_refused_and_digest_moves(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = generated_set(Path(tmp) / "set", "eval", [("gray", {"dir": "b2g", "n": 4}),
                                                               ("gray", {"dir": "g2b", "n": 4})])
            before = load_taskset(str(folder))
            first, second = before.ids
            self.assertEqual(before.role, "eval")
            self.assertEqual(before.tasks[0].operation, "gray_code")
            for name in ("spec.md", "tb.v", "vectors.hex"):
                with self.subTest(name=name):
                    path = folder / first / name
                    original = path.read_text()
                    path.write_text(original + "\n")
                    with self.assertRaisesRegex(ValueError, name):
                        load_taskset(str(folder))
                    path.write_text(original)
            # A consistent edit (file and its recorded hash together) loads, but under another digest.
            meta_path = folder / first / "meta.json"
            meta = json.loads(meta_path.read_text())
            spec = folder / first / "spec.md"
            spec.write_text(spec.read_text() + "\n")
            meta["sha256"]["spec.md"] = hashlib.sha256(spec.read_bytes()).hexdigest()
            meta_path.write_text(json.dumps(meta))
            self.assertNotEqual(load_taskset(str(folder)).digest, before.digest)
            shutil.rmtree(folder / second)
            with self.assertRaisesRegex(ValueError, "1 missing"):
                load_taskset(str(folder))


def generated_set(folder: Path, split: str, draws: list, rows_extra: list | None = None) -> Path:
    """A generate.py folder built by the generator's own code: one checked item per (family, params)."""
    folder.mkdir(parents=True)
    rows = []
    for index, (family, params) in enumerate(draws):
        item, ok = generate.build_one((split, 1, index, family, params))
        assert ok, item.report
        write_dir(folder / item.item_id, item_files(item))
        rows.append({"id": item.item_id, "family": item.family, "params": item.params, **item.report})
    rows += rows_extra or []
    header = {"split": split, "seed": 1, "kept": len(rows)}
    (folder / "manifest.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in [header] + rows))
    return folder


class StrictLoader(unittest.TestCase):
    """One loader for sampling, overlap, funcdedupe and isolation: each case is a way a set could pass unverified."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.src = generated_set(Path(tmp.name) / "src", "eval", [("gray", {"dir": "b2g", "n": 4}),
                                                               ("gray", {"dir": "g2b", "n": 5})])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "set"
        shutil.copytree(self.src, self.folder)
        self.manifest = self.folder / "manifest.jsonl"
        self.rows = [json.loads(line) for line in self.manifest.read_text().splitlines()]

    def write_rows(self, rows):
        self.manifest.write_text("".join(json.dumps(r) + "\n" for r in rows))

    def test_clean_set_loads(self):
        self.assertEqual(len(load_taskset(str(self.folder)).tasks), 2)

    def test_duplicate_row_refused(self):
        header, *rows = self.rows
        self.write_rows([{**header, "kept": 3}, *rows, rows[0]])
        with self.assertRaisesRegex(ValueError, "listed twice"):
            load_taskset(str(self.folder))

    def test_kept_count_must_match(self):
        self.write_rows([{**self.rows[0], "kept": 5}, *self.rows[1:]])
        with self.assertRaisesRegex(ValueError, "kept 5"):
            load_taskset(str(self.folder))

    def test_manifestless_folder_is_never_complete(self):
        self.manifest.unlink()
        with self.assertRaisesRegex(ValueError, "no manifest.jsonl"):
            load_taskset(str(self.folder))
        partial = read_generated(str(self.folder), partial=True)
        self.assertFalse(partial.complete)
        self.assertEqual(len(partial.tasks), 2)

    def test_unknown_family_refused_not_trained(self):
        header, row, *rest = self.rows
        self.write_rows([header, {**row, "family": "mystery"}, *rest])
        with self.assertRaisesRegex(ValueError, "mystery"):
            load_taskset(str(self.folder))
        info_path = self.folder / row["id"] / "item.json"
        info = json.loads(info_path.read_text())
        self.write_rows(self.rows)
        info_path.write_text(json.dumps({**info, "family": "mystery"}))
        with self.assertRaisesRegex(ValueError, "mystery"):
            read_generated(str(self.folder))

    def test_row_must_match_item_json(self):
        header, row, *rest = self.rows
        self.write_rows([header, {**row, "constant_ceiling": 0.0}, *rest])
        with self.assertRaisesRegex(ValueError, "disagree"):
            load_taskset(str(self.folder))

    def test_row_id_must_be_its_identity(self):
        header, row, *rest = self.rows
        self.write_rows([header, {**row, "params": {**row["params"], "n": 6}}, *rest])
        with self.assertRaisesRegex(ValueError, "not the identity"):
            load_taskset(str(self.folder))

    def test_extra_file_refused(self):
        (self.folder / self.rows[1]["id"] / "notes.txt").write_text("x")
        with self.assertRaisesRegex(ValueError, "notes.txt"):
            load_taskset(str(self.folder))
        (self.folder / self.rows[1]["id"] / "notes.txt").unlink()
        (self.folder / "stray.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "stray.json"):
            load_taskset(str(self.folder))

    def test_digest_covers_reference_and_ceiling(self):
        before = load_taskset(str(self.folder)).digest
        ref = self.folder / self.rows[1]["id"] / "ref.v"
        original = ref.read_text()
        ref.write_text(original + "// edited\n")
        self.assertNotEqual(load_taskset(str(self.folder)).digest, before)
        ref.write_text(original)
        meta_path = self.folder / self.rows[1]["id"] / "meta.json"
        meta = json.loads(meta_path.read_text())
        # The scorer prices answers with meta.json's ceiling: one that disagrees with the item report is refused.
        meta_path.write_text(json.dumps({**meta, "constant_ceiling_checks": meta["constant_ceiling_checks"] + 1}))
        with self.assertRaisesRegex(ValueError, "constant_ceiling_checks"):
            load_taskset(str(self.folder))

    def test_digest_covers_the_manifest_header(self):
        before = load_taskset(str(self.folder))
        self.write_rows([{**self.rows[0], "split": "dev"}] + self.rows[1:])
        after = load_taskset(str(self.folder))
        self.assertEqual((before.role, after.role), ("eval", "dev"))
        self.assertNotEqual(after.digest, before.digest, "an official header relabelled dev changes the digest")
        self.write_rows([{**self.rows[0], "seed": self.rows[0]["seed"] + 1}] + self.rows[1:])
        self.assertNotEqual(load_taskset(str(self.folder)).digest, before.digest)

    def test_parameters_outside_the_role_region_refused(self):
        # A training family at a training size in an eval-params set (training families at held-out sizes only).
        with tempfile.TemporaryDirectory() as tmp:
            folder = generated_set(Path(tmp) / "ep", "eval-params", [("bitcount", {"n": 4, "count": "ones"})])
            with self.assertRaisesRegex(ValueError, "region"):
                load_taskset(str(folder))
            ok = generated_set(Path(tmp) / "ep-ok", "eval-params", [("bitcount", {"n": 12, "count": "ones"})])
            self.assertEqual(len(load_taskset(str(ok)).tasks), 1)

    def test_role_regions_are_the_generators(self):
        # One home: generate and filter_manifest read the region of a split from tasksets and keep no copy.
        self.assertFalse(hasattr(generate, "REGION") or hasattr(generate, "FAMILY_SPLIT"))
        self.assertIs(generate.ROLE_REGION, tasksets.ROLE_REGION)

    def test_family_in_wrong_role_refused(self):
        header, *rows = self.rows
        self.write_rows([{**header, "split": "train"}, *rows])
        with self.assertRaisesRegex(ValueError, "wrong role"):
            load_taskset(str(self.folder))


class DevRole(unittest.TestCase):
    def test_dev_header_loads_held_out_families_and_refuses_a_moved_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            dev = generated_set(Path(tmp) / "dev", "dev", [("gray", {"dir": "b2g", "n": 4})])
            self.assertEqual(load_taskset(str(dev)).role, "dev")
            # zerocount moved to the training operation priority_encode: a dev set holding it must be regenerated.
            moved = generated_set(Path(tmp) / "moved", "dev", [("zerocount", {"n": 8, "mode": "tzc", "flag": True})])
            with self.assertRaisesRegex(ValueError, "zerocount .*priority_encode.*regenerated"):
                load_taskset(str(moved))


if __name__ == "__main__":
    unittest.main()
