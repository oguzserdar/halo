#!/usr/bin/env python
"""The one-pass raw-text bake (:func:`halo.data.preprocessed.tokenization.tokenize_and_pack_text_dataset`) writes the
rows, schema and format that :func:`tokenize_dataset` then ``coordinated_pack`` write, and the bake falls back to those
passes wherever it could not."""

from __future__ import annotations

import multiprocessing
from pathlib import Path
from typing import get_args

import multiprocess
import numpy as np
import pytest
from datasets import Dataset, DatasetDict, Features, List, Value, concatenate_datasets, load_from_disk

from halo.data.pipeline.coordinated_map import coordinated_pack, scratch_dataset_maps
from halo.data.preprocessed import preparation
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
    (multiprocessing.get_start_method(allow_none=True) or multiprocessing.get_all_start_methods()[0]) != "fork"
    or multiprocess.get_start_method(allow_none=True) not in (None, "fork"),
    reason="the one-pass bake runs where workers fork, as on Linux",
)


@pytest.fixture
def forking(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Both start-method settings read fork, so a refusal test reaches the check it names on any host."""
    monkeypatch.setattr(multiprocessing, "get_start_method", lambda allow_none=False: "fork")
    monkeypatch.setattr(multiprocess, "get_start_method", lambda allow_none=False: "fork")
    return monkeypatch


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


def test_every_row_rejected_raises_the_tokenization_error(tmp_path: Path) -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    dataset = Dataset.from_dict({"text": ["", None, ""]})
    with scratch_dataset_maps(str(tmp_path / "maps")):
        with pytest.raises(ValueError, match=r"Every example in the 'train' split was dropped during tokenization"):
            tokenize_and_pack_text_dataset(dataset, tokenizer, _config())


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
def test_a_config_one_pass_could_change_takes_the_two_passes(forking, overrides: dict, fragment: str) -> None:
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
def test_a_split_one_pass_could_read_otherwise_takes_the_two_passes(forking, dataset: Dataset, fragment: str) -> None:
    refusal = _refusal(dataset)
    assert refusal is not None and fragment in refusal, refusal


def test_a_transformed_split_takes_the_two_passes(forking) -> None:
    dataset = Dataset.from_dict({"text": ["hello", "there"]})
    dataset.set_transform(lambda batch: {"text": [text.upper() for text in batch["text"]]})
    refusal = _refusal(dataset)
    assert refusal is not None and "format or transform" in refusal, refusal


@pytest.mark.parametrize("method", ["_encode_plus", "_convert_encoding"])
def test_a_tokenizer_whose_call_differs_from_its_backend_takes_the_two_passes(forking, method: str) -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    parent = type(tokenizer)
    replaced = type(
        "ReplacingTokenizer", (parent,), {method: lambda self, *a, **k: getattr(parent, method)(self, *a, **k)}
    )
    tokenizer.__class__ = replaced
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and method in refusal, refusal


def test_a_tokenizer_splitting_special_tokens_takes_the_two_passes(forking) -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    tokenizer.split_special_tokens = True
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "special tokens" in refusal, refusal


def test_a_spawning_multiprocess_takes_the_two_passes(forking) -> None:
    """The stdlib setting still reads fork here, so only the Hugging Face multiprocess check can refuse."""
    forking.setattr(multiprocess, "get_start_method", lambda allow_none=False: "spawn")
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}))
    assert refusal is not None and "fork" in refusal, refusal


def test_a_bake_without_a_scratch_directory_takes_the_two_passes(forking) -> None:
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}))
    assert refusal is not None and "scratch" in refusal, refusal


@forks
def test_a_tokenizer_call_the_probe_finds_different_takes_the_two_passes(tmp_path: Path) -> None:
    """Patched on the instance, so the class checks pass and only the batch-encode probe can see the difference."""
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    encode = tokenizer._encode_plus

    def shifted(*args, **kwargs):
        encoding = encode(*args, **kwargs)
        ids = encoding["input_ids"]
        nested = bool(ids) and isinstance(ids[0], list)
        encoding["input_ids"] = [[t + 1 for t in row] for row in ids] if nested else [t + 1 for t in ids]
        return encoding

    tokenizer._encode_plus = shifted
    with scratch_dataset_maps(str(tmp_path / "maps")):
        refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "batch encode" in refusal, refusal


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
