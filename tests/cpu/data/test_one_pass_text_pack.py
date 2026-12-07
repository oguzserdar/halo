#!/usr/bin/env python
"""The one-pass raw-text bake (:func:`halo.data.preprocessed.tokenization.tokenize_and_pack_text_dataset`) writes the
rows, schema and format that :func:`tokenize_dataset` then ``coordinated_pack`` write, and the bake falls back to those
passes wherever it could not."""

from __future__ import annotations

import multiprocessing
import os
import time
from pathlib import Path
from typing import get_args

import multiprocess
import numpy as np
import pyarrow as pa
import pytest
import tokenizers
from datasets import Dataset, DatasetDict, Features, List, Value, concatenate_datasets, load_from_disk
from filelock import FileLock

from halo.data.pipeline import coordinated_map
from halo.data.pipeline.coordinated_map import (
    coordinated_pack,
    coordinated_tokenize_and_pack_texts,
    scratch_dataset_maps,
)
from halo.data.pipeline.map_cache_key import rank_stable_dataset_id
from halo.data.preprocessed import preparation, tokenization
from halo.data.preprocessed.metadata import PreprocessingConfig, _PackingStrategy, load_preprocessed_metadata
from halo.data.preprocessed.tokenization import (
    resolve_one_pass_pack_refusal,
    tokenize_and_pack_text_dataset,
    tokenize_dataset,
)
from tests.common.models import GPT_OSS_20B_OPENAI, QWEN3_0_6B
from tests.common.tokenizers import load_cached_tokenizer

# The reference row's tokenizer family beside the suite's default.
_TOKENIZERS = [QWEN3_0_6B, GPT_OSS_20B_OPENAI]
# Past two 1,000-row pack batches and not a multiple of one, so the last batch is partial.
_ROWS = 2_503
_SEQ_LENGTH = 64
# Rejected rows on both sides of each batch boundary: dropping them must move every later boundary alike.
_REJECTED = {0: "", 999: "", 1_000: None, 1_001: "", 1_999: None, 2_502: ""}

forks = pytest.mark.skipif(
    "fork" not in multiprocessing.get_all_start_methods(), reason="the one-pass bake forks its workers, as on Linux"
)


def _texts(rows: int = _ROWS, seed: int = 0) -> list[str | None]:
    rng = np.random.default_rng(seed)
    words = ["alpha", "beta", "gamma", "δέλτα", "数据", "token", "\n", "  ", "end."]
    texts = [" ".join(rng.choice(words, size=int(rng.integers(1, 120)))) for _ in range(rows)]
    fixed = {17: "   ", 400: "word " * 500} | _REJECTED  # whitespace only, kept; far past the pack length
    for index, text in fixed.items():
        if index < rows:
            texts[index] = text
    return texts


def _config(strategy: str = "bfd", num_proc: int = 1, **overrides) -> PreprocessingConfig:
    fields = {
        "model_name_or_path": QWEN3_0_6B,
        "mode": "text",
        "text_field": "text",
        "append_eos": True,
        "pack_sequences": True,
        "packing_strategy": strategy,
        "max_length": _SEQ_LENGTH,
        "num_proc": num_proc,
    }
    return PreprocessingConfig(**(fields | overrides))


def _two_pass(dataset: Dataset, tokenizer, config: PreprocessingConfig) -> Dataset:
    tokenized = tokenize_dataset(dataset, tokenizer, config)
    return coordinated_pack(tokenized, _SEQ_LENGTH, config.packing_strategy, num_proc=config.num_proc)


def _first_difference(actual: Dataset, expected: Dataset) -> str | None:
    if actual.data.schema != expected.data.schema:  # physical field order and Arrow types, not only the features
        return f"Arrow schema {actual.data.schema} vs {expected.data.schema}"
    if actual.features != expected.features:
        return f"features {actual.features} vs {expected.features}"
    if actual.format != expected.format:
        return f"format {actual.format} vs {expected.format}"
    if len(actual) != len(expected):
        return f"{len(actual)} vs {len(expected)} rows"
    for column in expected.column_names:
        for index, (a, e) in enumerate(zip(actual[column], expected[column], strict=True)):
            if a != e:
                return f"{column} differs first at row {index}"
    return None


