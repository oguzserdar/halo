"""Offline tokenization of a corpus: text and VLM rows to input_ids, attention_mask and baked labels."""

import functools
import logging
import multiprocessing
from collections.abc import Callable
from typing import Any

import multiprocess
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import torch
from datasets import Dataset, Features, Value
from jinja2 import TemplateError
from PIL import UnidentifiedImageError
from PIL.Image import DecompressionBombError
from tokenizers import Tokenizer
from transformers import AutoConfig, PreTrainedTokenizer
from transformers.tokenization_utils_tokenizers import TokenizersBackend

from halo.data.completion_spans import (
    PACKED_SPAN_POLICY,
    PADDED_SPAN_POLICY,
    SpanBounds,
    build_training_labels,
    mask_batch_to_completion_spans,
    resolve_span_bounds,
)
from halo.data.conversation import TEMPLATE_COLUMN_KNOBS, reject_unsupported_media_parts, resolve_json_value
from halo.data.pipeline.coordinated_map import (
    coordinated_filter,
    coordinated_map,
    coordinated_tokenize_and_pack_texts,
    is_scratch_dataset_maps_active,
    resolve_map_num_proc,
)
from halo.data.pipeline.rejected_rows import is_valid_example, report_rejected_rows
from halo.data.pipeline.text_rows import build_chat_row_processor, build_text_row_processor, text_render_kwargs
from halo.data.pipeline.vlm_rows import build_vlm_history
from halo.data.preprocessed.metadata import PreprocessingConfig
from halo.data.turn_markers import resolve_eos_token_ids, tokenize_response_template
from halo.data.vlm_render import (
    VLM_GRID_COLUMNS,
    VLM_OUTPUT_FEATURES,
    render_vlm_training_text,
    resolve_image_token_ids,
    run_vlm_processor,
)
from halo.kernels.logprobs import LABEL_IGNORE_INDEX
from halo.model_loading.model_preparation import find_generation_config
from halo.model_loading.tokenizer_backend import install_processor_backend, resolve_tokenizer_backend
from halo.model_loading.tokenizer_setup import (
    record_special_token_id,
    reject_unrendered_reasoning_effort,
    resolve_tokenizer,
)
from halo.runtime.ranks import is_multi_rank_run

logger = logging.getLogger(__name__)

# Per-row data failures, dropped with a warning. Image errors are named rather than ``OSError``, so a full disk aborts.
_VLM_ROW_DATA_ERRORS = (
    ValueError,
    TypeError,
    KeyError,
    IndexError,
    FileNotFoundError,
    UnidentifiedImageError,
    DecompressionBombError,
    TemplateError,
)

# Kept texts the one-pass bake encodes both ways before it trusts the backend's batch encode to give the row map's ids.
_ONE_PASS_PROBE_ROWS = 32
# What a tokenizer's own call runs on its way to its backend's batch encode; a class replacing one encodes otherwise.
_BACKEND_ENCODE_PATH = (
    "__call__",
    "_encode_plus",
    "set_truncation_and_padding",
    "_convert_encoding",
    "backend_tokenizer",
)
# The columns a packed raw-text bake writes: a source column of one of these names types the row map's output.
_PACKED_TEXT_COLUMNS = frozenset({"input_ids", "attention_mask", "seq_lengths", "position_ids"})

# Rows the fully-masked-labels refusal probes at each end of a baked split.
_LABEL_PROBE_ROWS = 64


