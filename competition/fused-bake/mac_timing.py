"""Mac component timing of the packed raw-text bake: Halo's base pipeline rebuilt on `datasets` (A), the public batched
encode (B), the fused pass on a loaded dataset (C) and the fused pass on a streamed parquet column (D). Not the kit: no
CPU pinning, no Halo import. Every arm must give the same packed table, schema included.

Usage: python mac_timing.py <tokenizer_dir> <sample.parquet> [--workers 8] [--repeats 3] [--arms ABCD]
"""

import argparse
import functools
import hashlib
import json
import os
import resource
import shutil
import statistics
import tempfile
import time

os.environ["TOKENIZERS_PARALLELISM"] = "false"

import datasets  # noqa: E402
import multiprocess  # noqa: E402
import numpy as np  # noqa: E402
import pyarrow as pa  # noqa: E402
import pyarrow.compute as pc  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from datasets import Dataset, DatasetDict  # noqa: E402
from datasets.table import InMemoryTable  # noqa: E402
from transformers import AutoTokenizer  # noqa: E402
from trl.data_utils import _pack_bfd  # noqa: E402

SEQ_LENGTH = 4096
PACK_BATCH_ROWS = 1000  # datasets' map batch_size default, Halo's _PACK_BATCH_ROWS
PACKER = functools.partial(_pack_bfd, on_seq_length_overflow="truncate")

# Forked workers read these, as Halo's would after the tokenizer is loaded.
_tokenizer = None
_texts: pa.ChunkedArray | None = None


def _cpu_seconds() -> float:
    own, kids = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return own.ru_utime + own.ru_stime + kids.ru_utime + kids.ru_stime


def _base_row(row, tokenizer, eos_id):
    """Halo's build_text_row_processor at truncate=False (text_rows.py:166-180)."""
    text = row.get("text")
    if not isinstance(text, str) or not text:
        return {"input_ids": None, "attention_mask": None}
    ids = tokenizer(text, add_special_tokens=False, truncation=False)["input_ids"] + [eos_id]
    return {"input_ids": ids, "attention_mask": [1] * len(ids)}


def _is_valid(row):
    ids, mask = row.get("input_ids"), row.get("attention_mask")
    return bool(ids) and (mask is None or any(mask))


def _pack_starts(batch_starts, rows):
    starts = batch_starts.column("batch_start").to_pylist()
    return pa.concat_tables([PACKER(rows[s : s + PACK_BATCH_ROWS], SEQ_LENGTH) for s in starts])


def _pack_dataset(documents: Dataset, workers: int) -> Dataset:
    """Halo's coordinated_pack: one map task per 1,000-row batch of the kept rows (coordinated_map.py:446-463)."""
    starts = Dataset.from_dict({"batch_start": list(range(0, len(documents), PACK_BATCH_ROWS))})
    pack = functools.partial(_pack_starts, rows=documents.with_format("arrow"))
    return starts.with_format("arrow").map(
        pack, batched=True, batch_size=1, remove_columns=["batch_start"], num_proc=workers
    )


def _load(sample: str, cache: str) -> Dataset:
    return datasets.load_dataset("parquet", data_files=sample, cache_dir=cache, split="train")


def arm_a(tokenizer, sample, workers, cache):
    rows = _load(sample, cache)
    mapped = rows.map(
        functools.partial(_base_row, tokenizer=tokenizer, eos_id=tokenizer.eos_token_id),
        remove_columns=rows.column_names,
        num_proc=workers,
    )
    kept = mapped.filter(_is_valid, num_proc=workers)
    return _pack_dataset(kept.remove_columns("attention_mask"), workers)


def _batched_encode(batch, tokenizer, eos_id):
    """The public trick: one encode_batch_fast per map batch, rejected rows dropped inside the map."""
    texts = [t for t in batch["text"] if isinstance(t, str) and t]
    encodings = tokenizer.backend_tokenizer.encode_batch_fast(texts, add_special_tokens=False)
    return {"input_ids": [e.ids + [eos_id] for e in encodings]}


def arm_b(tokenizer, sample, workers, cache):
    rows = _load(sample, cache)
    mapped = rows.map(
        functools.partial(_batched_encode, tokenizer=tokenizer, eos_id=tokenizer.eos_token_id),
        batched=True,
        remove_columns=rows.column_names,
        num_proc=workers,
    )
    return _pack_dataset(mapped, workers)


def _fused_task(bounds):
    """Encode, append EOS and pack one batch of kept rows; the packed table is all that leaves the worker."""
    start, stop = bounds
    texts = _texts[start:stop].to_pylist()
    encodings = _tokenizer.backend_tokenizer.encode_batch_fast(texts, add_special_tokens=False)
    lengths = np.fromiter((len(e.ids) + 1 for e in encodings), dtype=np.int32, count=len(encodings))
    offsets = np.zeros(len(encodings) + 1, dtype=np.int32)
    np.cumsum(lengths, out=offsets[1:])
    values = np.empty(offsets[-1], dtype=np.int32)
    for i, e in enumerate(encodings):
        values[offsets[i] : offsets[i + 1] - 1] = e.ids
    values[offsets[1:] - 1] = _tokenizer.eos_token_id
    documents = pa.table({"input_ids": pa.ListArray.from_arrays(pa.array(offsets), pa.array(values))})
    return PACKER(documents, SEQ_LENGTH)


