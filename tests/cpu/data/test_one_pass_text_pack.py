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
from datasets import Dataset, DatasetDict, Features, List, Value, load_from_disk

from halo.data.pipeline.coordinated_map import coordinated_pack, scratch_dataset_maps
from halo.data.preprocessed import preparation
from halo.data.preprocessed.metadata import PreprocessingConfig, _PackingStrategy, load_preprocessed_metadata
from halo.data.preprocessed.tokenization import (
    resolve_one_pass_pack_refusal,
    tokenize_and_pack_text_dataset,
    tokenize_dataset,
)
from tests.common.models import QWEN3_0_6B
from tests.common.tokenizers import load_cached_tokenizer

# The reference row's tokenizer at the row's revision, the one the bake is measured with, beside the suite's default.
_GPT_OSS = ("openai/gpt-oss-20b", "6cee5e81ee83917806bbde320786a8fb61efebee")
_TOKENIZERS = [(QWEN3_0_6B, None), _GPT_OSS]
# Past two 1,000-row pack batches and not a multiple of one, so the last batch is partial.
_ROWS = 2_503
_SEQ_LENGTH = 64
# Rejected rows on both sides of each batch boundary: dropping them must move every later boundary alike.
_REJECTED = {0: "", 999: "", 1_000: None, 1_001: "", 1_999: None, 2_502: ""}

forks = pytest.mark.skipif(
    (multiprocessing.get_start_method(allow_none=True) or multiprocessing.get_all_start_methods()[0]) != "fork",
    reason="the one-pass bake runs where workers fork, as on Linux",
)


def _texts() -> list[str | None]:
    rng = np.random.default_rng(0)
    words = ["alpha", "beta", "gamma", "δέλτα", "数据", "token", "\n", "  ", "end."]
    texts = [" ".join(rng.choice(words, size=int(rng.integers(1, 120)))) for _ in range(_ROWS)]
    texts[17] = "   "  # whitespace only: kept, as the row map keeps it
    texts[400] = "word " * 500  # far past the pack length: the strategy truncates or splits it
    for index, text in _REJECTED.items():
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


@forks
@pytest.mark.parametrize("num_proc", [1, 3])
@pytest.mark.parametrize("strategy", get_args(_PackingStrategy))
@pytest.mark.parametrize(("model", "revision"), _TOKENIZERS)
def test_one_pass_writes_the_two_pass_rows(
    model: str, revision: str | None, strategy: str, num_proc: int, tmp_path: Path
) -> None:
    tokenizer = load_cached_tokenizer(model, **({"revision": revision} if revision else {}))
    dataset = Dataset.from_dict({"text": _texts()})
    config = _config(strategy, num_proc, model_name_or_path=model)
    with scratch_dataset_maps(str(tmp_path / "maps")):
        assert resolve_one_pass_pack_refusal(dataset, tokenizer, config) is None
        difference = _first_difference(
            tokenize_and_pack_text_dataset(dataset, tokenizer, config), _two_pass(dataset, tokenizer, config)
        )
    assert difference is None, f"{model}, {strategy}, {num_proc} workers: {difference}"


@forks
def test_the_bake_saves_what_the_two_pass_bake_saves(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Through preprocess_dataset's own dispatch, saved and read back: rows, features, format and the metadata; and
    an identical one-pass bake saves the same fingerprint, which keys the training loader's caches."""
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    dataset = DatasetDict({"train": Dataset.from_dict({"text": _texts()})})
    config = _config("bfd", 3)
    one_pass_calls = []
    one_pass = preparation.tokenize_and_pack_text_dataset
    monkeypatch.setattr(
        preparation, "tokenize_and_pack_text_dataset", lambda *a, **k: one_pass_calls.append(1) or one_pass(*a, **k)
    )
    for side in ("one", "again"):
        with scratch_dataset_maps(str(tmp_path / f"{side}-maps")):
            preparation.preprocess_dataset(dataset, tokenizer, config, output_dir=str(tmp_path / side))
    assert len(one_pass_calls) == 2, "the dispatch did not take the one-pass bake"
    monkeypatch.setattr(preparation, "resolve_one_pass_pack_refusal", lambda *_: "forced two passes")
    with scratch_dataset_maps(str(tmp_path / "two-maps")):
        preparation.preprocess_dataset(dataset, tokenizer, config, output_dir=str(tmp_path / "two"))
    assert len(one_pass_calls) == 2, "the forced two-pass bake ran the one-pass bake"
    one, two = load_from_disk(str(tmp_path / "one"))["train"], load_from_disk(str(tmp_path / "two"))["train"]
    assert (difference := _first_difference(one, two)) is None, difference
    again = load_from_disk(str(tmp_path / "again"))["train"]
    assert one._fingerprint == again._fingerprint, f"{one._fingerprint} vs {again._fingerprint}"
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
def test_a_config_one_pass_could_change_takes_the_two_passes(overrides: dict, fragment: str) -> None:
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), **overrides)
    assert refusal is not None and fragment in refusal, refusal


@pytest.mark.parametrize(
    ("dataset", "fragment"),
    [
        (Dataset.from_dict({"text": [1, 2]}), "not strings"),
        (Dataset.from_dict({"text": [["x"], ["y"]]}), "not strings"),
        (Dataset.from_dict({"text": [{"value": "x"}, {"value": "y"}]}), "not strings"),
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


def test_a_tokenizer_whose_call_differs_from_its_backend_takes_the_two_passes() -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)

    class InfillingTokenizer(type(tokenizer)):
        def _encode_plus(self, *args, **kwargs):
            return super()._encode_plus(*args, **kwargs)

    tokenizer.__class__ = InfillingTokenizer
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "_encode_plus" in refusal, refusal


def test_a_tokenizer_splitting_special_tokens_takes_the_two_passes() -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    tokenizer.split_special_tokens = True
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "special tokens" in refusal, refusal


def test_a_tokenizer_that_rewrites_its_encodings_takes_the_two_passes() -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)

    class RewritingTokenizer(type(tokenizer)):
        def _convert_encoding(self, *args, **kwargs):
            return super()._convert_encoding(*args, **kwargs)

    tokenizer.__class__ = RewritingTokenizer
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}), tokenizer)
    assert refusal is not None and "_convert_encoding" in refusal, refusal


def test_a_spawn_start_method_takes_the_two_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(multiprocess, "get_start_method", lambda allow_none=False: "spawn")
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}))
    assert refusal is not None and "fork" in refusal, refusal


@forks
def test_a_bake_without_a_scratch_directory_takes_the_two_passes() -> None:
    refusal = _refusal(Dataset.from_dict({"text": ["one", "two"]}))
    assert refusal is not None and "scratch" in refusal, refusal


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