def _completion_only_labels(
    input_ids: list[int],
    tokenizer: PreTrainedTokenizer,
    assistant_template: str,
    response_token_ids: list[int],
    eos_token_ids: frozenset[int],
    extra_ignore_token_ids: tuple[int, ...] = (),
    span_policy: dict[str, bool] = PADDED_SPAN_POLICY,
    span_bounds: SpanBounds | None = None,
) -> list[int]:
    """By the span rule every runtime collator labels through, so a baked row masks exactly like an untouched one;
    ``span_policy`` is that collator's, ``extra_ignore_token_ids`` (image tokens) are masked on top."""
    ids = torch.tensor(input_ids, dtype=torch.long).unsqueeze(0)
    batch = {"input_ids": ids, "labels": ids.clone()}
    batch = mask_batch_to_completion_spans(
        batch,
        response_token_ids,
        eos_token_ids,
        train_on_last_assistant_only=False,
        response_prompt_template=assistant_template,
        tokenizer=tokenizer,
        span_policy=span_policy,
        extra_ignore_token_ids=extra_ignore_token_ids,
        span_bounds=span_bounds,
    )
    return batch["labels"][0].tolist()


def resolve_label_eos_token_ids(config: PreprocessingConfig, tokenizer: PreTrainedTokenizer) -> frozenset[int]:
    """The bake's turn terminators, which close a row's last assistant turn and end a completion span: what
    :func:`~halo.data.turn_markers.resolve_eos_token_ids` reads off the checkpoint's model and generation configs, as
    a run reads them off its model once it has recorded an ``eos_token`` override on both. An unreadable model config
    raises: GLM-4's turn terminators are listed only there."""
    hf_config = AutoConfig.from_pretrained(config.model_name_or_path, trust_remote_code=config.trust_remote_code)
    generation_config = find_generation_config(config.model_name_or_path)
    if config.eos_token:
        for level in (hf_config, generation_config):
            if level is not None:
                record_special_token_id(level, "eos_token_id", tokenizer.eos_token_id)
    return resolve_eos_token_ids(tokenizer, hf_config, generation_config)


def _reject_fully_dropped_split(
    original_len: int,
    kept_len: int,
    config: PreprocessingConfig,
    split_name: str,
    *,
    stage: str,
    cause: str,
) -> None:
    """Refuses a split that lost every row: a config error, and ``cause`` names the ones that apply to ``stage``."""
    if original_len > 0 and kept_len == 0:
        raise ValueError(
            f"Every example in the '{split_name}' split was dropped during {stage} "
            f"({original_len} → 0). The usual cause is {cause}, not max_length={config.max_length}. "
            f"Inspect one raw example against the config."
        )


def _drop_rejected_rows(
    tokenized: Dataset,
    config: PreprocessingConfig,
    split_name: str,
    *,
    stage: str,
    cause: str,
    context: str,
) -> Dataset:
    """The rows the rejection filter keeps; :func:`_reject_fully_dropped_split` refuses a split it empties."""
    original_len = len(tokenized)
    tokenized = coordinated_filter(
        tokenized,
        is_valid_example,
        desc=f"filtering {split_name}",
        num_proc=resolve_map_num_proc(config.num_proc),
    )
    _reject_fully_dropped_split(original_len, len(tokenized), config, split_name, stage=stage, cause=cause)
    report_rejected_rows(original_len, len(tokenized), context)
    return tokenized


def _reject_fully_masked_labels(tokenized: Dataset, split_name: str) -> None:
    """A mistyped assistant template masks everything without tripping the ``input_ids`` filters. Head and tail are
    probed, since an ordered dataset may open with legitimately masked rows."""
    total = len(tokenized)
    if total == 0 or "labels" not in tokenized.column_names:
        return
    indices = list(range(min(total, _LABEL_PROBE_ROWS)))
    if total > _LABEL_PROBE_ROWS:
        indices += list(range(max(total - _LABEL_PROBE_ROWS, _LABEL_PROBE_ROWS), total))
    probe = tokenized.select(indices)
    if all(all(v == LABEL_IGNORE_INDEX for v in row) for row in probe["labels"]):
        raise ValueError(
            f"Every probed label in '{split_name}' ({len(probe)} rows from head and tail) is "
            f"the ignore index ({LABEL_IGNORE_INDEX}): the assistant_message_template never "
            f"matched a rendered assistant turn, so this dataset would train ZERO tokens. "
            f"Check the template against the tokenizer's chat template before re-preprocessing."
        )


