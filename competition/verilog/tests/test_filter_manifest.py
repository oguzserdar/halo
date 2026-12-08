"""filter_manifest.py keeps exactly the rows generate.py --from-manifest would rebuild for a split, logs every drop,
records each kept row's source, and never writes over a source.
Run: python3 -m unittest discover -s tests -v"""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import filter_manifest  # noqa: E402
import generate  # noqa: E402
from vgen.families import FAMILIES, SPLIT, validate_params  # noqa: E402
from vgen.items import identity  # noqa: E402

# Immutable: the retired official and dev draws.
ARCHIVES = [ROOT / "items" / "retired-0b63d4ba" / "dev-seed3.manifest.jsonl",
            ROOT / "items" / "retired-0b63d4ba" / "eval-seed2.manifest.jsonl"]


def run(*args) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            status = filter_manifest.main([str(a) for a in args])
        except SystemExit as e:
            print(e.code, file=err)
            status = 1 if e.code else 0
    return status, out.getvalue(), err.getvalue()


def expected_reason(r: dict) -> str | None:
    """Why a dev rebuild drops an archived row, decided here from the row alone."""
    p = r["params"]
    if SPLIT[r["family"]] == "train":
        return "family not eligible for dev"
    if r["family"] == "absdiff" and p["flag"]:
        return "absdiff: not a dev draw"
    if r["family"] == "hamming" and (p["code"], p["op"]) == ("8_4", "decode"):
        return "hamming: refused shape"
    return None


def write_manifest(path: Path, rows: list, split: str = "eval", kept: int | None = None) -> Path:
    header = {"split": split, "kept": len(rows) if kept is None else kept}
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in [header] + rows))
    return path


