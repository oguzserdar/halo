#!/usr/bin/env python3
"""The token-render gate (render_gate.py) on a CPU, with a fake ChatML tokenizer and fake Halo paths. The real Halo
path (check_render_tokens.py) needs Halo and the Lightning tokenizer and runs only in Halo's image.

The fake template follows the shape nemotron-h.md:154 describes for Lightning: an assistant turn with no reasoning
renders as <think></think> plus its text, and here the thinking-off generation prompt prefills that empty block. That
prefill is an ASSUMPTION about the real template; the gate in the image settles it."""

import hashlib
import json
import shutil
import re
import subprocess
import sys
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build_sft_rows  # noqa: E402
import merge_sft_parts  # noqa: E402
import isolation  # noqa: E402
import render_gate  # noqa: E402
from fixtures.make_fixture import F  # noqa: E402
from prompts import task_messages  # noqa: E402
import train_intake  # noqa: E402
from run_records import (REVISION, nebius_record, nebius_settings_for, record, settings_for, teacher_record,  # noqa: E402
                         write_nebius_run,
                         write_run, write_teacher_run)
from tasksets import load_taskset  # noqa: E402

SPECIALS = ["<|im_start|>", "<|im_end|>", "<think>", "</think>"]
EOS = 1  # <|im_end|>
GEN_PROMPT = "<|im_start|>assistant\n<think></think>"


class FakeTokenizer:
    """Specials are one id each; every other character is one id. lossy=True maps a tab to a space (a tokenizer that
    normalises text, so a decode does not give the text back)."""

    def __init__(self, lossy=False):
        self.vocab = {t: i for i, t in enumerate(SPECIALS)}
        self.inv = dict(enumerate(SPECIALS))
        self.lossy = lossy

    def encode(self, text):
        if self.lossy:
            text = text.replace("\t", " ")
        out = []
        for piece in re.split("(" + "|".join(map(re.escape, SPECIALS)) + ")", text):
            if piece in self.vocab:
                out.append(self.vocab[piece])
            else:
                for ch in piece:
                    if ch not in self.vocab:
                        self.vocab[ch] = len(self.vocab)
                        self.inv[self.vocab[ch]] = ch
                    out.append(self.vocab[ch])
        return out

    def decode(self, ids):
        return "".join(self.inv[i] for i in ids)


GEN_PROMPT_THINKING = "<|im_start|>assistant\n<think>\n"


def render(messages, add_generation_prompt=False, trim=False, thinking=False):
    """Lightning's template (a9904d24) in the shape the gate meets: an assistant turn holding no think tag renders
    as <think></think> plus its text, one holding them as it is; the generation prompt prefills <think></think>
    thinking off, <think>\n thinking on. trim=True: the template strips the assistant text."""
    text = ""
    for m in messages:
        content = m["content"].strip() if trim and m["role"] == "assistant" else m["content"]
        think = "<think></think>" if m["role"] == "assistant" and "<think>" not in content else ""
        text += f"<|im_start|>{m['role']}\n{think}{content}<|im_end|>\n"
    return text + ((GEN_PROMPT_THINKING if thinking else GEN_PROMPT) if add_generation_prompt else "")


class FakePath:
    """sft: Halo's padded SFT labelling (PADDED_SPAN_POLICY in halo/data/completion_spans.py): the loss runs from the
    START of `marker` (include_marker=True: the marker's own tokens are labelled) through the end-of-turn id, the
    newline after it unlabelled. include_marker=False starts after the marker instead, which no SFT config can select
    today; the gate refuses it (the span must start at the marker). grpo: Halo's split, the prompt rendered WITHOUT a generation
    prompt (render_prompt_completions), unless aligned=True."""

    def __init__(self, marker="<|im_start|>assistant\n<think></think>", aligned=False, max_length=10_000, trim=False,
                 lossy=False, label_edit=None, include_marker=True, thinking=False):
        self.tok, self.marker, self.aligned, self.max_length = FakeTokenizer(lossy), marker, aligned, max_length
        self.trim, self.label_edit, self.include_marker, self.thinking = trim, label_edit, include_marker, thinking
        self.eos_ids = {EOS}
        self.marker_ids = self.tok.encode(marker)

    def decode(self, ids):
        return self.tok.decode(ids)

    def encode(self, text):
        return self.tok.encode(text)

    def generation_prompt_ids(self, messages):
        return self.tok.encode(render(messages, add_generation_prompt=True, thinking=self.thinking))

    def sft(self, row):
        ids = self.tok.encode(render(row["prompt"], trim=self.trim))
        if len(ids) > self.max_length:
            return [], []
        m = self.tok.encode(self.marker)
        marker = next((i for i in range(len(ids)) if ids[i:i + len(m)] == m), None)
        if marker is None:  # Halo warns and trains nothing in a row its marker misses
            return ids, [render_gate.IGNORE] * len(ids)
        start = marker if self.include_marker else marker + len(m)
        end = next(i for i in range(start, len(ids)) if ids[i] in self.eos_ids)
        labels = [render_gate.IGNORE] * start + ids[start:end + 1] + [render_gate.IGNORE] * (len(ids) - end - 1)
        return ids, self.label_edit(labels) if self.label_edit else labels


    def grpo(self, row):
        prompt = render(row["prompt"], add_generation_prompt=self.aligned)
        comps = []
        for c in row["completions"]:
            ids = self.tok.encode(render(row["prompt"] + c)[len(prompt):])
            comps.append(ids if EOS in ids else ids + [EOS])  # Halo closes a turn with no terminator
        return self.tok.encode(prompt), comps


def after_marker(**kw):
    """Halo's labelling with the full thinking-off prefill as marker: what the gate accepts, for tests of its other
    checks."""
    return FakePath(**kw)

def vllm_record(tok, cid, user, answer, with_eos=True):
    p = tok.encode(render([{"role": "user", "content": user}], add_generation_prompt=True))
    c = tok.encode(answer) + ([EOS] if with_eos else [])
    return {"completion_id": cid, "prompt_token_ids": p, "completion_token_ids": c}


def sft_row(user, answer):
    return {"prompt": [{"role": "user", "content": user}, {"role": "assistant", "content": answer}]}


def grpo_row(user, answers):
    return {"prompt": [{"role": "user", "content": user}],
            "completions": [[{"role": "assistant", "content": a}] for a in answers], "rewards": [1.0, 0.0][:len(answers)]}


class Sft(unittest.TestCase):
    def _check(self, path, rec_mutator=None, answer="module m; endmodule"):
        rec = vllm_record(path.tok, "c0", "write m", answer)
        if rec_mutator:
            rec_mutator(rec)
        report = render_gate.Report()
        render_gate.check_sft(report, [(0, sft_row("write m", answer))], {0: rec}, path)
        return report

    def test_matching_render_passes_with_the_newline_suffix(self):
        report = self._check(after_marker())
        self.assertTrue(report.ok, report.failures)
        self.assertEqual(report.suffixes, {"end-of-turn '<|im_end|>'": 1})

    def test_a_marker_short_of_the_prefill_labels_exactly_the_served_prefill(self):
        # assistant_message_template "<|im_start|>assistant\n" when vLLM prefilled <think></think>: the labelled
        # prompt tokens are the turn header and <think></think>, the served prefill, which the owner rule allows.
        self.assertTrue(self._check(FakePath(marker="<|im_start|>assistant\n")).ok)

    def test_a_loss_that_starts_after_the_marker_fails(self):
        report = self._check(FakePath(include_marker=False))
        self.assertEqual({f["kind"] for f in report.failures}, {"mask"})

    def test_prompt_mismatch_reports_position_and_context(self):
        report = self._check(after_marker(), lambda r: r["prompt_token_ids"].__setitem__(3, 0))
        f = next(f for f in report.failures if f["kind"] == "prompt")
        self.assertIn("first difference at position 3", f["message"])

    def test_other_suffix_refused(self):
        self.assertIsNone(render_gate.allowed_suffix([5, 6, 7], [EOS], FakeTokenizer().decode, {EOS}))
        tok = FakeTokenizer()
        self.assertIsNone(render_gate.allowed_suffix(tok.encode("x"), [EOS], tok.decode, {EOS}))
        self.assertIsNone(render_gate.allowed_suffix([EOS], [EOS], tok.decode, {EOS}))  # a second end-of-turn

    def test_missing_token_ids_fail(self):
        for mutate in (lambda r: r.pop("prompt_token_ids"), lambda r: r.__setitem__("completion_token_ids", [])):
            with self.subTest(mutate=mutate):
                report = self._check(after_marker(), mutate)
                self.assertEqual([f["kind"] for f in report.failures], ["missing_token_ids"])
        report = render_gate.Report()
        render_gate.check_sft(report, [(0, sft_row("a", "b"))], {}, after_marker())
        self.assertEqual([f["kind"] for f in report.failures], ["missing_token_ids"])

    def test_row_dropped_over_max_length_fails(self):
        report = self._check(after_marker(max_length=5))
        self.assertEqual([f["kind"] for f in report.failures], ["dropped"])

    def test_label_ids_are_compared_not_input_ids(self):
        # A collator that puts the right positions in the loss but the wrong target ids there.
        path = after_marker(label_edit=lambda labels: [t + 1 if t not in (render_gate.IGNORE, EOS) else t for t in labels])
        report = self._check(path)
        self.assertTrue({"mask", "completion"} & {f["kind"] for f in report.failures}, report.failures)

    def test_the_final_end_of_turn_must_be_supervised(self):
        # The labelled span stops before <|im_end|>: the model would never learn to stop.
        path = after_marker(label_edit=lambda labels: [render_gate.IGNORE if t == EOS else t for t in labels])
        report = self._check(path, lambda r: r["completion_token_ids"].pop())
        self.assertIn("no_eos", [f["kind"] for f in report.failures])
        report = self._check(path)  # the sampled ids end with the stop id, which must then be labelled too
        self.assertFalse(report.ok)