def _row_processor(
    config: PreprocessingConfig, tokenizer: PreTrainedTokenizer, eos_token_ids: frozenset[int] | None
) -> Callable:
    """A packed raw-text artifact leaves the overflow to the strategy."""
    if config.mode == "text":
        return build_text_row_processor(
            tokenizer=tokenizer,
            max_length=config.max_length,
            text_field=config.text_field,
            append_eos=config.append_eos,
            truncate=not config.pack_sequences,
        )
    return build_chat_row_processor(
        tokenizer=tokenizer,
        max_length=config.max_length,
        add_generation_prompt=False,
        eos_token_ids=eos_token_ids,
        **text_render_kwargs(config),
    )


def _bake_labels(
    tokenized: Dataset,
    tokenizer: PreTrainedTokenizer,
    config: PreprocessingConfig,
    split_name: str,
    eos_token_ids: frozenset[int] | None,
) -> Dataset:
    """Baked for good (the artifact's collators only pad): completion-only under the span policy of the collator that
    would have masked them, else none. Stored at ``input_ids``' integer width, which inference would widen."""
    if not config.train_on_completions_only:
        return tokenized
    marker = config.assistant_message_template
    response_token_ids = tokenize_response_template(marker, tokenizer)
    span_bounds = resolve_span_bounds(tokenizer, marker, eos_token_ids)
    span_policy = PACKED_SPAN_POLICY if config.pack_sequences else PADDED_SPAN_POLICY
    return coordinated_map(
        tokenized,
        lambda x: {
            "labels": _completion_only_labels(
                x["input_ids"],
                tokenizer,
                marker,
                response_token_ids,
                eos_token_ids=eos_token_ids,
                span_bounds=span_bounds,
                span_policy=span_policy,
            )
        },
        desc=f"masking completions in {split_name}",
        num_proc=resolve_map_num_proc(config.num_proc),
        features=Features({**tokenized.features, "labels": tokenized.features["input_ids"]}),
        # Two artifacts of one corpus can differ by the span policy alone.
        cache_key_extras={
            "completion_only": True,
            "assistant_template": marker,
            "eos_token_ids": sorted(eos_token_ids),
            "span_policy": span_policy,
        },
    )


def _tokenization_rejection(config: PreprocessingConfig, split_name: str) -> dict[str, str]:
    """The stage, cause and report context a tokenization pass names its rejected rows by."""
    return {
        "stage": "tokenization",
        "cause": (
            "a wrong field name (check conversation_field / text_field) or an "
            "assistant_message_template that does not match the rendered assistant turn"
        ),
        "context": f"tokenization of '{split_name}' (rows over max_length={config.max_length})",
    }


def tokenize_dataset(
    dataset: Dataset,
    tokenizer: PreTrainedTokenizer,
    config: PreprocessingConfig,
    split_name: str = "train",
    *,
    eos_token_ids: frozenset[int] | None = None,
) -> Dataset:
    """Input_ids and attention_mask, plus labels under ``train_on_completions_only``; resolves unset terminators.
    Refuses ``reasoning_effort_field`` under a template that renders no level, as run setup does, since a run training
    the baked rows renders none of them."""
    reject_unrendered_reasoning_effort(tokenizer, config.reasoning_effort_field)
    tokenizer = resolve_tokenizer_backend(tokenizer, config.tokenizer_backend)
    if config.mode != "text" and eos_token_ids is None:
        eos_token_ids = resolve_label_eos_token_ids(config, tokenizer)

    logger.info(f"Tokenizing {split_name} split ({len(dataset)} examples)...")
    tokenized = coordinated_map(
        dataset,
        _row_processor(config, tokenizer, eos_token_ids),
        desc=f"tokenizing {split_name}",
        num_proc=resolve_map_num_proc(config.num_proc),
        # Every source column goes, as at runtime: a source `labels` column would otherwise be baked as targets.
        remove_columns=list(dataset.column_names),
    )
    tokenized = _drop_rejected_rows(tokenized, config, split_name, **_tokenization_rejection(config, split_name))
    tokenized = _bake_labels(tokenized, tokenizer, config, split_name, eos_token_ids)
    _reject_fully_masked_labels(tokenized, split_name)
    return tokenized


