#!/usr/bin/env python3
"""HARD GATE before any training (step 0 of G): the tokens Halo trains on must equal the tokens vLLM sampled.

Runs INSIDE Halo's image (hopper-1.3.0, Halo importable, the real Lightning tokenizer). It renders the built rows with
the code path the trainers run at Halo 2e91de0e and compares, per sampled record, with the ids vLLM recorded
(prompt_token_ids, completion_token_ids; see render_gate.py for the checks and the one allowed suffix):

  SFT (scripts/training/sft.py, train_on_completions_only; a packed config, bfd only, is checked row by row as the
  unpacked rows its packs hold, which Nemotron-H isolates):
    build_chat_row_processor(...) as prepare_chat_text_split calls it (halo/entrypoints/data_setup.py:643-660), then
    the collator select_data_collator(...) returns for the config (sft.py:186-200), whose labels are the loss mask.
  Offline GRPO (scripts/training/grpo/offline.py):
    render_prompt_completions(partial(render_chat_template, tokenizer, **chat_template_kwargs(row, ...)), ...) as
    render_offline_grpo_row does (offline.py:43-54), then tokenize_prompt_completions(..., truncation_mode="keep_end",
    joint_boundary=False) as tokenize_offline_grpo_rows does (halo/trainers/grpo/offline/group_rows.py:49-57).

  Teacher SFT rows (manifest origin "teacher": OpenRouter answers, no Lightning ids): the user turn rendered with
    render_chat_template(..., add_generation_prompt=True, **--chat-template-kwargs) and tokenized without added
    specials, as vLLM's chat endpoint builds a prompt; the assistant text encoded the same way. The text must decode
    back exactly, hold no end-of-turn id, and be the labelled ids (plus the allowed suffix) from the first answer
    position of Halo's SFT render.

  Repaired SFT rows (manifest origin "repaired": a failing answer of the approved base model fixed at the
    declaration only inside its own text): the record's sampled ids decode to its emitted text, a fresh score.py
    diagnostic gives the fix and the fixed answer is re-scored afresh (score.py must run here, or the rows
    fail), the row is the record's turn with only that fix, its text checked by the round trip after the record's
    vLLM prompt ids (render_gate.py, r0-r1).

  Base-nebius rows (Nebius-sampled Lightning turns) are checked by ids as base rows, their prompt ids against the
    served prompt rendered here. A merged rows file (merge_sft_parts.py) is checked part by part, each part's task set
    against its own isolation report.

Exit 0 only if every checked row passes; any mismatch, or a record without token ids, exits 1 and prints the first
differing position with decoded context. Rows are mapped back to records through the builders' manifests.

  (from the Halo checkout root, the trainer's working directory; --completions every source file, teacher files too)
  python3 competition/verilog/check_render_tokens.py --completions <base>.jsonl --completions <teacher>.jsonl \\
    --sft-rows competition/verilog/data/train/lightning_sft.jsonl \\
    --sft-manifest competition/verilog/data/train/sft_manifest.json \\
    --grpo-rows data/train/lightning_offline_grpo.jsonl --grpo-manifest data/train/grpo_manifest.json \\
    --revision a9904d24bcc1d289a1950fa9d2b978c47cf903b9
"""

import json
import sys
from functools import partial
from pathlib import Path

from halo.data.chat_render import render_chat_template
from halo.data.collators.factory import select_data_collator
from halo.data.conversation import chat_template_kwargs
from halo.data.pipeline.prompt_completion import render_prompt_completions, tokenize_prompt_completions
from halo.data.pipeline.text_rows import build_chat_row_processor
from halo.data.turn_markers import resolve_eos_token_ids
from halo.model_loading.tokenizer_setup import load_processing_class, resolve_tokenizer
from transformers import AutoConfig, GenerationConfig

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import render_gate  # noqa: E402

MODEL = "nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16"
REVISION = "a9904d24bcc1d289a1950fa9d2b978c47cf903b9"
SFT_CONFIG = ROOT / "configs" / "sft-lightning-verilog-lora.yaml"
GRPO_CONFIG = ROOT / "configs" / "offline-grpo-lightning-verilog-real-lora.yaml"


def generation_config(model, revision):
    try:
        return GenerationConfig.from_pretrained(model, revision=revision)
    except OSError:
        return None