class TrainerLabelling(unittest.TestCase):
    """Halo's SFT trainer labels its assistant_message_template's own tokens (include_marker=True, owner-approved). The
    labelled span starts at the marker, the served turn's header; its prompt tokens are exactly the served prefill;
    nothing before the marker is labelled, and the model's output follows without a gap."""

    def check(self, path):
        rec = vllm_record(path.tok, "c0", "write m", "module m; endmodule")
        report = render_gate.Report()
        render_gate.check_sft(report, [(0, sft_row("write m", "module m; endmodule"))], {0: rec}, path)
        return report

    def test_the_full_prefill_as_marker_passes(self):
        marker = render_gate.config_values(ROOT / "configs" / "sft-lightning-verilog-lora.yaml")[
            "assistant_message_template"]
        self.assertEqual(marker, GEN_PROMPT)
        report = self.check(FakePath(marker=marker))
        self.assertTrue(report.ok, report.failures)

    def test_labelled_prompt_tokens_that_are_not_the_served_prefill_fail(self):
        def other_prefill(labels):  # the marker's last token trained as another id
            first = next(k for k, lab in enumerate(labels) if lab != render_gate.IGNORE)
            n = len(FakePath().tok.encode(GEN_PROMPT))
            return labels[:first + n - 1] + [0] + labels[first + n:]
        self.assertIn("mask", {f["kind"] for f in self.check(FakePath(label_edit=other_prefill)).failures})

    def test_the_header_marker_passes_thinking_off_too(self):
        self.assertTrue(self.check(FakePath(marker="<|im_start|>assistant\n")).ok)

    def test_any_other_supervised_token_before_the_answer_fails(self):
        def one_more(labels):
            first = next(k for k, lab in enumerate(labels) if lab != render_gate.IGNORE)
            return labels[:first - 1] + [0] + labels[first:]  # the newline before the prefill, labelled too
        self.assertIn("mask", {f["kind"] for f in self.check(FakePath(label_edit=one_more)).failures})

    def test_shifted_answer_targets_fail(self):
        def shift(by):
            def edit(labels):
                first = next(k for k, lab in enumerate(labels) if lab != render_gate.IGNORE)
                answer = first + len(FakePath().tok.encode(GEN_PROMPT))
                body = labels[answer:]
                if by > 0:  # the answer's targets one position late: a gap after the marker
                    return labels[:answer] + [render_gate.IGNORE] * by + body[:len(body) - by]
                return labels[:answer] + body[-by:] + [render_gate.IGNORE] * -by  # one position early
            return edit
        for by in (1, -1):
            with self.subTest(by=by):
                self.assertIn("mask", {f["kind"] for f in self.check(FakePath(label_edit=shift(by))).failures})

    def test_targets_must_be_the_ids_at_their_positions(self):
        def next_id(labels):  # every target is the id of the following position, a shifted copy
            return [lab if lab == render_gate.IGNORE else (labels[k + 1] if k + 1 < len(labels) else lab)
                    for k, lab in enumerate(labels)]
        self.assertFalse(self.check(FakePath(label_edit=next_id)).ok)

    def test_the_double_labels_from_the_marker_through_end_of_turn(self):
        path = FakePath(marker="<|im_start|>assistant\n")
        ids, labels = path.sft(sft_row("q", "a"))
        trained = [k for k, lab in enumerate(labels) if lab != render_gate.IGNORE]
        self.assertEqual(path.decode([ids[k] for k in trained]), "<|im_start|>assistant\n<think></think>a<|im_end|>")


class ThinkingOn(unittest.TestCase):
    """Thinking-on rows, marker "<|im_start|>assistant\n" (Halo's probe renders it): the labelled span is the served
    prefill <|im_start|>assistant\n<think>\n, then the reasoning, </think>, the answer and end-of-turn, exactly what
    the model emits after it."""

    PLAN = "scan down\n"
    ROW = f"<think>\n{PLAN}</think>\n\nmodule m; endmodule"

    def path(self, **kw):
        return FakePath(**{"marker": "<|im_start|>assistant\n", "thinking": True, **kw})

    def check(self, path, origin="teacher", records=None, row=ROW):
        report = render_gate.Report()
        render_gate.check_sft(report, [(0, sft_row("write m", row))], records or {}, path, origins={0: origin},
                              thinking=True, checks={0: "ids"})
        return report

    def base_record(self, path, emitted):
        p = path.tok.encode(render([{"role": "user", "content": "write m"}], add_generation_prompt=True,
                                   thinking=True))
        return {0: {"completion_id": "c0", "prompt_token_ids": p,
                    "completion_token_ids": path.tok.encode(emitted) + [EOS]}}

    def test_teacher_row_passes(self):
        report = self.check(self.path())
        self.assertTrue(report.ok, report.failures)

    def test_a_base_answer_that_differs_from_the_sampled_ids_fails(self):
        # The reasoning and </think> match, the answer after them is not what the model emitted.
        path = self.path()
        report = self.check(path, "base", self.base_record(path, f"{self.PLAN}</think>\n\nmodule m2; endmodule"))
        self.assertIn("completion", {f["kind"] for f in report.failures})

    def test_a_base_row_must_train_exactly_the_sampled_ids_end_of_turn_included(self):
        path = self.path()
        rec = self.base_record(path, self.ROW[len("<think>\n"):])
        rec[0]["completion_token_ids"].pop()  # sampled without its end-of-turn id: Halo's added one is not sampled
        self.assertIn("completion", {f["kind"] for f in self.check(path, "base", rec).failures})

    def test_a_non_canonical_base_row_is_checked_by_its_text(self):
        # The model spelled </think> out character by character: the ids decode to the row's text, but re-encoding
        # that text gives the special id. The row trains the canonical encoding of exactly that text.
        path = self.path()
        P = path.tok.encode(render([{"role": "user", "content": "write m"}], add_generation_prompt=True, thinking=True))
        emitted = self.ROW[len("<think>\n"):]
        spelled = path.tok.encode(self.PLAN) + [path.tok.encode(ch)[0] for ch in "</think>"] + \
            path.tok.encode(emitted.split("</think>", 1)[1]) + [EOS]
        rec = {0: {"completion_id": "c0", "prompt_token_ids": P, "completion_token_ids": spelled}}
        report = render_gate.Report()
        render_gate.check_sft(report, [(0, sft_row("write m", self.ROW))], rec, path, origins={0: "base"},
                              thinking=True, checks={0: "text"})
        self.assertTrue(report.ok, report.failures)
        self.assertEqual(report.checked["sft_rows_by_text"], 1)
        # The same ids under a row whose text differs fail; and the manifest must name the check the ids need.
        other = sft_row("write m", self.ROW.replace("module m", "module n"))
        for row, checks in ((other, {0: "text"}), (sft_row("write m", self.ROW), {0: "ids"})):
            report = render_gate.Report()
            render_gate.check_sft(report, [(0, row)], rec, path, origins={0: "base"}, thinking=True, checks=checks)
            self.assertFalse(report.ok)

    def test_base_row_with_the_sampled_reasoning_passes(self):
        path = self.path()
        emitted = self.ROW[len("<think>\n"):]
        report = self.check(path, "base", self.base_record(path, emitted))
        self.assertTrue(report.ok, report.failures)

    def test_base_reasoning_that_differs_from_the_sampled_ids_fails(self):
        # The reasoning parser dropped a newline: the row would train text the model did not emit.
        path = self.path()
        report = self.check(path, "base", self.base_record(path, f"{self.PLAN}\n</think>\n\nmodule m; endmodule"))
        self.assertIn("reasoning", {f["kind"] for f in report.failures})

    def test_the_thinking_off_marker_or_prompt_fails(self):
        self.assertFalse(self.check(FakePath(thinking=True)).ok)  # marker <think></think>: not the served prefill
        self.assertFalse(self.check(FakePath(marker=GEN_PROMPT_THINKING)).ok)  # thinking-off generation prompt

    def test_the_full_thinking_prefill_as_marker_passes_too(self):
        self.assertTrue(self.check(self.path(marker=GEN_PROMPT_THINKING)).ok)

    def test_a_loss_after_the_marker_fails(self):
        self.assertEqual({f["kind"] for f in self.check(self.path(include_marker=False)).failures}, {"mask"})

    def test_the_thinking_config_marker_is_the_turn_header_and_passes(self):
        cfg = render_gate.config_values(ROOT / "configs" / "sft-lightning-verilog-lora-v2.yaml")
        self.assertEqual(cfg["assistant_message_template"], "<|im_start|>assistant\n")
        self.assertTrue(self.check(self.path(marker=cfg["assistant_message_template"])).ok)
        rows = ROOT / "data" / "train" / "lightning_sft_thinking_v2.jsonl"
        self.assertEqual(render_gate.config_problems(cfg, "nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16",
                                                     "a9904d24bcc1d289a1950fa9d2b978c47cf903b9", rows,
                                                     ROOT.parent.parent), [])

    def test_a_repaired_row_must_keep_the_sampled_reasoning_ids_and_text(self):
        path = self.path()

        def rec(emitted, sampled=None):
            r = self.base_record(path, sampled or emitted)
            r[0]["emitted_text"] = emitted
            return r
        same = rec(f"{self.PLAN}</think>\n\nmodule m0; endmodule")
        self.assertTrue(self.check(path, "repaired", same).ok, self.check(path, "repaired", same).failures)
        other = rec(f"scan up\n</think>\n\nmodule m0; endmodule")
        self.assertEqual([f["kind"] for f in self.check(path, "repaired", other).failures], ["reasoning"])
        # The sampled ids must decode to the emitted text the fix is derived from, whatever their reasoning.
        lying = rec(f"{self.PLAN}</think>\n\nmodule m0; endmodule", f"{self.PLAN}</think>\n\nmodule m1; endmodule")
        self.assertEqual([f["kind"] for f in self.check(path, "repaired", lying).failures], ["emitted"])
        self.assertEqual([f["kind"] for f in self.check(path, "repaired", {}).failures], ["missing_token_ids"])

    def test_a_row_without_the_think_opening_fails(self):
        report = self.check(self.path(), row="module m; endmodule")
        self.assertIn("row", {f["kind"] for f in report.failures})