def _text_column(dataset: Dataset, text_field: str) -> pa.ChunkedArray:
    return dataset.with_format("arrow", columns=[text_field])[:].column(text_field)


def _is_kept(texts: pa.Array | pa.ChunkedArray) -> pa.Array | pa.ChunkedArray:
    """Which texts the text row map keeps: a non-empty string (``build_text_row_processor``)."""
    return pc.and_(pc.is_valid(texts), pc.greater(pc.utf8_length(texts), 0))


def _kept_rows(texts: pa.ChunkedArray) -> np.ndarray:
    """The positions of the kept texts, in order."""
    return np.flatnonzero(_is_kept(texts).to_numpy(zero_copy_only=False))


def _first_kept_texts(texts: pa.ChunkedArray, count: int) -> list[str]:
    """The first ``count`` kept texts, scanning chunks only until it has them."""
    found = []
    for chunk in texts.chunks:
        for start in range(0, len(chunk), 1024):  # a bounded slice, so the filter copies no whole chunk
            piece = chunk.slice(start, 1024)
            found += piece.filter(_is_kept(piece))[: count - len(found)].to_pylist()
            if len(found) == count:
                return found
    return found


def _overridden_encode_path(tokenizer: PreTrainedTokenizer) -> list[str]:
    """The methods of the tokenizer's call into its backend that its class replaces, such as Code Llama's infilling
    split: the batch encode would skip them."""
    return [
        name for name in _BACKEND_ENCODE_PATH if getattr(type(tokenizer), name) is not getattr(TokenizersBackend, name)
    ]


def _is_default_format(dataset: Dataset) -> bool:
    """Rows read as plain Python values of every column, with no transform, as a freshly loaded split reads them."""
    form = dataset.format
    return (
        form["type"] is None
        and not form["format_kwargs"]
        and not form["output_all_columns"]
        and form["columns"] == dataset.column_names
    )


def _is_plain_string_feature(feature: Any) -> bool:
    """A string column the row map reads as stored: a registered feature could decode it into other text."""
    return type(feature) is Value and feature.dtype in ("string", "large_string")