def _compare_bakes(dataset: Dataset, model: str, strategy: str, num_proc: int, scratch: Path) -> str | None:
    tokenizer = load_cached_tokenizer(model)
    config = _config(strategy, num_proc, model_name_or_path=model)
    with scratch_dataset_maps(str(scratch)):
        assert resolve_one_pass_pack_refusal(dataset, tokenizer, config) is None
        eos = tokenizer.eos_token_id  # after the gate, as the dispatch reads it
        return _first_difference(
            tokenize_and_pack_text_dataset(dataset, tokenizer, config, eos), _two_pass(dataset, tokenizer, config)
        )


@forks
@pytest.mark.parametrize("num_proc", [1, 3])
@pytest.mark.parametrize("strategy", get_args(_PackingStrategy))
@pytest.mark.parametrize("model", _TOKENIZERS)
def test_one_pass_writes_the_two_pass_rows(model: str, strategy: str, num_proc: int, tmp_path: Path) -> None:
    difference = _compare_bakes(Dataset.from_dict({"text": _texts()}), model, strategy, num_proc, tmp_path / "maps")
    assert difference is None, f"{model}, {strategy}, {num_proc} workers: {difference}"


@forks
def test_many_batches_over_many_chunks_keep_their_order(tmp_path: Path) -> None:
    """Nine batches across four Arrow chunks at two workers: past the four batches in flight, so finished batches
    wait behind slower ones and the gather crosses chunk edges inside a batch."""
    parts = [Dataset.from_dict({"text": _texts(2_201, seed)}) for seed in range(4)]
    dataset = concatenate_datasets(parts)
    assert dataset.data.column("text").num_chunks >= 4, "test setup: the text column should span several chunks"
    difference = _compare_bakes(dataset, QWEN3_0_6B, "bfd", 2, tmp_path / "maps")
    assert difference is None, difference


def test_identical_bakes_key_their_later_maps_alike(tmp_path: Path) -> None:
    """The returned dataset is keyed by its content, not its UUID-named file: a direct caller's next coordinated map
    keys two identical bakes alike and a changed one otherwise."""
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    texts = _texts(300)
    changed = [*texts[:5], "omega " + str(texts[5]), *texts[6:]]

    def bake(rows: list[str | None], name: str) -> str:
        with scratch_dataset_maps(str(tmp_path / name)):
            packed = tokenize_and_pack_text_dataset(
                Dataset.from_dict({"text": rows}), tokenizer, _config(), tokenizer.eos_token_id
            )
        return rank_stable_dataset_id(packed)

    one, again, other = bake(texts, "one"), bake(texts, "again"), bake(changed, "other")
    assert one == again, f"{one} vs {again}"
    assert one != other


# Set by the second batch once it is packed; the first batch waits for it, so it finishes after a later one.
_SECOND_BATCH_DONE = multiprocessing.get_context("fork").Event()


def _first_batch_finishes_last(bounds: tuple[int, int], seq_length: int, strategy: str):
    if bounds[0] == 0:
        assert _SECOND_BATCH_DONE.wait(60), "the second batch never finished"
    packed = coordinated_map._encode_and_pack_batch(coordinated_map._pack_worker_inputs, bounds, seq_length, strategy)
    if bounds[0] == 1_000:
        _SECOND_BATCH_DONE.set()
    return packed