class TeacherSft(unittest.TestCase):
    """Teacher rows (OpenRouter answers, no Lightning ids): routed by the manifest origin, checked by the round trip."""

    def _check(self, path, answer="module m; endmodule", origin="teacher", records=None):
        report = render_gate.Report()
        render_gate.check_sft(report, [(0, sft_row("write m", answer))], records or {}, path, origins={0: origin})
        return report

    def test_round_trip_passes(self):
        report = self._check(after_marker())
        self.assertTrue(report.ok, report.failures)
        self.assertEqual((report.checked["sft_teacher_rows"], report.checked["sft_rows"]), (1, 0))
        self.assertEqual(report.suffixes, {"end-of-turn '<|im_end|>'": 1})

    def test_template_that_trims_the_text_fails(self):
        report = self._check(after_marker(trim=True), answer="module m; endmodule\n")
        self.assertEqual([f["kind"] for f in report.failures], ["completion"])

    def test_literal_end_of_turn_in_the_text_fails(self):
        report = self._check(after_marker(), answer="module m; endmodule<|im_end|>more")
        self.assertIn("eos_in_text", [f["kind"] for f in report.failures])

    def test_lossy_tokenizer_fails_the_round_trip(self):
        report = self._check(after_marker(lossy=True), answer="module m;\tendmodule")
        self.assertEqual([f["kind"] for f in report.failures], ["roundtrip"])

    def test_a_marker_that_is_not_the_served_turn_header_fails(self):
        report = self._check(FakePath(marker="<|im_start|>"))  # the span would start at the user turn
        self.assertEqual({f["kind"] for f in report.failures}, {"mask"})

    def test_row_over_max_length_fails(self):
        report = self._check(after_marker(max_length=5))
        self.assertEqual([f["kind"] for f in report.failures], ["dropped"])

    def test_routing_is_by_origin_not_by_token_ids(self):
        # a base row whose record lacks ids still fails; it is not let through as a teacher row
        report = self._check(after_marker(), origin="base", records={0: {"completion_id": "c0"}})
        self.assertEqual([f["kind"] for f in report.failures], ["missing_token_ids"])
        for origin in (None, "other"):
            with self.subTest(origin=origin):
                self.assertEqual([f["kind"] for f in self._check(after_marker(), origin=origin).failures], ["origin"])


class Grpo(unittest.TestCase):
    def _check(self, path):
        tok = path.tok
        recs = [vllm_record(tok, "a", "write m", "module m; endmodule"), vllm_record(tok, "b", "write m", "nope")]
        report = render_gate.Report()
        render_gate.check_grpo(report, [(0, grpo_row("write m", ["module m; endmodule", "nope"]))], {0: recs}, path)
        return report

    def test_halo_split_without_generation_prompt_is_caught(self):
        # render_prompt_completions renders the prompt with add_generation_prompt=False, so Halo's prompt ends at the
        # user turn and the assistant header joins the completion. Against a vLLM prompt holding the generation
        # prompt, both checks fail, and the gate says where.
        report = self._check(FakePath())
        kinds = [f["kind"] for f in report.failures]
        self.assertEqual(kinds.count("prompt"), 2)
        self.assertEqual(kinds.count("completion"), 2)
        self.assertIn("first difference at position", report.failures[0]["message"])

    def test_aligned_split_passes(self):
        report = self._check(FakePath(aligned=True))
        self.assertTrue(report.ok, report.failures)
        self.assertEqual(report.checked["completions"], 2)

    def test_group_without_its_records_fails(self):
        report = render_gate.Report()
        render_gate.check_grpo(report, [(0, grpo_row("q", ["a", "b"]))], {0: [{"completion_id": "a"}]}, FakePath())
        self.assertEqual([f["kind"] for f in report.failures], ["missing_token_ids"])