class FilterManifest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.out, self.log = self.tmp / "m.jsonl", self.tmp / "dropped.json"

    def test_archives_give_one_dev_source_with_exactly_the_expected_drops(self):
        before = [a.read_bytes() for a in ARCHIVES]
        status, printed, _ = run("--split", "dev", "--out", self.out, "--log", self.log, *ARCHIVES)
        self.assertEqual(status, 0)
        rows = [(a, i, r) for a in ARCHIVES for i, r in enumerate(generate.manifest_rows(a), start=1)]
        want = {}
        for _, _, r in rows:
            if expected_reason(r):
                want[expected_reason(r)] = want.get(expected_reason(r), 0) + 1
        summary = json.loads(printed)
        self.assertEqual(summary["dropped"], want)
        self.assertEqual(set(want),
                         {"family not eligible for dev", "absdiff: not a dev draw", "hamming: refused shape"})
        kept = generate.manifest_rows(self.out)
        self.assertEqual([r["id"] for r in kept], [r["id"] for _, _, r in rows if not expected_reason(r)])
        self.assertEqual(summary["kept"], len(rows) - sum(want.values()))
        for r in kept:
            validate_params(FAMILIES[r["family"]], r["params"], "eval")
        # Provenance: every kept row names its archive, the archive's sha256 and its row there.
        by_place = {(str(a.relative_to(ROOT)), i): r["id"] for a, i, r in rows}
        for r in kept:
            self.assertEqual(by_place[(r["source"]["manifest"], r["source"]["row"])], r["id"])
        header = json.loads(self.out.read_text().splitlines()[0])
        generate.verify_sources(self.out, header, kept)
        self.assertEqual([a.read_bytes() for a in ARCHIVES], before, "the archives are never written")

    def test_drop_ids_are_logged_as_hand_heldout_matches(self):
        rows = generate.manifest_rows(ARCHIVES[0])
        eligible = [r for r in rows if not expected_reason(r)]
        chosen = [eligible[0]["id"], eligible[5]["id"]]
        ids = self.tmp / "ids.json"
        ids.write_text(json.dumps(chosen))
        _, plain, _ = run("--split", "dev", "--out", self.out, "--log", self.log, ARCHIVES[0])
        status, printed, _ = run("--split", "dev", "--out", self.out, "--log", self.log, "--drop-ids", ids,
                                 ARCHIVES[0])
        self.assertEqual(status, 0)
        summary = json.loads(printed)
        self.assertEqual(summary["dropped"]["matches a hand-heldout task"], 2)
        self.assertEqual(summary["kept"], json.loads(plain)["kept"] - 2)
        self.assertFalse(set(chosen) & {r["id"] for r in generate.manifest_rows(self.out)})
        logged = [d for d in json.loads(self.log.read_text()) if d["reason"] == "matches a hand-heldout task"]
        self.assertEqual(sorted(d["row"]["id"] for d in logged), sorted(chosen))
        header = json.loads(self.out.read_text().splitlines()[0])
        self.assertEqual(header["dropped_ids"]["sha256"], generate.sha256_of(ids))

    def test_drop_ids_must_name_source_rows(self):
        ids = self.tmp / "ids.json"
        ids.write_text(json.dumps(["0" * 16]))
        self.out.write_text("an older run's manifest\n")
        status, _, err = run("--split", "dev", "--out", self.out, "--log", self.log, "--drop-ids", ids, ARCHIVES[0])
        self.assertEqual(status, 1)
        self.assertIn("no source holds", err)
        self.assertFalse(self.out.exists())

    def test_a_repeated_identity_is_dropped(self):
        status, printed, _ = run("--split", "dev", "--out", self.out, "--log", self.log, ARCHIVES[0], ARCHIVES[0])
        self.assertEqual(status, 0)
        summary = json.loads(printed)
        self.assertEqual(summary["dropped"]["duplicate identity"], summary["kept"])

    def test_nothing_left_fails_and_removes_an_older_output(self):
        self.out.write_text("an older run's manifest\n")
        status, _, _ = run("--split", "val", "--out", self.out, "--log", self.log, ARCHIVES[0])  # no val family
        self.assertEqual(status, 1)
        self.assertFalse(self.out.exists())
        self.assertTrue(json.loads(self.log.read_text()))

    def test_aliased_paths_are_refused(self):
        src = self.tmp / "src.jsonl"
        shutil.copy(ARCHIVES[0], src)
        link = self.tmp / "link.jsonl"
        link.symlink_to(src)
        tmp_named = self.tmp / "named.jsonl.tmp"  # a source where --out named.jsonl writes its temporary file
        shutil.copy(ARCHIVES[0], tmp_named)
        before = src.read_bytes(), tmp_named.read_bytes()
        cases = (("out is a source", src, self.log, src), ("log is a source", self.out, src, src),
                 ("out links to a source", link, self.log, src), ("out is the log", self.out, self.out, src),
                 ("out's temporary file is the log", self.tmp / "x.jsonl", self.tmp / "x.jsonl.tmp", src),
                 ("out's temporary file is a source", self.tmp / "named.jsonl", self.log, tmp_named))
        for name, out, log, source in cases:
            with self.subTest(name):
                status, _, err = run("--split", "dev", "--out", out, "--log", log, source)
                self.assertEqual(status, 1)
                self.assertRegex(err, "never written|is also")
        self.assertEqual((src.read_bytes(), tmp_named.read_bytes()), before)

    def test_malformed_parameters_are_a_logged_drop(self):
        p = {"n": 8, "form": "galois", "dir": "left", "taps": None, "seed": 1, "load": False, "reset_low": False}
        good = {"n": 4, "count": "ones"}
        src = write_manifest(self.tmp / "src.jsonl", [{"id": identity("lfsr", p), "family": "lfsr", "params": p},
                                                      {"id": identity("bitcount", good), "family": "bitcount",
                                                       "params": good}], split="train")
        status, printed, _ = run("--split", "train", "--out", self.out, "--log", self.log, src)
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(printed)["dropped"], {"lfsr: not a train draw": 1})
        self.assertIn("malformed", json.loads(self.log.read_text())[0]["detail"])

    def test_a_source_that_fails_the_strict_reader_is_refused(self):
        good = {"n": 4, "count": "ones"}
        row = {"id": identity("bitcount", good), "family": "bitcount", "params": good}
        for name, rows, kept in (("duplicate", [row, row], 2), ("no kept", [row], None)):
            with self.subTest(name):
                src = write_manifest(self.tmp / f"{name}.jsonl", rows, split="train")
                if kept is None:
                    src.write_text(json.dumps({"split": "train"}) + "\n" + json.dumps(row) + "\n")
                status, _, err = run("--split", "train", "--out", self.out, "--log", self.log, src)
                self.assertEqual(status, 1)
                self.assertIn("cannot read a source manifest", err)


