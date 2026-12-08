"""general_prepare over a tiny offline raw cache: strata, the selection digest the gate checks, and the refusal of a
size larger than the source. Nothing is downloaded: the raw files are written here (parquet through pyarrow). Skipped
when pyarrow is not installed, since general_prepare needs it."""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eval import general_check as g  # noqa: E402

HAVE_PYARROW = importlib.util.find_spec("pyarrow") is not None
if HAVE_PYARROW:
    import pyarrow  # noqa: E402
    import pyarrow.parquet as pq  # noqa: E402

    from eval import general_prepare as gp  # noqa: E402

SMALL = {"ifeval": 3, "mmlupro": 4, "gsm8k": 2, "bfcl_simple": 2, "bfcl_multiple": 1}


def write_raw(out: Path) -> None:
    def put(area, i, rows, jsonl):
        repo, rev, paths = gp.SOURCES[area]
        path = out / "raw" / repo.replace("/", "__") / rev / paths[i]
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".parquet":
            pq.write_table(pyarrow.Table.from_pylist(rows), path)
        else:
            path.write_text("".join(json.dumps(r) + "\n" for r in rows) if jsonl else json.dumps(rows))

    put("ifeval", 0, [{"key": k, "prompt": f"p{k}", "instruction_id_list": [], "kwargs": []} for k in range(5)], True)
    put("mmlupro", 0, [{"question_id": q, "question": "q", "options": ["a", "b"], "answer": "A",
                        "category": "law" if q % 2 else "math"} for q in range(8)], False)
    put("gsm8k", 0, [{"question": f"q{i}", "answer": f"work #### {i},000"} for i in range(4)], False)
    for i, kind in ((0, "simple"), (2, "multiple")):
        put("bfcl", i, [{"id": f"{kind}_{j}", "question": [[{"role": "user", "content": "c"}]], "function": []}
                        for j in range(3)], True)
        put("bfcl", i + 1, [{"id": f"{kind}_{j}", "ground_truth": [{"f": {}}]} for j in range(3)], True)


@unittest.skipUnless(HAVE_PYARROW, "pyarrow not installed (general_prepare needs it)")
class Prepare(unittest.TestCase):
    def test_offline_prepare(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(g.SIZES, SMALL), patch.dict(gp.SIZES, SMALL):
            out = Path(tmp)
            write_raw(out)
            manifest = gp.prepare(out)
            items, digest = g.load_items(out)  # complete, unique, every area, matches selection.json
            self.assertEqual(digest, manifest["selection_digest"])
            strata = {(it["area"], it["stratum"]) for it in items}
            self.assertEqual(strata, {("ifeval", "all"), ("gsm8k", "all"), ("mmlupro", "law"), ("mmlupro", "math"),
                                      ("bfcl", "simple"), ("bfcl", "multiple")})
            self.assertEqual(len(items), 12)
            self.assertTrue(all(it["gold"].isdigit() for it in items if it["area"] == "gsm8k"))
            self.assertEqual(gp.prepare(out)["selection_digest"], digest)  # reproducible
            with patch.dict(gp.SIZES, {"gsm8k": 5}), self.assertRaisesRegex(SystemExit, "gsm8k: 5 requested"):
                gp.prepare(out)


if __name__ == "__main__":
    unittest.main()