class HaloPath:
    """Halo's own tokenization of SFT and offline-GRPO rows, as the trainers run it."""

    def __init__(self, model, revision, sft_cfg, grpo_cfg, serve_kwargs):
        self.serve_kwargs = serve_kwargs
        self.thinking = serve_kwargs.get("enable_thinking", True)  # Lightning's template thinks unless told not to
        self.tokenizer = resolve_tokenizer(load_processing_class(model, revision=revision))
        if sft_cfg.get("pad_token"):
            self.tokenizer.pad_token = sft_cfg["pad_token"]
        hf_config = AutoConfig.from_pretrained(model, revision=revision)
        gen = generation_config(model, revision)
        self.eos_ids = frozenset(resolve_eos_token_ids(self.tokenizer, hf_config, gen))
        self.sft_processor = build_chat_row_processor(
            tokenizer=self.tokenizer, max_length=int(sft_cfg["max_length"]),
            conversation_field=sft_cfg.get("conversation_field", "prompt"), eos_token_ids=self.eos_ids)
        self.collator = select_data_collator(
            tokenizer=self.tokenizer, padding_free=False, packing=False,
            train_on_completions_only=str(sft_cfg.get("train_on_completions_only", "true")).lower() == "true",
            assistant_message_template=sft_cfg.get("assistant_message_template"), model_config=hf_config,
            generation_config=gen, per_device_train_batch_size=1, per_device_eval_batch_size=1)
        self.marker_ids = self.encode(sft_cfg.get("assistant_message_template") or "")
        self.max_prompt_length = int(grpo_cfg["max_prompt_length"])
        self.max_completion_length = int(grpo_cfg["max_completion_length"])

    def decode(self, ids):
        return self.tokenizer.decode(list(ids))

    def encode(self, text):
        return self.tokenizer.encode(text, add_special_tokens=False)

    def generation_prompt_ids(self, messages):
        text = render_chat_template(self.tokenizer, messages, add_generation_prompt=True, **self.serve_kwargs)
        return self.encode(text)

    def sft(self, row):
        tok = self.sft_processor(row)
        if list(tok["attention_mask"]) == [0]:
            return [], []  # Halo's rejection row: dropped as longer than max_length
        batch = self.collator([dict(tok)])
        return batch["input_ids"][0].tolist(), batch["labels"][0].tolist()

    def grpo(self, row):
        kwargs = chat_template_kwargs(row, interleaved_thinking=False, tools_field=None, reasoning_effort_field=None)
        prompt, completions = render_prompt_completions(
            partial(render_chat_template, self.tokenizer, **kwargs), row["prompt"],
            [("completions", c) for c in row["completions"]])
        return tokenize_prompt_completions(
            prompt, completions, self.tokenizer, max_prompt_length=self.max_prompt_length,
            max_completion_length=self.max_completion_length, truncation_mode="keep_end", joint_boundary=False,
            eos_token_ids=self.eos_ids)


def main(argv=None):
    args = render_gate.parser(__doc__.splitlines()[0], MODEL, REVISION, SFT_CONFIG, GRPO_CONFIG).parse_args(argv)
    for rows, manifest in ((args.sft_rows, args.sft_manifest), (args.grpo_rows, args.grpo_manifest)):
        if rows and not manifest:
            raise SystemExit(f"{rows}: give its manifest too (rows are mapped to records through it)")
    sft_cfg = render_gate.config_values(args.sft_config)
    if args.sft_rows:
        # The trainer reads its dataset from the plan's working directory, the one this gate runs in.
        problems = (render_gate.config_problems(sft_cfg, args.model, args.revision, args.sft_rows, Path.cwd())
                    + render_gate.packing_problems(sft_cfg))
        if problems:
            raise SystemExit(f"{args.sft_config} would not train the gated rows: " + "; ".join(problems))
    path = HaloPath(args.model, args.revision, sft_cfg, render_gate.config_values(args.grpo_config),
                    json.loads(args.chat_template_kwargs))
    report = render_gate.run(args, path)
    print("\n".join(render_gate.summary_lines(report)))
    if args.report:
        Path(args.report).write_text(json.dumps({"checked": report.checked, "suffixes": report.suffixes,
                                                 "failures": report.failures}, indent=2) + "\n")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
