#!/usr/bin/env python
"""The one-pass raw-text bake (:func:`halo.data.preprocessed.tokenization.tokenize_and_pack_text_dataset`) writes the
rows, schema and format that :func:`tokenize_dataset` then ``coordinated_pack`` write, and the bake falls back to those
passes wherever it could not."""

from __future__ import annotations

import multiprocessing
import os
from pathlib import Path
from typing import get_args

import numpy as np
import pyarrow as pa
import pytest
from datasets import Dataset, DatasetDict, Features, List, Value, concatenate_datasets, load_from_disk

from halo.data.pipeline import coordinated_map
from halo.data.pipeline.coordinated_map import (
    coordinated_pack,
    coordinated_tokenize_and_pack_texts,
    scratch_dataset_maps,
)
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
        return _first_difference(
            tokenize_and_pack_text_dataset(dataset, tokenizer, config), _two_pass(dataset, tokenizer, config)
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


def test_a_tokenizer_splitting_special_tokens_takes_the_two_passes() -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    tokenizer.split_special_tokens = True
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
        tokenize_and_pack_text_dataset(Dataset.from_dict({"text": _texts(50)}), tokenizer, _config(num_proc=1))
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
            texts, np.array(kept, dtype=np.int64), load_cached_tokenizer(QWEN3_0_6B), 64, strategy, "train", 1
        )


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