@forks
def test_batches_finishing_out_of_order_are_written_in_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The first batch finishes after every later one in flight: the rows still come out in batch order."""
    _SECOND_BATCH_DONE.clear()
    monkeypatch.setattr(coordinated_map, "_encode_and_pack_worker_batch", _first_batch_finishes_last)
    difference = _compare_bakes(Dataset.from_dict({"text": _texts()}), QWEN3_0_6B, "bfd", 3, tmp_path / "maps")
    assert difference is None, difference


@forks
def test_the_bake_saves_what_the_two_pass_bake_saves(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Through preprocess_dataset's own dispatch, saved and read back: rows, features, format and the metadata. An
    identical one-pass bake saves the same fingerprint, which keys the training loader's caches; one changed token
    saves another."""
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    config = _config("bfd", 3)
    texts = _texts()
    changed = list(texts)
    changed[5] = "omega " + str(changed[5])
    one_pass_calls = []
    one_pass = preparation.tokenize_and_pack_text_dataset
    monkeypatch.setattr(
        preparation, "tokenize_and_pack_text_dataset", lambda *a, **k: one_pass_calls.append(1) or one_pass(*a, **k)
    )

    def bake(side: str, rows: list[str | None]) -> Dataset:
        with scratch_dataset_maps(str(tmp_path / f"{side}-maps")):
            dataset = DatasetDict({"train": Dataset.from_dict({"text": rows})})
            preparation.preprocess_dataset(dataset, tokenizer, config, output_dir=str(tmp_path / side))
        return load_from_disk(str(tmp_path / side))["train"]

    one, again, other = bake("one", texts), bake("again", texts), bake("other", changed)
    assert len(one_pass_calls) == 3, "the dispatch did not take the one-pass bake"
    assert one._fingerprint == again._fingerprint, f"{one._fingerprint} vs {again._fingerprint}"
    assert one._fingerprint != other._fingerprint, "a changed token kept the fingerprint"
    monkeypatch.setattr(preparation, "resolve_one_pass_pack_refusal", lambda *_: "forced two passes")
    two = bake("two", texts)
    assert len(one_pass_calls) == 3, "the forced two-pass bake ran the one-pass bake"
    assert (difference := _first_difference(one, two)) is None, difference
    stamps = [load_preprocessed_metadata(str(tmp_path / side)) for side in ("one", "two")]
    for stamp in stamps:
        stamp.created_at = None
    assert stamps[0] == stamps[1]


def test_every_row_rejected_takes_the_two_passes_and_their_error(tmp_path: Path) -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    dataset = Dataset.from_dict({"text": ["", None, ""]})
    with scratch_dataset_maps(str(tmp_path / "maps")):
        assert "no kept text" in _refusal(dataset)
        with pytest.raises(ValueError, match=r"Every example in the 'train' split was dropped during tokenization"):
            tokenize_dataset(dataset, tokenizer, _config())


def _refusal(dataset: Dataset, tokenizer=None, **overrides) -> str | None:
    return resolve_one_pass_pack_refusal(dataset, tokenizer or load_cached_tokenizer(QWEN3_0_6B), _config(**overrides))


@pytest.mark.parametrize(
    ("overrides", "fragment"),
    [
        ({"append_eos": False}, "no EOS"),
        ({"pack_sequences": False}, "packed raw-text"),
        ({"tokenizer_backend": "gigatoken"}, "tokenizer_backend"),
    ],
)
def test_a_config_one_pass_could_change_takes_the_two_passes(overrides: dict, fragment: str) -> None:
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), **overrides)
    assert refusal is not None and fragment in refusal, refusal


@pytest.mark.parametrize(
    ("dataset", "fragment"),
    [
        (Dataset.from_dict({"text": [1, 2]}), "not plain strings"),
        (Dataset.from_dict({"text": [["x"], ["y"]]}), "not plain strings"),
        (Dataset.from_dict({"text": [{"value": "x"}, {"value": "y"}]}), "not plain strings"),
        (
            Dataset.from_dict(
                {"text": ["a", "b"], "input_ids": [[0], [1]]},
                features=Features({"text": Value("string"), "input_ids": List(Value("int64"))}),
            ),
            "input_ids",
        ),
        (Dataset.from_dict({"text": ["a", "b"]}).with_format("numpy"), "format or transform"),
    ],
)
def test_a_split_one_pass_could_read_otherwise_takes_the_two_passes(dataset: Dataset, fragment: str) -> None:
    refusal = _refusal(dataset)
    assert refusal is not None and fragment in refusal, refusal


def test_a_transformed_split_takes_the_two_passes() -> None:
    dataset = Dataset.from_dict({"text": ["hello", "there"]})
    dataset.set_transform(lambda batch: {"text": [text.upper() for text in batch["text"]]})
    refusal = _refusal(dataset)
    assert refusal is not None and "format or transform" in refusal, refusal


def test_a_tokenizer_splitting_special_tokens_takes_the_two_passes(tmp_path: Path) -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    tokenizer.split_special_tokens = True
    with scratch_dataset_maps(str(tmp_path / "maps")):  # past the split checks, to the backend's
        refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "special tokens" in refusal, refusal