def resolve_one_pass_pack_refusal(
    dataset: Dataset, tokenizer: PreTrainedTokenizer, config: PreprocessingConfig
) -> str | None:
    """Why :func:`tokenize_and_pack_text_dataset` could write other rows than :func:`tokenize_dataset` then
    ``coordinated_pack`` for this split, or None when it writes the same ones."""
    if config.mode != "text" or config.is_vlm or not config.pack_sequences or config.train_on_completions_only:
        return "only a packed raw-text bake without completion labels runs in one pass"
    if not config.append_eos or tokenizer.eos_token_id is None:
        return "with no EOS closing each document, a kept text can encode to no ids, which the rejection filter drops"
    if config.tokenizer_backend != "hf":
        return f"tokenizer_backend={config.tokenizer_backend!r} encodes through its own proxy"
    if not isinstance(tokenizer, TokenizersBackend):
        return f"{type(tokenizer).__name__} has no fast backend to batch encode with"
    if overridden := _overridden_encode_path(tokenizer):
        return f"{type(tokenizer).__name__} replaces {overridden} on its way to the backend's batch encode"
    if shadowed := sorted(set(vars(tokenizer)) & set(_BACKEND_ENCODE_PATH)):
        return f"the tokenizer replaces {shadowed} on itself, on its way to the backend's batch encode"
    backend = tokenizer.backend_tokenizer
    if backend.truncation is not None or backend.padding is not None:
        return "the tokenizer's backend truncates or pads"
    if tokenizer.split_special_tokens or backend.encode_special_tokens:
        return "the tokenizer splits special tokens, a mode its own call sets on the backend"
    if type(backend) is not Tokenizer:
        return f"the tokenizer's backend is a {type(backend).__name__}, not the tokenizers library's own"
    if "encode_batch_fast" in vars(backend):
        return "the tokenizer's backend replaces encode_batch_fast on itself"
    model = backend.model
    if getattr(model, "dropout", None) or (getattr(model, "alpha", None) and getattr(model, "nbest_size", 1) != 1):
        return "the tokenizer's model samples its segmentation, so no two encodes need agree"
    widest = max(backend.get_vocab(with_added_tokens=True).values(), default=0)
    int32 = np.iinfo(np.int32)
    if widest > int32.max or not int32.min <= tokenizer.eos_token_id <= int32.max:
        return "a token id outside int32 would make the row map write int64 ids"
    if is_multi_rank_run():
        return "ranks share a coordinated bake through its cache files"
    starts = (multiprocessing.get_start_method(allow_none=True), multiprocess.get_start_method(allow_none=True))
    if (starts[0] or multiprocessing.get_all_start_methods()[0]) != "fork" or starts[1] not in (None, "fork"):
        return "workers inherit the tokenizer and texts by fork, and this process starts them otherwise"
    if not len(dataset) or config.text_field not in dataset.column_names:
        return "the split has no rows or no text column"
    if not _is_default_format(dataset):
        return "the split carries a format or transform that the row map would read its text through"
    if dataset.list_indexes():
        return "the split carries a search index, which refuses the row map's sharding"
    if clashing := sorted(set(dataset.column_names) & _PACKED_TEXT_COLUMNS):
        return f"the source columns {clashing} would set the width the row map writes its ids at"
    if not _is_plain_string_feature(dataset.features[config.text_field]):
        return f"the {config.text_field!r} column is {dataset.features[config.text_field]}, not plain strings"
    if not is_scratch_dataset_maps_active():
        return "the one pass streams its rows into the bake's scratch directory, and none is active"
    probe = _first_kept_texts(_text_column(dataset, config.text_field), _ONE_PASS_PROBE_ROWS)
    batched = [encoding.ids for encoding in backend.encode_batch_fast(probe, add_special_tokens=False)]
    per_row = [tokenizer(text, add_special_tokens=False, truncation=False)["input_ids"] for text in probe]
    if batched != per_row:
        return "the backend's batch encode gave other ids than the tokenizer's own call"
    return None


def tokenize_and_pack_text_dataset(
    dataset: Dataset, tokenizer: PreTrainedTokenizer, config: PreprocessingConfig, split_name: str = "train"
) -> Dataset:
    """The packed rows :func:`tokenize_dataset` then ``coordinated_pack`` write for a raw-text split, in one pass and
    with no tokenized split between them; only where :func:`resolve_one_pass_pack_refusal` returns None."""
    reject_unrendered_reasoning_effort(tokenizer, config.reasoning_effort_field)
    logger.info(f"Tokenizing and packing {split_name} split ({len(dataset)} examples) in one pass...")
    texts = _text_column(dataset, config.text_field)
    kept = _kept_rows(texts)
    rejection = _tokenization_rejection(config, split_name)
    _reject_fully_dropped_split(
        len(dataset), len(kept), config, split_name, stage=rejection["stage"], cause=rejection["cause"]
    )
    packed = coordinated_tokenize_and_pack_texts(
        texts,
        kept,
        tokenizer,
        seq_length=config.max_length,
        strategy=config.packing_strategy,
        split=split_name,
        num_proc=resolve_map_num_proc(config.num_proc),
    )
    report_rejected_rows(len(dataset), len(kept), rejection["context"])
    return packed