def _fused(texts: pa.ChunkedArray, tokenizer, workers) -> Dataset:
    global _tokenizer, _texts
    kept = texts.filter(pc.and_(pc.is_valid(texts), pc.greater(pc.utf8_length(texts), 0)))
    _tokenizer, _texts = tokenizer, kept
    bounds = [(s, min(s + PACK_BATCH_ROWS, len(kept))) for s in range(0, len(kept), PACK_BATCH_ROWS)]
    with multiprocess.get_context("fork").Pool(workers) as pool:
        packed = pa.concat_tables(pool.imap(_fused_task, bounds, chunksize=1))
    return Dataset(InMemoryTable(packed))


def arm_c(tokenizer, sample, workers, cache):
    return _fused(_load(sample, cache).data.column("text"), tokenizer, workers)


def arm_d(tokenizer, sample, workers, cache):
    return _fused(pq.read_table(sample, columns=["text"]).column("text"), tokenizer, workers)


ARMS = {"A": arm_a, "B": arm_b, "C": arm_c, "D": arm_d}


def digest(table: Dataset) -> dict:
    """sha256 over each row's length and ids, for input_ids then seq_lengths in row order, plus rows, tokens and the
    two columns' features."""
    sha = hashlib.sha256()
    for name in ("input_ids", "seq_lengths"):
        column = table.data.column(name).combine_chunks()
        sha.update(pc.list_value_length(column).to_numpy(zero_copy_only=False).astype(np.int64).tobytes())
        sha.update(pc.list_flatten(column).to_numpy().astype(np.int64).tobytes())
    return {
        "rows": len(table),
        "tokens": int(pc.sum(pc.list_value_length(table.data.column("input_ids"))).as_py()),
        "sha256": sha.hexdigest()[:16],
        "schema": str({name: table.features[name] for name in ("input_ids", "seq_lengths")}),
    }


def run_once(arm: str, tokenizer_dir: str, sample: str, workers: int) -> dict:
    """One cold bake: fresh cache and output directory, timed from the tokenizer load to the artifact read back."""
    scratch = tempfile.mkdtemp(prefix=f"bake-{arm}-")
    try:
        cpu0, wall0 = _cpu_seconds(), time.perf_counter()
        tokenizer = AutoTokenizer.from_pretrained(tokenizer_dir)
        packed = ARMS[arm](tokenizer, sample, workers, os.path.join(scratch, "cache"))
        DatasetDict({"train": packed}).save_to_disk(os.path.join(scratch, "out"))
        train = datasets.load_from_disk(os.path.join(scratch, "out"))["train"]
        wall, cpu = time.perf_counter() - wall0, _cpu_seconds() - cpu0
        load = round(os.getloadavg()[0], 1)
        return {"arm": arm, "wall_s": round(wall, 3), "cpu_s": round(cpu, 3), "load_1m": load, **digest(train)}
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("tokenizer_dir")
    parser.add_argument("sample")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--arms", default="ABCD")
    parser.add_argument("--out", default=None, help="write every run as JSON lines here")
    args = parser.parse_args()
    datasets.disable_progress_bars()
    multiprocess.set_start_method("fork", force=True)  # as on the kit's Linux host, for every arm alike

    results = []
    for repeat in range(args.repeats):
        order = args.arms if repeat % 2 == 0 else args.arms[::-1]  # alternate which arm goes first
        for arm in order:
            result = run_once(arm, args.tokenizer_dir, args.sample, args.workers) | {"repeat": repeat}
            print(json.dumps(result), flush=True)
            results.append(result)
            if args.out:
                with open(args.out, "a") as f:
                    f.write(json.dumps(result) + "\n")

    reference = next(r for r in results if r["arm"] == args.arms[0])
    medians = {a: statistics.median(r["wall_s"] for r in results if r["arm"] == a) for a in args.arms}
    for arm in args.arms:
        runs = [r for r in results if r["arm"] == arm]
        same = all((r["rows"], r["tokens"], r["sha256"], r["schema"]) ==
                   (reference["rows"], reference["tokens"], reference["sha256"], reference["schema"]) for r in runs)
        cpu = statistics.median(r["cpu_s"] for r in runs)
        # Per repeat, against the first arm of the same repeat, so both share that window's load.
        ratios = sorted(
            next(x["wall_s"] for x in results if x["arm"] == args.arms[0] and x["repeat"] == r["repeat"]) / r["wall_s"]
            for r in runs
        )
        loads = [r["load_1m"] for r in runs]
        print(f"{arm}: median wall {medians[arm]:6.2f} s  cpu {cpu:6.1f} s  "
              f"vs {args.arms[0]} {medians[args.arms[0]] / medians[arm]:.2f}x (per repeat {ratios[0]:.2f}-{ratios[-1]:.2f})  "
              f"load {min(loads)}-{max(loads)}  identical={same}")


if __name__ == "__main__":
    main()