def test_a_bake_without_a_scratch_directory_takes_the_two_passes() -> None:
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}))
    assert refusal is not None and "scratch" in refusal, refusal


def test_a_tokenizer_class_replacing_its_encode_path_takes_the_two_passes() -> None:
    """Code Llama's class replaces _encode_plus to split infilling text, which the batch encode would skip."""
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    parent = type(tokenizer)
    tokenizer.__class__ = type(
        "InfillingTokenizer", (parent,), {"_encode_plus": lambda self, *a, **k: parent._encode_plus(self, *a, **k)}
    )
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "_encode_plus" in refusal, refusal


def test_an_index_mapped_split_takes_the_two_passes() -> None:
    """A --test_size split selects rows through an indices mapping; reading its text whole would gather every row."""
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two", "three"]}).select([2, 0]))
    assert refusal is not None and "index-mapped" in refusal, refusal


def test_a_tokenizer_instance_replacing_its_encode_path_takes_the_two_passes() -> None:
    """A patch on the instance, which the class comparison cannot see, refused by name before any probe."""
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    encode = tokenizer._encode_plus
    tokenizer._encode_plus = lambda *args, **kwargs: encode(*args, **kwargs)
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "_encode_plus" in refusal, refusal


def test_a_tokenizer_whose_call_differs_from_its_batch_encode_takes_the_two_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The probe alone: with the named-path check emptied, a changed encode is still refused by comparing both."""
    monkeypatch.setattr(tokenization, "_BACKEND_ENCODE_PATH", ())
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    encode = tokenizer._encode_plus

    def adding_a_token(*args, **kwargs):
        encoding = encode(*args, **kwargs)
        encoding["input_ids"] = [*encoding["input_ids"], 0]
        return encoding

    tokenizer._encode_plus = adding_a_token
    with scratch_dataset_maps(str(tmp_path / "maps")):
        refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "other ids" in refusal, refusal


def test_an_unset_start_method_is_read_as_the_platform_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(multiprocessing, "get_start_method", lambda allow_none=False: None)
    monkeypatch.setattr(multiprocessing, "get_all_start_methods", lambda: ["spawn", "fork"])
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), num_proc=3)
    assert refusal is not None and "another way" in refusal, refusal


def test_one_worker_leaves_no_state_in_the_process(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOKENIZERS_PARALLELISM", "true")
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    with scratch_dataset_maps(str(tmp_path / "maps")):
        tokenize_and_pack_text_dataset(
            Dataset.from_dict({"text": _texts(50)}), tokenizer, _config(num_proc=1), tokenizer.eos_token_id
        )
    assert os.environ["TOKENIZERS_PARALLELISM"] == "true"
    assert not coordinated_map._pack_worker_inputs


@pytest.mark.parametrize(
    ("kept", "strategy", "message"), [([], "bfd", "has no rows"), ([0], "unknown", "Invalid packing strategy")]
)
def test_an_empty_split_or_unknown_strategy_raises_a_named_error(
    kept: list[int], strategy: str, message: str, tmp_path: Path
) -> None:
    texts = pa.chunked_array([pa.array(["one"])])
    with scratch_dataset_maps(str(tmp_path / "maps")), pytest.raises(ValueError, match=message):
        coordinated_tokenize_and_pack_texts(
            texts,
            np.array(kept, dtype=np.int64),
            load_cached_tokenizer(QWEN3_0_6B),
            64,
            strategy,
            "train",
            1,
            eos_token_id=0,
        )


def _subclass(tokenizer, name: str, members: dict):
    tokenizer.__class__ = type(name, (type(tokenizer),), members)
    return tokenizer


def test_a_tokenizer_with_a_second_backend_takes_the_two_passes(tmp_path: Path) -> None:
    """A subclass exposing another native tokenizer as ``backend_tokenizer`` would encode with it in the workers
    while its own call encodes with the first: refused by name, so no probe row count can miss it."""
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    other = load_cached_tokenizer(GPT_OSS_20B_OPENAI).backend_tokenizer
    _subclass(tokenizer, "TwoBackends", {"backend_tokenizer": property(lambda self: other)})
    with scratch_dataset_maps(str(tmp_path / "maps")):
        refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "backend_tokenizer" in refusal, refusal


def test_an_input_mode_hook_is_refused_before_any_call(tmp_path: Path) -> None:
    """The tokenizer's own call runs ``_switch_to_input_mode`` first; a class defining it is refused before the probe
    calls the tokenizer, so the two passes get it untouched."""
    calls = []
    tokenizer = _subclass(
        load_cached_tokenizer(QWEN3_0_6B), "InputModeHook", {"_switch_to_input_mode": lambda self: calls.append(1)}
    )
    with scratch_dataset_maps(str(tmp_path / "maps")):
        refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "_switch_to_input_mode" in refusal, refusal
    assert calls == [], "the gate called the tokenizer before refusing it"


_MARKER = "zebra-marker"


class _MarkerBackend:
    """The real backend, except that its batch encode gives the marker text one other id: the tokenizer's own call
    (which encodes through ``encode_batch``) is unchanged, and the first 32 rows hold no marker, so a probe passes."""

    def __init__(self, backend):
        self._backend = backend

    def __getstate__(self):  # the two passes send the tokenizer to their map workers
        return {"_backend": self._backend}

    def __setstate__(self, state):
        self._backend = state["_backend"]

    def encode_batch_fast(self, texts, **kwargs):
        encodings = self._backend.encode_batch_fast(texts, **kwargs)
        return [_Shifted(e) if _MARKER in text else e for e, text in zip(encodings, texts, strict=True)]

    def __getattr__(self, name):
        if name.startswith("__") or name == "_backend":  # unpickling looks these up before __setstate__
            raise AttributeError(name)
        return getattr(self._backend, name)


class _Shifted:
    def __init__(self, encoding):
        self.ids = [*encoding.ids, 0]

    def __len__(self):
        return len(self.ids)


@forks
def test_a_backend_adapter_takes_the_two_passes_through_the_dispatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Python object standing in for the native backend is refused before any probe, and the bake through
    preprocess_dataset then writes what a fresh, unwrapped tokenizer's two passes write."""
    texts = _texts(2_503)
    texts[40] = f"{_MARKER} {texts[40]}"  # past the probe's 32 kept rows
    config = _config("bfd", 2)
    one_pass_calls = []
    one_pass = preparation.tokenize_and_pack_text_dataset
    monkeypatch.setattr(
        preparation, "tokenize_and_pack_text_dataset", lambda *a, **k: one_pass_calls.append(1) or one_pass(*a, **k)
    )

    def bake(side: str, tokenizer) -> Dataset:
        with scratch_dataset_maps(str(tmp_path / f"{side}-maps")):
            dataset = DatasetDict({"train": Dataset.from_dict({"text": texts})})
            preparation.preprocess_dataset(dataset, tokenizer, config, output_dir=str(tmp_path / side))
        return load_from_disk(str(tmp_path / side))["train"]

    wrapped = load_cached_tokenizer(QWEN3_0_6B)
    wrapped._tokenizer = _MarkerBackend(wrapped._tokenizer)
    with scratch_dataset_maps(str(tmp_path / "probe-maps")):
        refusal = _refusal(Dataset.from_dict({"text": texts}), wrapped)
    assert refusal is not None and "not the tokenizers library's own Tokenizer" in refusal, refusal
    adapter = bake("adapter", wrapped)
    assert one_pass_calls == [], "the dispatch took the one pass for an adapter backend"
    monkeypatch.setattr(preparation, "resolve_one_pass_pack_refusal", lambda *_: "forced two passes")
    fresh = bake("fresh", load_cached_tokenizer(QWEN3_0_6B))
    assert (difference := _first_difference(adapter, fresh)) is None, difference