def _vision_columns(result: Any) -> dict[str, Any]:
    """Stored form: float16 ``pixel_values`` bytes with their shape, the patch grid as a list."""
    columns = {}
    if "pixel_values" in result:
        pixel_values = result["pixel_values"]
        if hasattr(pixel_values, "numpy"):
            pixel_values = pixel_values.numpy()
        columns["pixel_values"] = pixel_values.astype("float16").tobytes()
        columns["pixel_values_shape"] = list(pixel_values.shape)
    for column in VLM_GRID_COLUMNS:
        if column in result:
            grid = result[column]
            if hasattr(grid, "numpy"):
                grid = grid.numpy()
            columns[column] = grid.tolist() if hasattr(grid, "tolist") else grid
    return columns


def _vlm_labels(
    input_ids: list[int],
    attention_mask: list[int],
    *,
    tokenizer: PreTrainedTokenizer,
    config: PreprocessingConfig,
    response_token_ids: list[int] | None,
    image_token_ids: tuple[int, ...],
    eos_token_ids: frozenset[int],
    span_bounds: SpanBounds | None,
) -> list[int]:
    if config.train_on_completions_only:
        return _completion_only_labels(
            input_ids,
            tokenizer,
            config.assistant_message_template,
            response_token_ids,
            extra_ignore_token_ids=image_token_ids,
            eos_token_ids=eos_token_ids,
            span_bounds=span_bounds,
        )
    # The runtime builder, given the row's all-ones mask so its pad-value fallback cannot erase a real EOS at pad==eos.
    return build_training_labels(
        torch.tensor(input_ids, dtype=torch.long),
        tokenizer,
        None,
        False,
        extra_ignore_token_ids=image_token_ids,
        attention_mask=torch.tensor(attention_mask, dtype=torch.long),
    ).tolist()


def tokenize_vlm_row(
    example: dict[str, Any],
    *,
    config: PreprocessingConfig,
    processor: Any,
    tokenizer: PreTrainedTokenizer,
    response_token_ids: list[int] | None,
    image_token_ids: tuple[int, ...],
    eos_token_ids: frozenset[int],
    span_bounds: SpanBounds | None,
) -> dict[str, Any]:
    """Through the runtime VLM path's own builder and renderer, so it tokenizes as an untouched run renders it, its
    last assistant turn closed against ``eos_token_ids`` alike. An empty, over-length or bad-data row becomes the
    all-None row, Arrow-safe because the map pins ``VLM_OUTPUT_FEATURES``. A media part no collator feeds raises
    instead: dropping it would leave an artifact looking whole with those rows gone."""
    reject_unsupported_media_parts(example.get(config.conversation_field), "A row of this VLM bake")
    try:
        raw_conversation = resolve_json_value(example.get(config.conversation_field))
        if not raw_conversation:
            return dict.fromkeys(VLM_OUTPUT_FEATURES)
        history, images = build_vlm_history(
            raw_conversation,
            example.get(config.images_field) if config.images_field else None,
            system_prompt=config.system_prompt,
            model_supports_system_role=config.model_supports_system_role,
        )
        # No truncation: cutting expanded image placeholders desyncs text from vision.
        text = render_vlm_training_text(processor, tokenizer, history, eos_token_ids)
        result = run_vlm_processor(processor, [text], [images], padding=False, truncation=False)
        # Text-only rows may drop such extras, being derivable from input_ids alone.
        unsupported = set(result) - set(VLM_OUTPUT_FEATURES)
        if unsupported and images:
            raise NotImplementedError(
                f"Processor emitted vision keys {sorted(unsupported)} the preprocessed VLM schema "
                "cannot store — train this model family through the runtime VLM path instead."
            )
        input_ids, attention_mask = result["input_ids"], result["attention_mask"]
        input_ids = input_ids[0] if input_ids.dim() == 2 else input_ids
        attention_mask = attention_mask[0] if attention_mask.dim() == 2 else attention_mask
        if input_ids.shape[0] > config.max_length:
            return dict.fromkeys(VLM_OUTPUT_FEATURES)
        output = {
            **dict.fromkeys(VLM_OUTPUT_FEATURES),
            **_vision_columns(result),
            "input_ids": input_ids.tolist(),
            "attention_mask": attention_mask.tolist(),
        }
        output["labels"] = _vlm_labels(
            output["input_ids"],
            output["attention_mask"],
            tokenizer=tokenizer,
            config=config,
            response_token_ids=response_token_ids,
            image_token_ids=image_token_ids,
            eos_token_ids=eos_token_ids,
            span_bounds=span_bounds,
        )
        return output
    except _VLM_ROW_DATA_ERRORS as e:
        logger.warning(f"Dropping VLM example ({type(e).__name__}: {e})")
        return dict.fromkeys(VLM_OUTPUT_FEATURES)