class VerifiedSources(unittest.TestCase):
    """generate.py rebuilds a filtered manifest only while its recorded sources check out."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.src = self.tmp / "src.jsonl"
        shutil.copy(ARCHIVES[0], self.src)
        self.out = self.tmp / "m.jsonl"
        status, _, _ = run("--split", "dev", "--out", self.out, "--log", self.tmp / "log.json", self.src)
        self.assertEqual(status, 0)

    def verify(self):
        header, rows = generate.tasksets.read_rows(self.out)
        generate.verify_sources(self.out, header, rows)

    def test_an_edited_source_is_refused(self):
        self.verify()
        self.src.write_text(self.src.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "changed since it was filtered"):
            self.verify()

    def test_a_row_with_another_source_hash_is_refused(self):
        lines = self.out.read_text().splitlines()
        row = json.loads(lines[1])
        row["source"]["sha256"] = "0" * 64
        self.out.write_text("\n".join([lines[0], json.dumps(row), *lines[2:]]) + "\n")
        with self.assertRaisesRegex(ValueError, "no verifiable source"):
            self.verify()

    def test_a_changed_or_missing_drop_list_is_refused(self):
        ids = self.tmp / "ids.json"
        ids.write_text(json.dumps([generate.manifest_rows(self.src)[0]["id"]]))
        status, _, _ = run("--split", "dev", "--out", self.out, "--log", self.tmp / "log.json", "--drop-ids", ids,
                           self.src)
        self.assertEqual(status, 0)
        self.verify()
        ids.write_text(json.dumps([]))
        with self.assertRaisesRegex(ValueError, "drop list .* missing or changed"):
            self.verify()
        ids.unlink()
        with self.assertRaisesRegex(ValueError, "drop list .* missing or changed"):
            self.verify()

    def test_a_row_pointing_elsewhere_is_refused(self):
        lines = self.out.read_text().splitlines()
        row = json.loads(lines[1])
        row["source"]["row"] += 1
        self.out.write_text("\n".join([lines[0], json.dumps(row), *lines[2:]]) + "\n")
        with self.assertRaisesRegex(ValueError, "no verifiable source"):
            self.verify()


class StrictRebuild(unittest.TestCase):
    """generate.py --from-manifest takes a filtered source whole and refuses rows it would have had to skip."""

    def test_the_committed_dev_source_is_rebuildable_whole(self):
        source = ROOT / "data" / "dev-source.manifest.jsonl"
        drawn, sources = generate.rebuild_jobs([source], "dev", generate.eligible("dev"), frozenset())
        self.assertEqual(len(drawn), len(generate.manifest_rows(source)))
        self.assertEqual(len(sources), len(drawn))

    def test_unfiltered_archives_are_refused(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaisesRegex(SystemExit, "not eligible for split"):
            generate.rebuild_jobs(ARCHIVES, "dev", generate.eligible("dev"), frozenset())

    def test_a_row_in_two_sources_is_refused(self):
        source = ROOT / "data" / "dev-source.manifest.jsonl"
        with self.assertRaisesRegex(SystemExit, "listed twice"):
            generate.rebuild_jobs([source, source], "dev", generate.eligible("dev"), frozenset())


if __name__ == "__main__":
    unittest.main()