def test_a_patched_or_custom_native_backend_takes_the_two_passes(tmp_path: Path) -> None:
    """The native Tokenizer itself, with a method patched on the instance or a custom Python normalizer (which can keep
    state across calls): refused before any probe."""
    patched = load_cached_tokenizer(QWEN3_0_6B)
    try:
        patched.backend_tokenizer.encode_batch_fast = lambda texts, **kwargs: []
    except AttributeError:
        patched = None  # this tokenizers build gives the native object no instance dictionary
    custom = load_cached_tokenizer(QWEN3_0_6B)

    class Upper:
        def normalize(self, normalized):
            normalized.uppercase()

    custom.backend_tokenizer.normalizer = tokenizers.normalizers.Normalizer.custom(Upper())
    with scratch_dataset_maps(str(tmp_path / "maps")):
        for tokenizer, fragment in ((patched, "instance attributes"), (custom, "custom Python component")):
            if tokenizer is not None:
                refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
                assert refusal is not None and fragment in refusal, refusal


def test_a_batch_past_int32_offsets_raises_before_allocating() -> None:
    class Huge:
        ids: list = []

        def __len__(self):
            return 2**30

    tokenizer = type(
        "T",
        (),
        {
            "backend_tokenizer": type(
                "B", (), {"encode_batch_fast": staticmethod(lambda texts, **kwargs: [Huge() for _ in texts])}
            )()
        },
    )()
    inputs = {
        "tokenizer": tokenizer,
        "texts": pa.chunked_array([pa.array(["a", "b", "c"])]),
        "kept": np.arange(3),
        "eos_token_id": 0,
        "ends": np.array([3]),
    }
    with pytest.raises(OverflowError, match="past int32 list offsets"):
        coordinated_map._encode_and_pack_batch(inputs, (0, 3), 64, "bfd")