def tokenize_vlm_dataset(
    dataset: Dataset,
    processor: Any,
    config: PreprocessingConfig,
    split_name: str = "train",
    *,
    eos_token_ids: frozenset[int] | None = None,
) -> Dataset:
    """Input_ids with expanded placeholders, attention_mask, labels, fp16 ``pixel_values`` and their patch grid;
    resolves unset terminators."""
    unrendered = [knob for knob in (*TEMPLATE_COLUMN_KNOBS, "interleaved_thinking") if getattr(config, knob)]
    if unrendered:
        raise NotImplementedError(
            f"VLM offline preprocessing does not render {unrendered} — the preprocessed tokenization would silently "
            f"diverge from the runtime render. Train these datasets through the runtime VLM path instead."
        )
    logger.info(f"Tokenizing VLM {split_name} split ({len(dataset)} examples)...")

    processor = install_processor_backend(processor, config.tokenizer_backend)
    tokenizer = resolve_tokenizer(processor)
    if eos_token_ids is None:
        eos_token_ids = resolve_label_eos_token_ids(config, tokenizer)
    tokenize_row = functools.partial(
        tokenize_vlm_row,
        config=config,
        processor=processor,
        tokenizer=tokenizer,
        response_token_ids=(
            tokenize_response_template(config.assistant_message_template, tokenizer)
            if config.train_on_completions_only
            else None
        ),
        # Read once from the full vocab; sorted so the key does not depend on set order.
        image_token_ids=tuple(sorted(resolve_image_token_ids(tokenizer, processor))),
        eos_token_ids=eos_token_ids,
        span_bounds=(
            resolve_span_bounds(tokenizer, config.assistant_message_template, eos_token_ids, template_owner=processor)
            if config.train_on_completions_only
            else None
        ),
    )
    tokenized = coordinated_map(
        dataset,
        tokenize_row,
        desc=f"tokenizing VLM {split_name}",
        num_proc=resolve_map_num_proc(config.num_proc),
        remove_columns=[col for col in dataset.column_names if col not in VLM_OUTPUT_FEATURES],
        features=VLM_OUTPUT_FEATURES,
        # The key reads ``config`` by type alone, so every field the row reads rides here; the pixel budget lives on
        # the image processor.
        cache_key_extras={
            "max_length": config.max_length,
            "conversation_field": config.conversation_field,
            "system_prompt": config.system_prompt,
            "model_supports_system_role": config.model_supports_system_role,
            "images_field": config.images_field,
            "train_on_completions_only": config.train_on_completions_only,
            "assistant_template": config.assistant_message_template,
            "eos_token_ids": sorted(eos_token_ids),
            "min_pixels": config.min_pixels,
            "max_pixels": config.max_pixels,
        },
    )
    tokenized = _drop_rejected_rows(
        tokenized,
        config,
        split_name,
        stage="VLM tokenization",
        cause=(
            "a wrong field name (check conversation_field), a processor that cannot render the "
            "conversations, or an assistant_message_template that does not match the rendered "
            "assistant turn"
        ),
        context=f"VLM tokenization of '{split_name}'",
    )
    _reject_fully_masked_labels(tokenized, split_name)
    return tokenized