class EndToEnd(unittest.TestCase):
    def test_run_from_files(self):
        path = FakePath(aligned=True)
        d = Path(tempfile.mkdtemp())
        recs, sft_rows, sft_man, grpo_rows, grpo_man = [], [], [], [], []
        for i in range(60):
            user, good, bad = f"write m{i}", f"module m{i}; endmodule", f"bad {i}"
            recs += [vllm_record(path.tok, f"g{i}", user, good), vllm_record(path.tok, f"b{i}", user, bad)]
            sft_rows.append(sft_row(user, good))
            sft_man.append({"row": i, "completion_id": f"g{i}", "origin": "base"})
            grpo_rows.append(grpo_row(user, [good, bad]))
            grpo_man.append({"row": i, "task_id": f"t{i}", "completion_ids": [f"g{i}", f"b{i}"]})
        files = {"c.jsonl": recs, "s.jsonl": sft_rows, "g.jsonl": grpo_rows}
        for name, rows in files.items():
            (d / name).write_text("".join(json.dumps(r) + "\n" for r in rows))
        (d / "s.json").write_text(json.dumps({"rows": sft_man}))
        (d / "g.json").write_text(json.dumps({"rows": grpo_man}))
        ap = render_gate.parser("t", "m", "r", "s.yaml", "g.yaml")
        base = ["--completions", str(d / "c.jsonl"), "--grpo-rows", str(d / "g.jsonl"), "--grpo-manifest",
                str(d / "g.json")]
        report = render_gate.run(ap.parse_args(base), path)
        self.assertTrue(report.ok, report.failures[:2])
        self.assertEqual(report.checked, {"sft_rows": 0, "sft_rows_by_text": 0, "sft_teacher_rows": 0,
                                          "sft_repaired_rows": 0, "sft_nebius_rows": 0,
                                      "sft_nebius_system_stripped": 0, "grpo_rows": 60,
                                          "completions": 120})
        self.assertIn("PASSED", render_gate.summary_lines(report)[-1])
        # SFT rows with a hand-made manifest (no rows_sha256, no sources) are not the builder's: refused.
        sft = base + ["--sft-rows", str(d / "s.jsonl"), "--sft-manifest", str(d / "s.json")]
        self.assertIn("rows_digest", {f["kind"] for f in render_gate.run(ap.parse_args(sft), path).failures})
        with self.assertRaises(SystemExit):  # no sampling option: every row is checked
            ap.parse_args(base + ["--limit", "50"])
        # records without token ids: the gate refuses to pass
        (d / "c.jsonl").write_text("".join(json.dumps({"completion_id": r["completion_id"]}) + "\n" for r in recs))
        report = render_gate.run(ap.parse_args(base), path)
        self.assertFalse(report.ok)
        self.assertEqual({f["kind"] for f in report.failures}, {"missing_token_ids"})
        self.assertIn("FAILED", render_gate.summary_lines(report)[2])

    def test_duplicate_completion_ids_are_refused(self):
        d = Path(tempfile.mkdtemp())
        (d / "c.jsonl").write_text(json.dumps({"completion_id": "base0"}) + "\n")
        (d / "s.jsonl").write_text(json.dumps(sft_row("a", "b")) + "\n")
        (d / "s.json").write_text(json.dumps({"rows": [{"row": 0, "completion_id": "base0", "origin": "base"}]}))
        ap = render_gate.parser("t", "m", "r", "s.yaml", "g.yaml")
        args = ["--sft-rows", str(d / "s.jsonl"), "--sft-manifest", str(d / "s.json")]
        with self.assertRaisesRegex(SystemExit, "appears twice"):
            render_gate.run(ap.parse_args(["--completions", str(d / "c.jsonl")] * 2 + args), after_marker())

    def built(self):
        """build_sft_rows.py as the recipe runs it (base + teacher files): (fake path, base file, teacher file,
        rows, manifest, CLI output)."""
        path = after_marker()
        hand = load_taskset("hand-train")
        pe, pc = "priority_encoder8", "popcount8"

        def with_ids(rec):
            user = task_messages(hand.get(rec["task"]))[0]["content"]
            return {**rec, **{k: v for k, v in vllm_record(path.tok, "x", user, rec["message"]["content"]).items()
                              if k != "completion_id"}}
        base = write_run([with_ids(record(pe, F[pe]["right"])), with_ids(record(pe, F[pe]["wrong"]))], n=2)
        teacher = write_teacher_run([teacher_record(pe, "<think>plan</think>\n" + F[pe]["right"].replace(
            "req != 8'd0", "|req")), teacher_record(pc, F[pc]["right"])])
        d = Path(tempfile.mkdtemp())
        out = subprocess.run([sys.executable, "build_sft_rows.py", "--completions", str(base), "--model-revision",
                              REVISION, "--teacher-completions", str(teacher), "--out", str(d / "s.jsonl"),
                              "--manifest", str(d / "s.json"), "--allow-partial", "--allow-under-one-step"], cwd=ROOT,
                             capture_output=True,
                             text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return path, base, teacher, d / "s.jsonl", d / "s.json", out

    def gate(self, path, rows, manifest, *completions):
        ap = render_gate.parser("t", "m", "r", "s.yaml", "g.yaml")
        args = [x for c in completions for x in ("--completions", str(c))]
        return render_gate.run(ap.parse_args(args + ["--sft-rows", str(rows), "--sft-manifest", str(manifest)]), path)

    def test_builder_cli_with_a_teacher_file_then_the_gate(self):
        """The gate on the builder's rows and manifest: base rows by their (fake) vLLM prompt ids, teacher rows by the
        served prompt, both answers by the round trip and against their scored source records."""
        path, base, teacher, rows, man, out = self.built()
        manifest = json.loads(man.read_text())
        self.assertEqual([r["origin"] for r in manifest["rows"]], ["teacher", "base", "teacher"])  # popcount8 first
        self.assertEqual(manifest["summary"]["generated_with"],
                         ["modal: nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16",
                          "openrouter: example-org/teacher-model"])
        self.assertIn("teacher example-org/teacher-model", out.stdout.splitlines()[-1])
        report = self.gate(path, rows, man, base, teacher)
        self.assertTrue(report.ok, report.failures)
        self.assertEqual((report.checked["sft_rows"], report.checked["sft_teacher_rows"]), (1, 2))

    def test_rows_that_differ_from_the_manifest_digest_are_refused(self):
        path, base, teacher, rows, man, _ = self.built()
        lines = rows.read_text().splitlines(keepends=True)
        rows.write_text("".join(lines[:-1]))
        self.assertIn("rows_digest", {f["kind"] for f in self.gate(path, rows, man, base, teacher).failures})

    def test_a_row_substituted_with_a_matching_digest_is_refused(self):
        # Both files rewritten consistently: the row now trains a design its source record never held.
        path, base, teacher, rows, man, _ = self.built()
        lines = [json.loads(x) for x in rows.read_text().splitlines()]
        lines[0]["prompt"][-1]["content"] = lines[0]["prompt"][-1]["content"][:-3] + "\n```"
        text = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines)
        rows.write_text(text)
        manifest = json.loads(man.read_text())
        manifest["summary"]["rows_sha256"] = hashlib.sha256(text.encode()).hexdigest()
        man.write_text(json.dumps(manifest))
        failures = self.gate(path, rows, man, base, teacher).failures
        self.assertEqual({f["kind"] for f in failures}, {"source"})

    def relabel(self, man, rows=True, sources=False):
        """The manifest with every base row (and, with sources=True, every base source entry) relabelled teacher."""
        manifest = json.loads(man.read_text())
        if rows:
            for m in manifest["rows"]:
                m["origin"] = "teacher" if m["origin"] == "base" else m["origin"]
        if sources:
            for s in manifest["summary"]["sources"]:
                if s["origin"] == "base":
                    s["origin"] = s["run"]["origin"] = "teacher"
        man.write_text(json.dumps(manifest))

    def test_a_base_row_relabelled_teacher_is_refused(self):
        # As a teacher row it would skip the check of its reasoning against the ids the model sampled.
        path, base, teacher, rows, man, _ = self.built()
        self.relabel(man)
        failures = self.gate(path, rows, man, base, teacher).failures
        self.assertIn("origin", {f["kind"] for f in failures}, failures)

    def test_a_base_source_relabelled_teacher_with_its_rows_is_refused(self):
        # The manifest rewritten consistently: the record's token ids and the file's settings still say base.
        path, base, teacher, rows, man, _ = self.built()
        self.relabel(man, sources=True)
        failures = self.gate(path, rows, man, base, teacher).failures
        self.assertIn("origin", {f["kind"] for f in failures}, failures)
        self.assertTrue(any("settings" in f["message"] for f in failures), failures)
        self.assertTrue(any("token ids" in f["message"] for f in failures), failures)

    def test_teacher_rows_need_their_records_and_files_must_be_the_sources(self):
        path, base, teacher, rows, man, _ = self.built()
        kinds = {f["kind"] for f in self.gate(path, rows, man, base).failures}
        self.assertIn("missing_record", kinds)
        other = Path(tempfile.mkdtemp()) / "other.jsonl"
        other.write_text(teacher.read_text() + "\n")
        kinds = {f["kind"] for f in self.gate(path, rows, man, base, other).failures}
        self.assertIn("source_file", kinds)

    def test_thinking_rows_from_the_builder_pass_the_thinking_gate_only(self):
        path = FakePath(marker="<|im_start|>assistant\n", thinking=True)
        hand = load_taskset("hand-train")
        pe, plan = "priority_encoder8", "check the top bit first\n"

        def sampled(rec):
            user = task_messages(hand.get(rec["task"]))[0]["content"]
            answer = "\n\n" + F[pe]["right"].rstrip()  # the template trims a turn's trailing whitespace
            rec = {**rec, "message": {"role": "assistant", "content": answer, "reasoning_content": plan}}
            rec["prompt_token_ids"] = path.tok.encode(render([{"role": "user", "content": user}],
                                                             add_generation_prompt=True, thinking=True))
            rec["completion_token_ids"] = path.tok.encode(f"{plan}</think>{answer}") + [EOS]
            rec["emitted_text"], rec["emitted_canonical"] = f"{plan}</think>{answer}", True
            return rec
        base = write_run([sampled(record(pe, ""))], n=1,
                         settings=settings_for("hand-train", 1, chat_template_kwargs={"enable_thinking": True}))
        d = Path(tempfile.mkdtemp())
        out = subprocess.run([sys.executable, "build_sft_rows.py", "--completions", str(base), "--model-revision",
                              REVISION, "--thinking", "on", "--out", str(d / "s.jsonl"), "--manifest", str(d / "s.json"),
                              "--allow-under-one-step"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(json.loads((d / "s.json").read_text())["summary"]["thinking"])
        report = self.gate(path, d / "s.jsonl", d / "s.json", base)
        self.assertTrue(report.ok, report.failures)
        off = FakePath(marker="<|im_start|>assistant\n")  # prompts rendered thinking off
        off.tok = path.tok
        report = self.gate(off, d / "s.jsonl", d / "s.json", base)
        self.assertIn("thinking", {f["kind"] for f in report.failures})

    def built_repaired(self, **record_edits):
        """build_sft_rows.py --thinking on --repair-failed on a run of the approved base model for popcount8: one
        passing answer and one that declared its output twice, its prose kept. (fake path, base file, rows,
        manifest)."""
        path = FakePath(marker="<|im_start|>assistant\n", thinking=True)
        hand = load_taskset("hand-train")
        pc, plan, model = "popcount8", "count the ones\n", train_intake.REPAIR_MODEL
        right = F[pc]["right"].rstrip()
        redeclared = right.replace("output reg [3:0] n);\n", "output [3:0] n);\n  reg [3:0] n;\n")

        def sampled(answer):
            rec = record(pc, "", source=f"model:{model}")
            user = task_messages(hand.get(pc))[0]["content"]
            answer = "\n\n" + answer
            rec = {**rec, "message": {"role": "assistant", "content": answer, "reasoning_content": plan}}
            rec["prompt_token_ids"] = path.tok.encode(render([{"role": "user", "content": user}],
                                                             add_generation_prompt=True, thinking=True))
            rec["completion_token_ids"] = path.tok.encode(f"{plan}</think>{answer}") + [EOS]
            rec["emitted_text"], rec["emitted_canonical"] = f"{plan}</think>{answer}", True
            return rec
        base = write_run([sampled(right), sampled(redeclared)], n=2,
                         settings=settings_for("hand-train", 2, model=model, model_revision=train_intake.REPAIR_REVISION,
                                               chat_template_kwargs={"enable_thinking": True}))
        d = Path(tempfile.mkdtemp())
        out = subprocess.run([sys.executable, "build_sft_rows.py", "--completions", str(base), "--model-revision",
                              train_intake.REPAIR_REVISION, "--thinking", "on", "--repair-failed", "--out",
                              str(d / "s.jsonl"), "--manifest", str(d / "s.json"), "--allow-under-one-step"],
                             cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return path, base, d / "s.jsonl", d / "s.json"

    def rewrite(self, rows_path, man_path, edit_rows=None, edit_manifest=None):
        """Both files rewritten consistently (the manifest keeps the rows' sha256)."""
        rows = [json.loads(x) for x in rows_path.read_text().splitlines()]
        manifest = json.loads(man_path.read_text())
        if edit_rows:
            edit_rows(rows, manifest)
        if edit_manifest:
            edit_manifest(manifest)
        text = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows)
        rows_path.write_text(text)
        manifest["summary"]["rows_sha256"] = hashlib.sha256(text.encode()).hexdigest()
        man_path.write_text(json.dumps(manifest))

    def test_repaired_rows_from_the_builder_pass_the_gate(self):
        path, base, rows, man = self.built_repaired()
        self.assertEqual([m["origin"] for m in json.loads(man.read_text())["rows"]], ["base", "repaired"])
        self.assertIn("Here is the module.", [json.loads(x) for x in rows.read_text().splitlines()][1]
                      ["prompt"][-1]["content"])  # the model's prose kept
        report = self.gate(path, rows, man, base)
        self.assertTrue(report.ok, report.failures)
        self.assertEqual((report.checked["sft_rows"], report.checked["sft_repaired_rows"]), (1, 1))
        self.assertNotIn("--no-rescore-repaired", render_gate.parser("t", "m", "r", "s", "g").format_help())

    def test_no_repaired_row_passes_without_a_fresh_simulator_verdict(self):
        path, base, rows, man = self.built_repaired()
        unscored = {"status": "unscored", "reason": "iverilog/vvp not found", "reward": None, "passed": None,
                    "total": 360, "design_sha256": None}
        with patch.object(render_gate.score, "score", lambda *a, **k: dict(unscored)):
            kinds = [f["kind"] for f in self.gate(path, rows, man, base).failures]
        self.assertEqual(kinds, ["repair"])

    def test_a_repaired_row_with_other_reasoning_design_or_prose_is_refused(self):
        def reasoning(rows, manifest):
            rows[1]["prompt"][-1]["content"] = rows[1]["prompt"][-1]["content"].replace("count the ones", "count")

        def design(rows, manifest):
            rows[1]["prompt"][-1]["content"] = rows[1]["prompt"][-1]["content"].replace("n = 0;", "n = 4'd0;")

        def prose(rows, manifest):
            rows[1]["prompt"][-1]["content"] = rows[1]["prompt"][-1]["content"].replace("Here is the module.\n\n", "")
        for edit in (reasoning, design, prose):
            with self.subTest(edit=edit.__name__):
                path, base, rows, man = self.built_repaired()
                self.rewrite(rows, man, edit)
                kinds = {f["kind"] for f in self.gate(path, rows, man, base).failures}
                self.assertEqual(kinds, {"repair", "reasoning"} if edit is reasoning else {"repair"})

    def test_a_repair_entry_that_does_not_hold_is_refused(self):
        def failed(manifest):
            manifest["repairs"][0]["outcome"] = "fails_after_repair"

        def other_fix(manifest):  # the recorded fix is not the one derived afresh from the record
            manifest["repairs"][0]["design_sha256_after"] = manifest["rows"][1]["design_sha256_after"] = "0" * 64

        def other_diff(manifest):
            manifest["repairs"][0]["diff"] += "+  // more\n"

        def no_entry(manifest):
            manifest["repairs"] = []
        for edit in (failed, other_fix, other_diff, no_entry):
            with self.subTest(edit=edit.__name__):
                path, base, rows, man = self.built_repaired()
                self.rewrite(rows, man, edit_manifest=edit)
                self.assertEqual({f["kind"] for f in self.gate(path, rows, man, base).failures}, {"repair"})

    def test_a_recorded_pass_or_diagnostic_is_not_trusted(self):
        # The manifest's diagnostic and verdict are evidence only: rewriting them changes nothing the gate derives,
        # and a fix the fresh diagnostic does not give is refused.
        def recorded(manifest):
            manifest["repairs"][0]["original_diagnostic"] = "dut.v:3: syntax error"
            manifest["repairs"][0]["verdict_after"] = {"reward": 1.0, "passed": 1, "total": 1}
        path, base, rows, man = self.built_repaired()
        self.rewrite(rows, man, edit_manifest=recorded)
        self.assertTrue(self.gate(path, rows, man, base).ok)
        real = render_gate.score.score

        def fresh_says_other(task, answer, full_log=False):
            v = real(task, answer, full_log)
            if v["status"] == "compile_fail":
                v["compile_log"] = v["reason"] = "dut.v:3: syntax error"
            return v
        with patch.object(render_gate.score, "score", fresh_says_other):
            self.assertEqual({f["kind"] for f in self.gate(path, rows, man, base).failures}, {"repair"})

    def test_repairs_bind_to_the_approved_model_and_the_item_checks(self):
        path, base, rows, man = self.built_repaired()
        manifest = json.loads(man.read_text())
        rec = [json.loads(x) for x in base.read_text().splitlines()][1]
        hand = load_taskset("hand-train")
        run = next(s["run"] for s in manifest["summary"]["sources"])
        row = [json.loads(x) for x in rows.read_text().splitlines()][1]

        def problem(record=rec, line=manifest["rows"][1], file=base, run=run):
            return render_gate.repaired_problem(record, hand.get(rec["task"]), hand, manifest["repairs"][0], line,
                                                row, run, True, file)
        self.assertIsNone(problem())
        self.assertIn("source", problem({**rec, "source": "fixture:x"}))
        self.assertIn("spec_sha256", problem({**rec, "spec_sha256": "0" * 64}))
        self.assertIn("task_dir", problem({**rec, "task_dir": "tasks/popcount9"}))
        self.assertIn("finish_reason", problem({**rec, "finish_reason": "length"}))
        self.assertIn("design sha256s", problem(line={**manifest["rows"][1], "design_sha256_before": "0" * 64}))
        # The revision is read from the source's own sidecar, never from the manifest's run.
        self.assertIsNone(problem(run={**run, "model_revision": "0" * 40}))
        sidecar = Path(str(base) + ".settings.json")
        settings = json.loads(sidecar.read_text())
        for edit in ({"model_revision": None}, {"model_revision": "0" * 40}, {"model": "other"}):
            with self.subTest(edit=edit):
                sidecar.write_text(json.dumps({**settings, **edit}))
                sha = render_gate.sha256_file(sidecar)
                self.assertIn("come only from", problem(run={**run, "settings_sha256": sha}))
                self.assertIn("settings_sha256", problem())  # and the manifest's sha256 no longer matches
        sidecar.unlink()
        self.assertIn("no settings sidecar", problem())

    def test_a_cut_source_turn_is_refused(self):
        path = FakePath(marker="<|im_start|>assistant\n", thinking=True)
        rec = {"completion_id": "c0", "emitted_text": "plan\n</think>\n\nmodule m; endmodule",
               "prompt_token_ids": [1], "completion_token_ids": path.tok.encode("plan\n</think>\n\nmodule m; endmodule")}
        report = render_gate.Report()
        render_gate.check_repaired_tokens(report, "r", sft_row("u", "<think>\nplan\n</think>\n\nmodule m; endmodule"),
                                          rec, (rec["prompt_token_ids"], rec["completion_token_ids"]), path, True)
        self.assertEqual([f["kind"] for f in report.failures], ["completion"])

    def test_origins_cannot_be_swapped_between_base_and_repaired(self):
        def swap(manifest):
            for m in manifest["rows"]:
                m["origin"] = {"base": "repaired", "repaired": "base"}[m["origin"]]
        path, base, rows, man = self.built_repaired()
        self.rewrite(rows, man, edit_manifest=swap)
        kinds = {f["kind"] for f in self.gate(path, rows, man, base).failures}
        self.assertTrue({"repair", "source"} <= kinds, kinds)

    def test_a_repaired_row_from_a_teacher_file_is_refused(self):
        path, base, teacher, rows, man, _ = self.built()
        manifest = json.loads(man.read_text())
        manifest["rows"][0]["origin"] = "repaired"  # a teacher row
        man.write_text(json.dumps(manifest))
        self.assertIn("origin", {f["kind"] for f in self.gate(path, rows, man, base, teacher).failures})

    def test_rows_of_a_set_that_is_not_training_data_are_refused(self):
        # Hashes all consistent, but the task set is the hand-held-out one.
        d = Path(tempfile.mkdtemp())
        (d / "s.jsonl").write_text("")
        held = load_taskset("hand-heldout")
        manifest = {"summary": {"rows_sha256": hashlib.sha256(b"").hexdigest(), "taskset": held.name,
                                "taskset_digest": held.digest, "sources": []}, "rows": []}
        report = render_gate.Report()
        render_gate.check_sources(report, manifest, d / "s.jsonl", [], {}, {})
        self.assertEqual([f["kind"] for f in report.failures], ["taskset"])

    def test_the_config_must_train_the_gated_rows_at_the_gated_revision(self):
        cwd = ROOT.parent.parent  # the Halo checkout root, where the plan runs every step
        config = render_gate.config_values(ROOT / "configs" / "sft-lightning-verilog-lora.yaml")
        rows = ROOT / "data" / "train" / "lightning_sft.jsonl"
        model, revision = "nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16", "a9904d24bcc1d289a1950fa9d2b978c47cf903b9"
        self.assertEqual(render_gate.config_problems(config, model, revision, rows, cwd), [])
        self.assertTrue(render_gate.config_problems(config, model, "0" * 40, rows, cwd))
        self.assertTrue(render_gate.config_problems(config, model, revision, rows.with_name("other.jsonl"), cwd))
        self.assertTrue(render_gate.config_problems({**config, "model_revision": None}, model, revision, rows, cwd))

    def test_a_packed_config_is_accepted_only_with_whole_row_packing(self):
        # Packing concatenates rows; each row's labels are the unpacked ones, which the gate checks row by row.
        v2 = render_gate.config_values(ROOT / "configs" / "sft-lightning-verilog-lora-v2.yaml")
        self.assertEqual((v2["packing"], v2["packing_strategy"]), ("true", "bfd"))
        self.assertEqual(render_gate.packing_problems(v2), [])
        self.assertEqual(render_gate.packing_problems(
            render_gate.config_values(ROOT / "configs" / "sft-lightning-verilog-lora.yaml")), [])  # unpacked
        for bad in ({"packing_strategy": "bfd_split"}, {"packing_strategy": "wrapped"}, {"packing_strategy": None},
                    {"padding_free": "true"}):
            with self.subTest(bad=bad):
                cfg = {k: v for k, v in {**v2, **bad}.items() if v is not None}
                self.assertTrue(render_gate.packing_problems(cfg))
        text = (ROOT / "check_render_tokens.py").read_text()
        self.assertIn("render_gate.packing_problems(", text)
        self.assertNotIn("the SFT config packs rows", text)

    def test_config_scalars_read_the_real_sft_config(self):
        cfg = render_gate.config_values(ROOT / "configs" / "sft-lightning-verilog-lora.yaml")
        self.assertEqual(cfg["assistant_message_template"], "<|im_start|>assistant\n<think></think>")
        self.assertEqual((cfg["packing"], cfg["max_length"], cfg["pad_token"]), ("false", "17920", "<unk>"))
        grpo = render_gate.config_values(ROOT / "configs" / "offline-grpo-lightning-verilog-real-lora.yaml")
        self.assertEqual((grpo["max_prompt_length"], grpo["max_completion_length"]), ("1024", "16384"))

    def test_gate_script_imports_halo_at_top_level_only(self):
        text = (ROOT / "check_render_tokens.py").read_text()
        self.assertNotRegex(text, r"\n[ \t]+(import|from) \S+")
        self.assertIn("from halo.data.pipeline.prompt_completion import render_prompt_completions", text)


def thinking_rows(path, tasks, answers, *, nebius=False, d=None, repair=False, system=None, sampled_system="same"):
    """Records for ``answers`` [(task, reasoning, answer)] sampled thinking on through the fake ``path`` (vLLM
    "base" records of the approved model, or a base-nebius accepted.jsonl), then build_sft_rows' main in-process.
    ``system``: a base-nebius run sampled with that system prompt (context distillation), built with
    --sampling-system-file; ``sampled_system`` the system text the record's prompt ids were actually rendered with
    ("same" = ``system``). Returns (completions file, rows, manifest)."""
    actual = system if sampled_system == "same" else sampled_system
    taskset = load_taskset(tasks)
    recs = []
    for k, (task, plan, answer) in enumerate(answers):
        user = task_messages(taskset.get(task))[0]["content"]
        turns = ([{"role": "system", "content": actual}] if actual else []) + [{"role": "user", "content": user}]
        prompt = path.tok.encode(render(turns, add_generation_prompt=True, thinking=True))
        ids = path.tok.encode(f"{plan}</think>{answer}") + [EOS]
        t = taskset.get(task)
        if nebius:
            rec = nebius_record(task, plan, answer, prompt, ids, k, task_dir=t.rel_dir, spec_sha256=t.spec_sha256)
        else:
            rec = {**record(task, answer, source=f"model:{train_intake.REPAIR_MODEL}", cid=f"{task}/v/s{k}"),
                   "task_dir": t.rel_dir, "spec_sha256": t.spec_sha256}
            rec["message"]["reasoning_content"] = plan
            rec.update(prompt_token_ids=prompt, completion_token_ids=ids, emitted_text=f"{plan}</think>{answer}",
                       emitted_canonical=True)
        recs.append(rec)
    if nebius:
        settings = None if system is None else nebius_settings_for(
            tasks, len(recs), system_prompt=system, system_prompt_sha256=train_intake.system_prompt_sha256(system),
            system_prompt_use=train_intake.SYSTEM_PROMPT_USE)
        completions = write_nebius_run(recs, tasks=tasks, n=len(recs), settings=settings)
    else:
        completions = write_run(recs, tasks=tasks, n=len(recs), settings=settings_for(
            tasks, len(recs), model=train_intake.REPAIR_MODEL, model_revision=train_intake.REPAIR_REVISION,
            chat_template_kwargs={"enable_thinking": True}))
    d = d or Path(tempfile.mkdtemp())
    argv = ["build_sft_rows.py", "--completions", str(completions), "--model-revision", train_intake.REPAIR_REVISION,
            "--tasks", tasks, "--thinking", "on", "--per-prompt-cap", "0", "--out", str(d / "s.jsonl"),
            "--manifest", str(d / "s.json"), "--allow-under-one-step", *(["--repair-failed"] if repair else [])]
    if system is not None:
        (d / "lesson.txt").write_bytes(system.encode())
        argv += ["--sampling-system-file", str(d / "lesson.txt")]
    # The fake tokenizer's end of turn stands for <|im_end|> (11 in Lightning's).
    with patch.object(sys, "argv", argv), patch.object(train_intake, "NEBIUS_IM_END", EOS), \
            patch("builtins.print"):
        build_sft_rows.main()
    return completions, d / "s.jsonl", d / "s.json"


PC_RIGHT = F["popcount8"]["right"].rstrip()
PC_REDECLARED = PC_RIGHT.replace("output reg [3:0] n);\n", "output [3:0] n);\n  reg [3:0] n;\n")


LESSON = "Declare each port once.\n"


class ContextDistillRows(unittest.TestCase):
    """base-nebius rows sampled with a system prompt the rows never carry: the record's prompt ids must be the render
    with that system turn, the row is checked against the render without it, and the system text is the one its
    file's settings (pinned by the manifest) and the manifest's run both record."""

    def gate(self, path, rows, manifest, *completions):
        return EndToEnd.gate(self, path, rows, manifest, *completions)

    def build(self, **kw):
        path = FakePath(marker="<|im_start|>assistant\n", thinking=True)
        return (path, *thinking_rows(path, "hand-train", [("popcount8", "count\n", "\n\n" + PC_RIGHT)], nebius=True,
                                     system=LESSON, **kw))

    def test_a_lesson_row_passes_against_the_stripped_render(self):
        path, nebius, rows, man = self.build()
        row = json.loads(rows.read_text().splitlines()[0])
        self.assertEqual([m["role"] for m in row["prompt"]], ["user", "assistant"])
        report = self.gate(path, rows, man, nebius)
        self.assertTrue(report.ok, report.failures)
        self.assertEqual((report.checked["sft_nebius_rows"], report.checked["sft_nebius_system_stripped"]), (1, 1))

    def test_ids_sampled_without_the_recorded_lesson_fail(self):
        for sampled in (None, "Another lesson.\n"):
            with self.subTest(sampled=sampled):
                path, nebius, rows, man = self.build(sampled_system=sampled)
                self.assertIn("prompt", [f["kind"] for f in self.gate(path, rows, man, nebius).failures])

    def test_a_changed_settings_file_or_manifest_fails(self):
        path, nebius, rows, man = self.build()
        sidecar = Path(str(nebius) + ".settings.json")
        original = sidecar.read_text()
        settings = json.loads(original)
        settings.update(system_prompt="Other.\n", system_prompt_sha256=train_intake.system_prompt_sha256("Other.\n"))
        sidecar.write_text(json.dumps(settings))
        self.assertIn("origin", [f["kind"] for f in self.gate(path, rows, man, nebius).failures])
        sidecar.write_text(original)
        m = json.loads(man.read_text())
        run = m["summary"]["sources"][0]["run"]
        for key in ("sampling_system_prompt", "sampling_system_prompt_sha256"):
            with self.subTest(dropped=key):
                tampered = man.with_name(f"tampered-{key}.json")
                tampered.write_text(json.dumps({**m, "summary": {**m["summary"], "sources": [
                    {**m["summary"]["sources"][0], "run": {k: v for k, v in run.items() if k != key}}]}}))
                self.assertIn("origin", [f["kind"] for f in self.gate(path, rows, tampered, nebius).failures])


class NebiusRows(unittest.TestCase):
    """base-nebius rows: checked by their sampled ids exactly like base rows, and their prompt ids must be the prompt
    vLLM serves (rendered by the gate); a base-nebius file's declaration-habit failures give repaired rows under the
    same gate as a vLLM file's, plus the Nebius exact-turn and served-prompt checks."""

    def gate(self, path, rows, manifest, *completions):
        return EndToEnd.gate(self, path, rows, manifest, *completions)

    def test_nebius_rows_pass_by_ids_and_need_the_served_prompt(self):
        path = FakePath(marker="<|im_start|>assistant\n", thinking=True)
        nebius, rows, man = thinking_rows(path, "hand-train", [("popcount8", "count\n", "\n\n" + PC_RIGHT)],
                                          nebius=True)
        self.assertEqual([m["origin"] for m in json.loads(man.read_text())["rows"]], ["base-nebius"])
        report = self.gate(path, rows, man, nebius)
        self.assertTrue(report.ok, report.failures)
        self.assertEqual((report.checked["sft_rows"], report.checked["sft_nebius_rows"]), (1, 1))
        other = FakePath(marker="<|im_start|>assistant\n", thinking=True)
        other.tok = path.tok
        other.generation_prompt_ids = lambda messages: path.generation_prompt_ids(messages) + [0]
        self.assertEqual([f["kind"] for f in self.gate(other, rows, man, nebius).failures], ["prompt"])

    def test_a_nebius_answer_gives_a_repaired_row_under_the_same_gate(self):
        path = FakePath(marker="<|im_start|>assistant\n", thinking=True)
        nebius, rows, man = thinking_rows(path, "hand-train", [("popcount8", "count\n", "\n\n" + PC_REDECLARED),
                                                               ("popcount8", "count\n", "\n\n" + PC_RIGHT)],
                                          nebius=True, repair=True)
        manifest = json.loads(man.read_text())
        self.assertEqual(sorted(m["origin"] for m in manifest["rows"]), ["base-nebius", "repaired"])
        report = self.gate(path, rows, man, nebius)
        self.assertTrue(report.ok, report.failures)
        self.assertEqual((report.checked["sft_repaired_rows"], report.checked["sft_nebius_rows"]), (1, 1))
        other = FakePath(marker="<|im_start|>assistant\n", thinking=True)  # vLLM would serve another prompt
        other.tok = path.tok
        other.generation_prompt_ids = lambda messages: path.generation_prompt_ids(messages) + [0]
        self.assertEqual({f["kind"] for f in self.gate(other, rows, man, nebius).failures}, {"prompt"})
        self.assertEqual(len(self.gate(other, rows, man, nebius).failures), 2)

    def test_a_nebius_repair_from_a_non_exact_record_fails(self):
        path = FakePath(marker="<|im_start|>assistant\n", thinking=True)
        nebius, rows, man = thinking_rows(path, "hand-train", [("popcount8", "count\n", "\n\n" + PC_REDECLARED)],
                                          nebius=True, repair=True)
        self.assertEqual([m["origin"] for m in json.loads(man.read_text())["rows"]], ["repaired"])
        recs = [json.loads(l) for l in nebius.read_text().splitlines()]
        for over in ({"served_model": "other"}, {"provider": "other"}, {"rebuild": {"status": "no_ids"}}):
            with self.subTest(over=over):
                bad = nebius.with_name("bad.jsonl")
                bad.write_text("".join(json.dumps({**r, **over}) + "\n" for r in recs))
                shutil.copy(str(nebius) + ".settings.json", str(bad) + ".settings.json")
                m = json.loads(man.read_text())
                m["summary"]["sources"][0]["run"]["completions_sha256"] = render_gate.sha256_file(bad)
                tampered = man.with_name("tampered.json")
                tampered.write_text(json.dumps(m))
                self.assertIn("repair", {f["kind"] for f in self.gate(path, rows, tampered, bad).failures})


class MergedParts(unittest.TestCase):
    """merge_sft_parts.py: one rows file and one manifest from parts built per task set; the gate checks each part
    against its own task set, sources and isolation report."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.pool = Path(cls.tmp.name) / "train-seed1"
        subprocess.run([sys.executable, "generate.py", "--split", "train", "--seed", "1", "--n", "2", "--workers", "2",
                        "--out", str(cls.pool)], cwd=ROOT, check=True, capture_output=True)

    REAL_HELD_ROSTER = staticmethod(isolation.held_roster_problem)  # the checker itself, kept before setUp stubs it

    def setUp(self):
        held = patch.object(render_gate.isolation, "held_roster_problem", lambda report: None)
        held.start()
        self.addCleanup(held.stop)

    def test_a_pool_registry_must_hold_the_main_held_sets_and_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            main = json.loads(isolation.REGISTRY.read_text())
            for edit, bad in ((lambda r: None, False), (lambda r: r["active"].pop("val"), True),
                              (lambda r: r["historical"].update(manifests=[]), True)):
                reg = json.loads(json.dumps(main))
                edit(reg)
                rp, rep = Path(tmp) / "reg.json", Path(tmp) / "rep.json"
                rp.write_text(json.dumps(reg))
                rep.write_text(json.dumps({"registry": str(rp)}))
                with self.subTest(bad=bad):
                    self.assertEqual(self.REAL_HELD_ROSTER(rep) is not None, bad)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def parts(self):
        path = FakePath(marker="<|im_start|>assistant\n", thinking=True)
        hand = thinking_rows(path, "hand-train", [("popcount8", "count\n", "\n\n" + PC_RIGHT)])
        pool_set = load_taskset(str(self.pool))
        pool = thinking_rows(path, str(self.pool), [(t.id, "plan\n", "\n\n```verilog\n" + (t.dir / "ref.v").read_text()
                                                      .strip() + "\n```") for t in pool_set.tasks], nebius=True)
        d = Path(tempfile.mkdtemp())
        reports = [d / "isolation-report.json", d / "isolation-report-pool.json"]
        for r in reports:
            r.write_text("{}")
        out = subprocess.run([sys.executable, "merge_sft_parts.py", "--part", str(hand[1]), str(hand[2]),
                              str(reports[0]), "--part", str(pool[1]), str(pool[2]), str(reports[1]), "--out",
                              str(d / "m.jsonl"), "--manifest", str(d / "m.json")], cwd=ROOT, capture_output=True,
                             text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return path, hand, pool, d / "m.jsonl", d / "m.json", reports, pool_set

    def gate(self, path, rows, man, *completions):
        return EndToEnd.gate(self, path, rows, man, *completions)

    def test_each_part_is_checked_against_its_own_task_set_sources_and_report(self):
        path, hand, pool, rows, man, reports, pool_set = self.parts()
        merged = json.loads(man.read_text())
        self.assertEqual([(p["taskset"], p["rows_from"], p["rows_to"]) for p in merged["summary"]["parts"]],
                         [("hand-train", 0, 1), (pool_set.name, 1, 1 + len(pool_set.tasks))])
        self.assertEqual(rows.read_bytes(), hand[1].read_bytes() + pool[1].read_bytes())
        calls = []
        with patch.object(render_gate.isolation, "verify_report", lambda r, t: calls.append((r, t.name))):
            report = self.gate(path, rows, man, hand[0], pool[0])
        self.assertTrue(report.ok, report.failures)
        self.assertEqual(calls, [(str(reports[0].resolve()), "hand-train"), (str(reports[1].resolve()), pool_set.name)])
        self.assertEqual(report.checked["sft_rows"], 1 + len(pool_set.tasks))

        def refuse(r, t):
            if t.name == pool_set.name:
                raise render_gate.isolation.IsolationError("the pool's report does not cover it")
        with patch.object(render_gate.isolation, "verify_report", refuse):
            failures = self.gate(path, rows, man, hand[0], pool[0]).failures
        self.assertEqual([(f["kind"], f["where"]) for f in failures], [("isolation", pool_set.name)])

    def test_a_merge_that_does_not_tile_or_match_its_parts_is_refused(self):
        path, hand, pool, rows, man, reports, _ = self.parts()
        ok = lambda r, t: None  # noqa: E731
        merged = json.loads(man.read_text())
        merged["summary"]["parts"][1]["rows_from"] += 1
        man.write_text(json.dumps(merged))
        with patch.object(render_gate.isolation, "verify_report", ok):
            self.assertEqual([f["kind"] for f in self.gate(path, rows, man, hand[0], pool[0]).failures], ["parts"])
        # A row of one part swapped for another text, the merged sha256 rewritten: the part's own sha256 refuses it.
        path, hand, pool, rows, man, reports, _ = self.parts()
        lines = rows.read_text().splitlines(keepends=True)
        lines[0] = lines[0].replace("count", "tally")
        rows.write_text("".join(lines))
        merged = json.loads(man.read_text())
        merged["summary"]["rows_sha256"] = hashlib.sha256(rows.read_bytes()).hexdigest()
        man.write_text(json.dumps(merged))
        with patch.object(render_gate.isolation, "verify_report", ok):
            kinds = {f["kind"] for f in self.gate(path, rows, man, hand[0], pool[0]).failures}
            self.assertTrue(kinds & {"rows_digest", "parts"}, kinds)  # the slice no longer matches its part
        # The embedded part manifest edited (its rows relabelled) with the advertised hashes left: refused.
        path, hand, pool, rows, man, reports, _ = self.parts()
        merged = json.loads(man.read_text())
        merged["parts"][0]["rows"][0]["origin"] = "teacher"
        man.write_text(json.dumps(merged))
        with patch.object(render_gate.isolation, "verify_report", ok):
            self.assertIn("parts", {f["kind"] for f in self.gate(path, rows, man, hand[0], pool[0]).failures})
        # Two parts naming one question: the merge refuses it (the cap and the unsolved rule hold within a part).
        manifest = json.loads(Path(pool[2]).read_text())
        manifest["rows"][0]["task"] = json.loads(Path(hand[2]).read_text())["rows"][0]["task"]
        shared = Path(pool[2]).with_name("shared.json")
        shared.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(SystemExit, "must not share a question|rows_sha256"):
            merge_sft_parts.merge([(hand[1], hand[2], reports[0]), (pool[1], shared, reports[1])])
        with self.assertRaisesRegex(SystemExit, "each set is one part"):
            merge_sft_parts.merge([(hand[1], hand[2], reports[0]), (hand[1], hand[2], reports[0])])
        with self.assertRaisesRegex(SystemExit, "already a merged manifest"):
            merge_sft_parts.merge([(rows, man, reports[0])])


class PaidFileReading(unittest.TestCase):
    def test_completions_are_streamed_and_only_the_checked_records_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.jsonl"
            path.write_text("".join(json.dumps({"completion_id": f"c{i}", "completion_token_ids": [i]}) + "\n"
                                    for i in range(5)))
            real = Path.read_text

            def refuse(p, *args, **kwargs):
                if p == path:
                    raise AssertionError("the completions file is read whole")
                return real(p, *args, **kwargs)

            with patch.object(Path, "read_text", refuse):
                kept, _ = render_gate.records_by_id([path], {"c1", "c3"})
            self.assertEqual(sorted(kept), ["c1", "c3"])
            path.write_text(path.read_text() + json.dumps({"completion_id": "c0"}) + "\n")
            with self.assertRaisesRegex(SystemExit, "appears twice"):
                render_gate.records_by_id([path], set())


_CANONICAL = patch.object(train_intake, "nebius_ids_canonical", lambda record: record["emitted_canonical"] is True)


def setUpModule():
    # The fixtures' sampled ids are made up: their canonicality is the record's flag here.
    # NebiusCanonical (test_train_arms) runs the real check on the pinned tokenizer.
    _CANONICAL.start()


def tearDownModule():
    _CANONICAL.stop()



class PartIsolationPath(unittest.TestCase):
    """A part's isolation report is recorded relative to the gate's folder (merge_sft_parts run there); the training
    container runs the gate from the Halo root, so the path must resolve the same from any working directory."""

    def run_from(self, cwd, report_path):
        report, before = render_gate.Report(), os.getcwd()
        os.chdir(cwd)
        try:
            render_gate.check_part_isolation(report, "items/train-seed1", report_path)
        finally:
            os.chdir(before)
        return report.failures

    def test_a_relative_report_resolves_against_the_gate_folder_from_any_directory(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            self.assertEqual(self.run_from(elsewhere, "data/isolation-report.json"), [])
            self.assertEqual(self.run_from(ROOT.parent.parent, "data/isolation-report.json"), [])
            failures = self.run_from(elsewhere, "data/no-such-report.json")
        self.assertEqual([(f["kind"], f["where"]) for f in failures], [("isolation", "items/train-seed1")])
        self.assertIn("data/no-such-report.json", failures[0]["message"])

    def test_an_absolute_report_is_read_as_given_and_a_missing_one_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            self.assertEqual(self.run_from(elsewhere, str(ROOT / "data" / "isolation-report.json")), [])
            failures = self.run_from(elsewhere, None)
        self.assertEqual([(f["kind"], f["where"]) for f in failures], [("isolation", "items/train-seed1")])


if __name__ == "__main__":
    unittest.main()