@pytest.mark.parametrize("module", [multiprocessing, multiprocess])
def test_either_process_policy_starting_workers_otherwise_takes_the_two_passes(
    module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The stdlib's policy (the one pass's pool) and ``multiprocess``'s (the ``datasets`` maps) must both fork."""
    monkeypatch.setattr(module, "get_start_method", lambda allow_none=False: "spawn")
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), num_proc=3)
    assert refusal is not None and "another way" in refusal, refusal


def test_a_tokenizer_with_its_own_eos_getter_takes_the_two_passes(tmp_path: Path) -> None:
    """A class defining ``eos_token_id`` could return another id on a later read: refused before any read."""
    reads = []
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    eos = tokenizer.eos_token_id
    _subclass(tokenizer, "OwnEos", {"eos_token_id": property(lambda self: reads.append(1) or eos)})
    with scratch_dataset_maps(str(tmp_path / "maps")):
        refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "eos_token_id" in refusal, refusal
    assert reads == [], "the gate read the EOS through a getter it then refused"


@forks
def test_workers_append_the_eos_the_parent_passed(tmp_path: Path) -> None:
    """Below the gate: a worker's tokenizer reading another EOS in the child changes nothing, since the workers append
    the id the parent passed, so two workers still write the two-pass rows."""
    parent = os.getpid()
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    eos = tokenizer.eos_token_id
    _subclass(tokenizer, "ChildEos", {"eos_token_id": property(lambda self: eos if os.getpid() == parent else 0)})
    dataset = Dataset.from_dict({"text": _texts(2_503)})
    config = _config("bfd", 2)
    with scratch_dataset_maps(str(tmp_path / "maps")):
        one = tokenize_and_pack_text_dataset(dataset, tokenizer, config, eos)
        two = _two_pass(dataset, load_cached_tokenizer(QWEN3_0_6B), config)
    assert (difference := _first_difference(one, two)) is None, difference


# A stalled batch sleeps this long: a regression that waits for it fails the test in minutes, not an hour.
_STALL_S = 120


def _stalling_then_failing(bounds: tuple[int, int], seq_length: int, strategy: str):
    """The batch at row 0 never finishes; every other one raises."""
    if bounds[0] == 0:
        time.sleep(_STALL_S)
    raise ValueError("the second batch failed")


def _stalling_then_quick(bounds: tuple[int, int], seq_length: int, strategy: str):
    """The batch at row 0 never finishes; every other one finishes at once."""
    if bounds[0] == 0:
        time.sleep(_STALL_S)
    return pa.table({"input_ids": [[1]]}), b""


