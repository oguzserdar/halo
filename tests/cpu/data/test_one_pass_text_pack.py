#!/usr/bin/env python
"""The one-pass raw-text bake (:func:`halo.data.preprocessed.tokenization.tokenize_and_pack_text_dataset`) writes the
rows, schema and format that :func:`tokenize_dataset` then ``coordinated_pack`` write, and the bake falls back to those
passes wherever it could not."""

from __future__ import annotations

import tempfile
from typing import get_args

import numpy as np
import pytest
from datasets import Dataset

from halo.data.pipeline.coordinated_map import coordinated_pack, scratch_dataset_maps
from halo.data.preprocessed.metadata import PreprocessingConfig, _PackingStrategy
from halo.data.preprocessed.tokenization import (
    resolve_one_pass_pack_refusal,
    tokenize_and_pack_text_dataset,
    tokenize_dataset,
)
from tests.common.models import QWEN3_0_6B
from tests.common.tokenizers import load_cached_tokenizer

# Past two 1,000-row pack batches and not a multiple of one, so the last batch is partial.
_ROWS = 2_503
_SEQ_LENGTH = 64
# Rejected rows on both sides of each batch boundary: dropping them must move every later boundary alike.
_REJECTED = {0: "", 999: "", 1_000: None, 1_001: "", 1_999: None, 2_502: ""}


def _texts() -> list[str | None]:
    rng = np.random.default_rng(0)
    words = ["alpha", "beta", "gamma", "δέλτα", "数据", "token", "\n", "  ", "end."]
    texts = [" ".join(rng.choice(words, size=int(rng.integers(1, 120)))) for _ in range(_ROWS)]
    texts[17] = "   "  # whitespace only: kept, as the row map keeps it
    texts[400] = "word " * 500  # far past the pack length: the strategy truncates or splits it
    for index, text in _REJECTED.items():
        texts[index] = text
    return texts


def _config(strategy: str, num_proc: int, **overrides) -> PreprocessingConfig:
    return PreprocessingConfig(
        model_name_or_path=QWEN3_0_6B,
        mode="text",
        text_field="text",
        append_eos=True,
        pack_sequences=True,
        packing_strategy=strategy,
        max_length=_SEQ_LENGTH,
        num_proc=num_proc,
        **overrides,
    )


def _two_pass(dataset: Dataset, tokenizer, config: PreprocessingConfig) -> Dataset:
    tokenized = tokenize_dataset(dataset, tokenizer, config)
    return coordinated_pack(tokenized, _SEQ_LENGTH, config.packing_strategy, num_proc=config.num_proc)


@pytest.mark.parametrize("num_proc", [1, 3])
@pytest.mark.parametrize("strategy", get_args(_PackingStrategy))
def test_one_pass_writes_the_two_pass_rows(strategy: str, num_proc: int) -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    dataset = Dataset.from_dict({"text": _texts()})
    config = _config(strategy, num_proc)
    assert resolve_one_pass_pack_refusal(dataset, tokenizer, config) is None
    with tempfile.TemporaryDirectory() as scratch, scratch_dataset_maps(scratch):
        expected = _two_pass(dataset, tokenizer, config)
        actual = tokenize_and_pack_text_dataset(dataset, tokenizer, config)
        assert actual.features == expected.features, f"{actual.features} vs {expected.features}"
        assert actual.format == expected.format, f"{actual.format} vs {expected.format}"
        assert len(actual) == len(expected), f"{len(actual)} vs {len(expected)} packed rows"
        for column in expected.column_names:
            mismatch = next(
                (i for i, (a, e) in enumerate(zip(actual[column], expected[column], strict=True)) if a != e), None
            )
            assert mismatch is None, f"{strategy} at {num_proc} workers: {column} differs first at row {mismatch}"


def test_every_row_rejected_raises_as_the_two_pass_bake_does() -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    dataset = Dataset.from_dict({"text": ["", None, ""]})
    config = _config("bfd", 1)
    with tempfile.TemporaryDirectory() as scratch, scratch_dataset_maps(scratch):
        with pytest.raises(ValueError) as two_pass:
            _two_pass(dataset, tokenizer, config)
        with pytest.raises(ValueError) as one_pass:
            tokenize_and_pack_text_dataset(dataset, tokenizer, config)
    assert str(one_pass.value) == str(two_pass.value)


@pytest.mark.parametrize(
    ("overrides", "fragment"),
    [
        ({"append_eos": False}, "no EOS"),
        ({"pack_sequences": False}, "packed raw-text"),
        ({"tokenizer_backend": "gigatoken"}, "tokenizer_backend"),
    ],
)
def test_a_bake_one_pass_could_change_takes_the_two_passes(overrides: dict, fragment: str) -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    dataset = Dataset.from_dict({"text": ["one", "two"]})
    fields = {
        "model_name_or_path": QWEN3_0_6B,
        "mode": "text",
        "text_field": "text",
        "append_eos": True,
        "pack_sequences": True,
        "packing_strategy": "bfd",
        "max_length": _SEQ_LENGTH,
        "num_proc": 1,
    }
    config = PreprocessingConfig(**(fields | overrides))
    refusal = resolve_one_pass_pack_refusal(dataset, tokenizer, config)
    assert refusal is not None and fragment in refusal, refusal


def test_a_non_string_text_column_takes_the_two_passes() -> None:
    tokenizer = load_cached_tokenizer(QWEN3_0_6B)
    dataset = Dataset.from_dict({"text": [1, 2]})
    refusal = resolve_one_pass_pack_refusal(dataset, tokenizer, _config("bfd", 1))
    assert refusal is not None and "strings" in refusal, refusal


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