@forks
def test_a_failed_batch_behind_a_blocked_one_stops_the_pool_and_reaps_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A later batch's failure surfaces while the first still runs, every worker is ended, and the bake can be run
    again: no worker is left holding the run's lock."""
    monkeypatch.setattr(coordinated_map, "_encode_and_pack_worker_batch", _stalling_then_failing)
    before = set(multiprocessing.active_children())
    texts = pa.chunked_array([pa.array([f"text {i}" for i in range(3_000)])])
    kept = np.arange(3_000)
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    started = time.monotonic()
    lock = FileLock(str(tmp_path / "output.lock"))  # held as prepare_dataset holds its output's; forks inherit it
    with lock, scratch_dataset_maps(str(tmp_path / "maps")), pytest.raises(ValueError, match="second batch failed"):
        coordinated_tokenize_and_pack_texts(texts, kept, tokenizer, 64, "bfd", "train", 2, eos_token_id=0)
    with FileLock(str(tmp_path / "output.lock")).acquire(timeout=0):  # no surviving worker holds it
        pass
    assert time.monotonic() - started < _STALL_S / 2, "the failure waited behind the blocked first batch"
    assert set(multiprocessing.active_children()) <= before, "a pack worker outlived the failed bake"
    monkeypatch.undo()
    with scratch_dataset_maps(str(tmp_path / "maps")):  # the same scratch and lock the failed bake held
        again = coordinated_tokenize_and_pack_texts(
            texts, kept, tokenizer, 64, "bfd", "train", 2, eos_token_id=tokenizer.eos_token_id
        )
    assert len(again) > 0


@forks
def test_a_failed_write_ends_the_blocked_workers(monkeypatch: pytest.MonkeyPatch) -> None:
    """The consumer fails after the first batch (a full disk, an interrupt): closing the stream ends the workers
    still running instead of waiting for them."""
    monkeypatch.setattr(coordinated_map, "_encode_and_pack_worker_batch", _stalling_then_quick)
    before = set(multiprocessing.active_children())
    inputs = {"texts": None, "kept": None, "tokenizer": None, "eos_token_id": 0, "ends": None}
    # In flight at once: a quick batch, the blocked one, another quick one; the stream yields the first, then closes.
    bounds = [(1_000, 2_000), (0, 1_000), (2_000, 3_000)]
    stream = coordinated_map._packed_batches(inputs, bounds, 64, "bfd", 2)
    next(stream)
    time.sleep(1)  # the blocked batch has started in its worker
    started = time.monotonic()
    stream.close()
    assert time.monotonic() - started < _STALL_S / 2, "closing the stream waited for a blocked worker"
    assert set(multiprocessing.active_children()) <= before, "a pack worker outlived the closed stream"


@forks
def test_a_pool_that_fails_to_start_its_second_worker_ends_the_first(monkeypatch: pytest.MonkeyPatch) -> None:
    owned_context = coordinated_map._owned_fork_context

    def second_fork_fails(owned: list):
        context = owned_context(owned)
        started = []

        class SecondFails(context.Process):
            def start(self):
                started.append(self)
                if len(started) == 2:
                    raise OSError("fork failed")
                super().start()

        return type("SecondFailsContext", (type(context),), {"Process": SecondFails})()

    monkeypatch.setattr(coordinated_map, "_owned_fork_context", second_fork_fails)
    monkeypatch.setattr(coordinated_map, "_encode_and_pack_worker_batch", _stalling_then_quick)
    before = set(multiprocessing.active_children())
    inputs = {"texts": None, "kept": None, "tokenizer": None, "eos_token_id": 0, "ends": None}
    with pytest.raises(OSError, match="fork failed"):
        list(coordinated_map._packed_batches(inputs, [(1_000, 2_000), (2_000, 3_000)], 64, "bfd", 2))
    assert set(multiprocessing.active_children()) <= before, "the worker started before the failure outlived it"


@forks
def test_an_unrelated_child_survives_a_failed_bake(monkeypatch: pytest.MonkeyPatch) -> None:
    """An abort ends the pool's own workers only, not another child of the process started meanwhile."""
    monkeypatch.setattr(coordinated_map, "_encode_and_pack_worker_batch", _stalling_then_quick)
    inputs = {"texts": None, "kept": None, "tokenizer": None, "eos_token_id": 0, "ends": None}
    stream = coordinated_map._packed_batches(inputs, [(1_000, 2_000), (0, 1_000), (2_000, 3_000)], 64, "bfd", 2)
    next(stream)
    other = multiprocessing.get_context("fork").Process(target=time.sleep, args=(60,))
    other.start()
    try:
        stream.close()
        assert other.is_alive(), "the abort ended a child the pool did not start"
    finally:
        other.kill()
        other.join()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
