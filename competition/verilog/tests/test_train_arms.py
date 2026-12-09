#!/usr/bin/env python3
"""The two training arms built from one sampled completions file: pass-only GRPO groups (and the partial-credit
ablation), SFT rows from distinct passing designs, the shared intake's refusals, calibration counts, sizing and the
training configs' text. Fixture answers come from fixtures/make_fixture.py (hand-written, never model outputs)."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build_offline_grpo  # noqa: E402
import build_sft_rows  # noqa: E402
import score  # noqa: E402
import train_intake  # noqa: E402
from eval.answers import request_seed  # noqa: E402
from fixtures.make_fixture import F  # noqa: E402
from prompts import task_messages  # noqa: E402
from run_records import (MODEL, REVISION, RUN_SEED, TEACHER, nebius_record, nebius_settings_for,  # noqa: E402
                         record, settings_for, teacher_record, teacher_settings_for, write_nebius_run, write_run,
                         write_teacher_run)
from tasksets import display_path  # noqa: E402
from tasksets import TaskSet, load_taskset  # noqa: E402

PE = "priority_encoder8"
DROPPED_LATER = {"dropped_module_outside_scored_design", "dropped_multiple_modules"}  # either rule drops a later module
RIGHT = F[PE]["right"]
# The same design as RIGHT after comment and whitespace normalisation, written differently.
RIGHT_RESPACED = RIGHT.replace("Here is the module.", "Sure.").replace("assign valid", "// valid\n  assign   valid")
# Different designs that also pass.
RIGHT_B = RIGHT.replace("req != 8'd0", "|req")
RIGHT_C = RIGHT.replace("req != 8'd0", "req > 8'd0")


def fenced(answer: str) -> str:
    """The row a passing answer becomes: exactly the design the simulator scored, as one verilog fence."""
    design, _ = score.extract_design(answer, PE)
    return f"```verilog\n{design}```"


def grpo(lines, require_pass=True, n=8, **kw):
    return build_offline_grpo.build(write_run(lines, n=n), False, require_pass=require_pass,
                                    model_revision=REVISION, **kw)


def sft(lines, n=8, **kw):
    return build_sft_rows.build(write_run(lines, n=n), False, model_revision=REVISION, **kw)


class PassOnlyGroups(unittest.TestCase):
    SC = "sat_counter4"
    LINES = [record(SC, F[SC]["partial"]), record(SC, F[SC]["wrong"]),                      # no pass
             record("popcount8", F["popcount8"]["right"]), record("popcount8", F["popcount8"]["broken"])]

    def test_default_keeps_only_groups_with_a_full_pass(self):
        rows, _, _, _, intake = grpo(self.LINES)
        self.assertEqual([r["task_id"] for r in rows], ["popcount8"])
        # the manifest maps each row's completions back to their records (check_render_tokens.py reads it)
        self.assertEqual(intake.group_completion_ids["popcount8"], ["popcount8/test/s0", "popcount8/test/s1"])

    def test_partial_credit_ablation_keeps_both(self):
        rows, *_ = grpo(self.LINES, require_pass=False)
        self.assertEqual(sorted(r["task_id"] for r in rows), ["popcount8", self.SC])

    def test_counts(self):
        rows, manifest, skipped, groups, intake = grpo(self.LINES)
        s = build_offline_grpo.summarise(rows, manifest, skipped, groups, intake)
        self.assertEqual((s["groups"], s["groups_with_full_pass"], s["rows_written"]), (2, 1, 1))
        # popcount8: a compile failure beside a pass is ONE accuracy among designs that ran; sat_counter4's
        # partial and wrong designs both ran and differ, so it counts.
        self.assertEqual(s["groups_distinct_accuracies"], 1)
        self.assertEqual(s["groups_functional_mixed"], 2)
        # 16 prompts x 8 requested, 4 received.
        self.assertEqual((s["slots"]["prompts"], s["slots"]["requested_slots"], s["slots"]["missing"]),
                         (16, 128, 124))
        self.assertIn(f"{self.SC}#2", s["slots"]["missing_slots"])
        self.assertEqual((s["run"]["run_seed"], s["run"]["model"], s["run"]["model_revision"]),
                         (RUN_SEED, MODEL, REVISION))
        self.assertIn("prompts 16 x completions 8 = 128 slots requested", build_offline_grpo.headline(s))

    def test_full_pass_counted_outside_groups(self):
        rows, manifest, skipped, groups, intake = grpo([record("popcount8", F["popcount8"]["right"])])
        s = build_offline_grpo.summarise(rows, manifest, skipped, groups, intake)
        self.assertEqual((s["groups"], s["completions_full_pass"], s["tasks_skipped_under_2"]), (0, 1, ["popcount8"]))


class SftRows(unittest.TestCase):
    def test_distinct_designs_weighted_by_pass_rate(self):
        # priority_encoder8: 8 slots, 4 passes (rate 0.5 -> up to 3 rows), designs RIGHT twice (once respaced), B, C.
        pe = [record(PE, t) for t in (RIGHT, RIGHT_RESPACED, RIGHT_B, RIGHT_C)] + \
             [record(PE, F[PE]["wrong"]) for _ in range(4)]
        # popcount8: 8 slots, 1 pass (rate 0.125 -> up to 4 rows, one distinct design exists -> 1 row).
        pc = [record("popcount8", F["popcount8"]["right"])] + [record("popcount8", "no") for _ in range(7)]
        # sat_add_u8: 2 slots, both pass with one design (rate 1.0, a group GRPO drops as tied).
        sa = [record("sat_add_u8", F["sat_add_u8"]["right"]) for _ in range(2)]
        rows, picked, per_prompt, (intake,) = sft(pe + pc + sa)
        by_task = {p["task"]: p for p in per_prompt}
        self.assertEqual((by_task[PE]["base_passes"], by_task[PE]["distinct_passing_designs"], by_task[PE]["kept"]),
                         (4, 3, 3))
        self.assertEqual((by_task["popcount8"]["kept"], by_task["sat_add_u8"]["kept"]), (1, 1))
        self.assertEqual(len(rows), 5)
        contents = [r["prompt"][1]["content"] for r in rows if r["prompt"][0] == task_messages(intake.taskset.get(PE))[0]]
        self.assertEqual(contents, [fenced(a) for a in (RIGHT, RIGHT_B, RIGHT_C)])  # the respaced copy dropped
        g_rows, *_ = grpo(sa)
        self.assertEqual(g_rows, [])

    def test_row_format(self):
        c = record(PE, RIGHT)
        c["message"]["refusal_note"] = "x"  # an extra key the sampler could pass through
        rows, *_ = sft([c])
        (row,) = rows
        self.assertEqual(list(row), ["prompt"])
        self.assertEqual(row["prompt"][:1], task_messages(load_taskset("hand-train").get(PE)))
        self.assertEqual(row["prompt"][1], {"role": "assistant", "content": fenced(RIGHT)})

    def test_keep_for_rate(self):
        self.assertEqual([build_sft_rows.keep_for(r) for r in (0.0625, 0.25, 0.3, 0.5, 0.51, 1.0)], [4, 4, 3, 3, 2, 2])

    def test_family_cap(self):
        lines = [record(PE, t) for t in (RIGHT, RIGHT_B, RIGHT_C)] + [record("popcount8", F["popcount8"]["right"]),
                                                                      record("sat_add_u8", F["sat_add_u8"]["right"])]
        rows, picked, _, _ = sft(lines, max_family_share=0.34)
        fams = [train_intake.load_taskset("hand-train").get(x["task"]).family for x in picked]
        self.assertEqual(sorted(fams), ["adder", "encoder", "popcount"])
        self.assertEqual([x["rank"] for x in picked if x["task"] == PE], [0])  # later ranks dropped first
        with self.assertRaisesRegex(SystemExit, "needs at least 3 families"):
            sft(lines[:3], max_family_share=0.34)


class TeacherShare(unittest.TestCase):
    def test_teacher_rows_capped_at_their_share_base_rows_untouched(self):
        base = [{"origin": "base", "rank": 0, "task": f"b{i}"} for i in range(9)]
        teacher = [{"origin": "teacher", "rank": r, "task": t} for t, r in (("t2", 1), ("t1", 0), ("t3", 0), ("t1", 1))]
        picked = base[:4] + teacher + base[4:]
        kept, dropped = build_sft_rows.cap_teacher_share(picked, 0.25)
        self.assertEqual(dropped, 1)  # 9 base rows allow 3 teacher rows (3 of 12 = 25%)
        self.assertEqual([x for x in kept if x["origin"] == "base"], base)
        self.assertEqual([(x["task"], x["rank"]) for x in kept if x["origin"] == "teacher"],
                         [("t1", 0), ("t3", 0), ("t1", 1)])  # rank 0 first, then task id; original order kept
        self.assertEqual(build_sft_rows.cap_teacher_share(picked, None), (picked, 0))
        self.assertEqual(build_sft_rows.cap_teacher_share(picked, 0.5)[1], 0)
        for bad in (0, 1, 1.5):
            with self.subTest(bad=bad), self.assertRaises(SystemExit):
                build_sft_rows.cap_teacher_share(picked, bad)


class RowContent(unittest.TestCase):
    """A row's assistant turn is exactly the design the simulator passed, as one fenced block; only answers that end
    a turn on their own (finish_reason stop) with an explicit endmodule become rows."""

    def test_prose_outside_the_design_is_not_trained(self):
        answer = RIGHT + "\nThis works because the highest set bit wins.\n"
        rows, *_ = sft([record(PE, answer)])
        self.assertEqual(rows[0]["prompt"][1]["content"], fenced(RIGHT))
        self.assertNotIn("Here is", rows[0]["prompt"][1]["content"])
        self.assertNotIn("because", rows[0]["prompt"][1]["content"])

    def test_teacher_rows_are_the_fenced_design_too(self):
        t = write_teacher_run([teacher_record(PE, "<think>plan</think>\n" + RIGHT + "\nDone.")])
        rows, *_ = build_sft_rows.build(None, False, teacher_paths=[t])
        self.assertEqual(rows[0]["prompt"][1]["content"], fenced(RIGHT))

    def test_a_passing_design_without_an_explicit_endmodule_is_not_a_row(self):
        # The module closes through a macro: it compiles and passes, but no endmodule ends it.
        body = fenced(RIGHT)[len("```verilog\n"):-len("```")].replace("endmodule", "`CLOSE")
        answer = "```verilog\n`define CLOSE endmodule\n" + body + "```\n"
        rows, picked, _, (intake,) = sft([record(PE, answer)])
        self.assertEqual(rows, [])
        self.assertEqual(intake.scored[0]["reward"], 1.0, "the design itself passes the simulator")
        self.assertFalse(intake.scored[0]["endmodule"])

    def test_a_later_unfenced_module_makes_the_answer_not_a_row(self):
        # The fenced module passes, but the answer ends with an unfenced correction the scorer never ran.
        correction = score.extract_design(F[PE]["wrong"], PE)[0]
        answer = RIGHT + "\nWait, that is wrong. Corrected:\n\n" + correction
        rows, _, _, (intake,) = sft([record(PE, answer)])
        self.assertEqual(rows, [])
        self.assertIn(intake.manifest[0]["status"], DROPPED_LATER)
        self.assertEqual(len(intake.manifest), 1)
        self.assertIsNone(train_intake.record_answer(record(PE, answer), "base", PE))
        t = write_teacher_run([teacher_record(PE, answer, reasoning_content="plan\n")])
        for thinking in (False, True):
            with self.subTest(thinking=thinking):
                rows, _, _, (intake,) = build_sft_rows.build(None, False, teacher_paths=[t], thinking=thinking)
                self.assertEqual(rows, [])
                self.assertIn(intake.manifest[0]["status"], DROPPED_LATER)
                self.assertEqual(len(intake.manifest), 1)

    def test_a_later_module_hidden_behind_a_comment_is_still_the_final_module(self):
        correction = score.extract_design(F[PE]["wrong"], PE)[0].replace(
            "module priority_encoder8", "module /* corrected */ priority_encoder8")
        for later in (correction, f"```verilog\n{correction}```\n"):
            with self.subTest(fenced=later.startswith("```")):
                rows, _, _, (intake,) = sft([record(PE, RIGHT + "\nCorrected:\n\n" + later)])
                self.assertEqual(rows, [])
                self.assertIn(intake.manifest[0]["status"], DROPPED_LATER)
                self.assertEqual(len(intake.manifest), 1)

    def test_any_endmodule_after_the_scored_design_drops_the_answer(self):
        # Raw text, no lexer: an escaped attribute (* \rev//2 = 1 *) hides a correction from the comment blanker,
        # but the correction still ends with endmodule after the fence the scorer reads.
        correction = score.extract_design(F[PE]["wrong"], PE)[0].replace(
            "module priority_encoder8", "(* \\rev//2 = 1 *) module priority_encoder8")
        for later in (correction, "We close it with endmodule as usual.\n"):
            with self.subTest(later=later[:12]):
                rows, _, _, (intake,) = sft([record(PE, RIGHT + "\n" + later)])
                self.assertEqual(rows, [])
                self.assertEqual([m["status"] for m in intake.manifest], ["dropped_module_outside_scored_design"])
                self.assertIsNone(train_intake.record_answer(record(PE, RIGHT + "\n" + later), "base", PE))
        t = write_teacher_run([teacher_record(PE, RIGHT + "\n" + correction, reasoning_content="plan\n")])
        rows, _, _, (intake,) = build_sft_rows.build(None, False, teacher_paths=[t], thinking=True)
        self.assertEqual([m["status"] for m in intake.manifest], ["dropped_module_outside_scored_design"])

    def test_every_endmodule_must_lie_in_the_scored_design(self):
        # Astra's case: an earlier one-line module behind an escaped attribute, then the fenced design the scorer
        # reads. The row would train both, the verdict is about one.
        earlier = "(* \\rev//2 = 1 *) module priority_encoder8(input [7:0] req, output [2:0] idx, output valid); endmodule\n"
        rows, _, _, (intake,) = sft([record(PE, earlier + RIGHT)])
        self.assertEqual(rows, [])
        self.assertEqual([m["status"] for m in intake.manifest], ["dropped_module_outside_scored_design"])
        self.assertIsNone(train_intake.record_answer(record(PE, earlier + RIGHT), "base", PE))
        # Inside the scored design, comments included, everything was simulated: these pass.
        design = score.extract_design(RIGHT, PE)[0]
        helper = "module helper8(input a, output y);\n  assign y = a;\nendmodule\n"
        for inside in (design + "// endmodule\n", helper + design):
            with self.subTest(inside=inside[:16]):
                answer = f"Here it is.\n\n```verilog\n{inside}```\nDone.\n"
                self.assertIsNone(train_intake.module_outside_scored_design_problem(answer, PE))
                self.assertIsNone(train_intake.module_count_problem(answer, PE))
                rows, *_ = sft([record(PE, answer)])
                self.assertEqual(len(rows), 1)

    def test_code_outside_the_scored_design_drops_the_answer(self):
        # Astra's case: a second fence whose token-pasting macros expand to a module, no literal endmodule in it.
        macro = ("```verilog\n`define E(x) end``x\n`define M(x) mod``x\n"
                 "`M(ule) priority_encoder8(input [7:0] req, output [2:0] idx, output valid); `E(module)\n```\n")
        cases = {"macro fence": RIGHT + "\n" + macro,
                 "two fences": RIGHT + "\nA test:\n```\niverilog -o t t.v\n```\n",
                 "define outside": "`define WIDTH 8\n" + RIGHT,
                 "directive in prose": RIGHT + "\nAdd `timescale 1ns/1ps if you simulate it.\n",
                 "bare package": RIGHT + "\npackage pkg; localparam int W = 8; endpackage\n",
                 "package in a tilde fence": RIGHT + "\n~~~systemverilog\npackage pkg; endpackage\n~~~\n",
                 "a statement in prose": "First: assign valid = 1;\n\n" + RIGHT}
        for name, answer in cases.items():
            with self.subTest(name):
                rows, _, _, (intake,) = sft([record(PE, answer)])
                self.assertEqual(rows, [])
                self.assertEqual([m["status"] for m in intake.manifest], ["dropped_extra_code_outside_scored_design"])
                self.assertIsNone(train_intake.record_answer(record(PE, answer), "base", PE))
        prose = "Here it is: the top bit wins, so idx is its index.\n\n" + RIGHT + "\nDone (valid is high when any bit is).\n"
        self.assertIsNone(train_intake.extra_code_problem(prose, PE))  # prose without ";" stays
        inside = "Here it is.\n\n```verilog\n`define W 8\n" + score.extract_design(RIGHT, PE)[0] + "```\nDone.\n"
        self.assertIsNone(train_intake.extra_code_problem(inside, PE))  # a directive inside the design is simulated

    def test_no_reference_design_is_dropped(self):
        refs = list((ROOT / "items").rglob("ref.v")) + list((ROOT / "tasks").rglob("ref.v"))
        self.assertGreaterEqual(len(refs), 1137)
        for f in refs:
            module = json.loads((f.parent / "meta.json").read_text())["module"]
            answer = f"Here it is.\n\n```verilog\n{f.read_text()}```\nDone.\n"
            self.assertIsNone(train_intake.module_outside_scored_design_problem(answer, module) or
                              train_intake.module_count_problem(answer, module) or
                              train_intake.extra_code_problem(answer, module), f)

    def test_an_answer_needs_exactly_one_module_and_one_endmodule(self):
        # Strict: a second declaration of the task's module (whatever the spelling, an escaped identifier included),
        # or endmodule keywords that do not match the declarations, outside comments and strings: not a row.
        correction = score.extract_design(F[PE]["wrong"], PE)[0].replace("module priority_encoder8",
                                                                         "module \\priority_encoder8 ")
        for later in (correction, "Then endmodule closes it.\n", "module m2;\n"):  # m2 without its endmodule
            with self.subTest(later=later[:20]):
                rows, _, _, (intake,) = sft([record(PE, RIGHT + "\n" + later)])
                self.assertEqual(rows, [])
                self.assertIn(intake.manifest[0]["status"], DROPPED_LATER)
                self.assertEqual(len(intake.manifest), 1)
        kept = RIGHT + '\nThe module above gives the top bit priority.\n'
        rows, *_ = sft([record(PE, kept)])
        self.assertEqual(rows[0]["prompt"][1]["content"], fenced(RIGHT))
        # The name rule on its own (inside one fence, where the raw rule does not look):
        design = score.extract_design(RIGHT, PE)[0]
        for twice in (design + design.replace("module priority_encoder8", "module \\priority_encoder8 "),
                      design + "endmodule\n", design + "module m2(input a);\n"):
            self.assertEqual(train_intake.module_count_problem(f"```verilog\n{twice}```", PE), "multiple_modules")
        self.assertIsNone(train_intake.module_count_problem(f"```verilog\n{design}// module x(); endmodule\n```", PE))
        helper = RIGHT.replace("module priority_encoder8", "module helper8(input a); endmodule\nmodule priority_encoder8")
        self.assertIsNone(train_intake.module_count_problem(helper, PE))  # a helper module with its own name

    def test_base_answers_need_finish_reason_stop(self):
        lines = [record(PE, RIGHT) for _ in range(4)]
        lines[1]["finish_reason"] = "content_filter"
        del lines[2]["finish_reason"]
        lines[3]["finish_reason"] = "length"
        intake = train_intake.load(write_run(lines, n=8), False, model_revision=REVISION)
        self.assertEqual([m["status"] for m in intake.manifest][:4],
                         [intake.manifest[0]["status"], "dropped_finish_reason", "dropped_finish_reason",
                          "dropped_truncated"])
        self.assertEqual(len(intake.scored), 1)


def emitted(rec):
    """The text a fake record's model emitted, as annotate_emitted.py writes it: the reasoning field, </think> and the
    content, or the content where it holds the </think> itself."""
    msg = rec["message"]
    field = next((msg[k] for k in ("reasoning_content", "reasoning") if isinstance(msg.get(k), str)), None)
    return msg["content"] if field is None else f"{field}</think>{msg['content']}"


def thinking_run(lines, n=8):
    """A thinking-on base run; a record without completion token ids gets 100 (the trace length the builder reads),
    and one without emitted_text gets the text its fields give, canonical."""
    lines = [{"completion_token_ids": list(range(100)), "emitted_text": emitted(x), "emitted_canonical": True, **x}
             for x in lines]
    return write_run(lines, n=n, settings=settings_for("hand-train", n, chat_template_kwargs={"enable_thinking": True}))


def with_reasoning(rec, reasoning, field="reasoning_content"):
    rec = json.loads(json.dumps(rec))
    rec["message"][field] = reasoning
    return rec


class ThinkingRows(unittest.TestCase):
    """--thinking on: the reasoning is kept, before the passing design, as the model emits it after the served
    prefill "<think>\n"; only finished answers whose final module passes become rows."""

    PLAN = "Scan from the top bit down.\nThe first set bit wins.\n"

    def test_base_rows_keep_the_reasoning_before_the_answer(self):
        answer = "\n\n" + RIGHT.rstrip()
        rows, picked, _, (intake,) = build_sft_rows.build(
            thinking_run([with_reasoning(record(PE, answer), self.PLAN)]), False, model_revision=REVISION,
            thinking=True)
        self.assertEqual(rows[0]["prompt"][1]["content"], f"<think>\n{self.PLAN}</think>{answer}")
        self.assertEqual(intake.run["thinking"], True)

    def test_reasoning_in_think_tags_is_read_too(self):
        rec = record(PE, f"{self.PLAN}</think>\n\n{RIGHT.rstrip()}")  # the prefill opened the block, the model closed it
        rows, *_ = build_sft_rows.build(thinking_run([rec]), False, model_revision=REVISION, thinking=True)
        self.assertEqual(rows[0]["prompt"][1]["content"], f"<think>\n{self.PLAN}</think>\n\n{RIGHT.rstrip()}")

    def test_an_answer_without_reasoning_or_a_failing_module_is_not_a_row(self):
        lines = [record(PE, RIGHT), with_reasoning(record(PE, F[PE]["wrong"]), self.PLAN)]
        rows, _, _, (intake,) = build_sft_rows.build(thinking_run(lines), False, model_revision=REVISION,
                                                     thinking=True)
        self.assertEqual(rows, [])
        self.assertIn("dropped_no_reasoning", [m["status"] for m in intake.manifest])

    def test_the_mode_must_match_the_run(self):
        with self.assertRaisesRegex(SystemExit, "chat_template_kwargs"):
            build_sft_rows.build(thinking_run([record(PE, RIGHT)]), False, model_revision=REVISION)
        with self.assertRaisesRegex(SystemExit, "chat_template_kwargs"):
            build_sft_rows.build(write_run([record(PE, RIGHT)]), False, model_revision=REVISION, thinking=True)

    def test_teacher_reasoning_is_kept_from_a_field_or_tags(self):
        t = write_teacher_run([teacher_record(PE, RIGHT, reasoning_content=self.PLAN),
                               teacher_record("popcount8", f"<think>{self.PLAN}</think>\n" + F["popcount8"]["right"]),
                               teacher_record("sat_add_u8", F["sat_add_u8"]["right"])])
        rows, picked, _, (intake,) = build_sft_rows.build(None, False, teacher_paths=[t], thinking=True)
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertTrue(row["prompt"][1]["content"].startswith(f"<think>\n{self.PLAN}</think>"))
        self.assertIn("dropped_no_reasoning", [m["status"] for m in intake.manifest])

    def test_a_teacher_answer_cut_at_length_with_null_content_is_dropped_not_fatal(self):
        cut = teacher_record("popcount8", "x", reasoning_content=self.PLAN)
        cut = {**cut, "finish_reason": "length", "message": {**cut["message"], "content": None}}
        t = write_teacher_run([teacher_record(PE, RIGHT, reasoning_content=self.PLAN), cut])
        rows, _, _, (intake,) = build_sft_rows.build(None, False, teacher_paths=[t], thinking=True)
        self.assertEqual(len(rows), 1)
        self.assertIn("dropped_truncated", [m["status"] for m in intake.manifest])
        stop = {**cut, "finish_reason": "stop"}  # null content is still refused on an answer that claims to be whole
        with self.assertRaisesRegex(SystemExit, "string content"):
            build_sft_rows.build(None, False, teacher_paths=[write_teacher_run([stop])], thinking=True)

    def test_two_reasoning_fields_that_disagree_are_refused(self):
        t = write_teacher_run([teacher_record(PE, RIGHT, reasoning_content=self.PLAN, reasoning="other plan\n")])
        with self.assertRaisesRegex(SystemExit, "disagree"):
            build_sft_rows.build(None, False, teacher_paths=[t], thinking=True)
        base = thinking_run([with_reasoning(with_reasoning(record(PE, "\n\n" + RIGHT), self.PLAN), "x\n",
                                            "reasoning")])
        with self.assertRaisesRegex(SystemExit, "disagree"):
            build_sft_rows.build(base, False, model_revision=REVISION, thinking=True)
        same = write_teacher_run([teacher_record(PE, RIGHT, reasoning_content=self.PLAN, reasoning=self.PLAN)])
        rows, *_ = build_sft_rows.build(None, False, teacher_paths=[same], thinking=True)
        self.assertEqual(rows[0]["prompt"][1]["content"], f"<think>\n{self.PLAN}</think>{fenced(RIGHT)}")

    def with_trace(self, rec, tokens):
        rec = with_reasoning(rec, self.PLAN)
        rec["completion_token_ids"] = list(range(tokens))
        return rec

    def test_traces_over_the_cap_are_dropped_and_shorter_traces_preferred(self):
        lines = [self.with_trace(record(PE, "\n\n" + RIGHT.rstrip()), 3000),
                 self.with_trace(record(PE, "\n\n" + RIGHT_B.rstrip()), 900),
                 self.with_trace(record(PE, "\n\n" + RIGHT_C.rstrip()), 40000)]  # over 32,768: dropped
        t = write_teacher_run([teacher_record("popcount8", F["popcount8"]["right"], reasoning_content=self.PLAN)])
        rows, picked, per_prompt, intakes = build_sft_rows.build(
            thinking_run(lines, n=3), False, model_revision=REVISION, teacher_paths=[t], thinking=True)
        base_rows = [x for x in picked if x["origin"] == "base"]
        self.assertEqual([x["trace_tokens"] for x in base_rows], [900, 3000])  # shortest first
        summary = build_sft_rows.summarise(rows, picked, per_prompt, intakes)
        trace = summary["trace_tokens"]
        self.assertEqual(trace["max_trace_tokens"], 32768)
        self.assertIn("shortest first across all sources", trace["rule"])
        self.assertIn("keeps its shortest one first", trace["rule"])
        self.assertEqual(trace["dropped_over_max"], {"base": {"encoder": 1}})
        kept = trace["kept"]
        self.assertEqual(kept["all"]["count"], len(rows))
        self.assertEqual(kept["per_origin"]["base"], {"count": 2, "p10": 900, "p50": 900, "p90": 3000, "max": 3000,
                                                      "over_8192": 0, "over_16384": 0})
        self.assertEqual(set(kept["per_origin"]), {"base", "teacher"})
        self.assertEqual(kept["per_family"]["encoder"]["count"], len([x for x in picked if x["task"] == PE]))
        with self.assertRaisesRegex(SystemExit, "max-trace-tokens"):
            build_sft_rows.build(thinking_run(lines, n=3), False, model_revision=REVISION, thinking=True,
                                 max_trace_tokens=0)

    def test_the_shortest_traces_of_a_prompt_are_kept_across_sources(self):
        base = thinking_run([self.with_trace(record(PE, "\n\n" + RIGHT.rstrip()), 30000)], n=1)
        t = write_teacher_run([teacher_record(PE, RIGHT_B, reasoning_content=self.PLAN),
                               teacher_record(PE, RIGHT_C, reasoning_content=self.PLAN)])
        lines = [json.loads(x) for x in t.read_text().splitlines()]
        for x, used in zip(lines, (12, 16)):
            x["usage"]["completion_tokens"] = used
        t.write_text("".join(json.dumps(x) + "\n" for x in lines))
        rows, picked, *_ = build_sft_rows.build(base, False, model_revision=REVISION, teacher_paths=[t],
                                                thinking=True)
        # The base trace keeps its reserved slot; the other slot goes to the shortest trace overall.
        self.assertEqual(sorted(x["trace_tokens"] for x in picked), [12, 30000])

    def test_one_slot_per_prompt_is_kept_for_the_shortest_base_trace(self):
        # Base traces run long (32k dev median about 10k tokens): shortest-first alone would drop them all.
        base = thinking_run([self.with_trace(record(PE, "\n\n" + RIGHT.rstrip()), 20000),
                             self.with_trace(record(PE, "\n\n" + RIGHT_B.rstrip()), 10000)], n=2)
        t = write_teacher_run([teacher_record(PE, RIGHT_C, reasoning_content=self.PLAN),
                               teacher_record(PE, RIGHT.replace("req != 8'd0", "req != 0"), reasoning_content=self.PLAN)])
        lines = [json.loads(x) for x in t.read_text().splitlines()]
        for x, used in zip(lines, (12, 16)):
            x["usage"]["completion_tokens"] = used
        t.write_text("".join(json.dumps(x) + "\n" for x in lines))
        rows, picked, *_ = build_sft_rows.build(base, False, model_revision=REVISION, teacher_paths=[t],
                                                thinking=True)
        self.assertEqual([(x["origin"], x["trace_tokens"]) for x in picked], [("base", 10000), ("teacher", 12)])
        rows, picked, *_ = build_sft_rows.build(None, False, teacher_paths=[t], thinking=True)
        self.assertEqual([x["trace_tokens"] for x in picked], [12, 16])  # no base: shortest first as before

    def test_rejection_sampling_rows_keep_every_passing_base_trace_in_file_order(self):
        # SFT v3: every passing trace of the base model, duplicates of a design included, in sampled order, no cap.
        lines = [self.with_trace(record(PE, "\n\n" + d.rstrip()), n)
                 for d, n in ((RIGHT, 900), (RIGHT, 300), (RIGHT_B, 600), (RIGHT_C, 100), (RIGHT, 50))]
        lines.append(self.with_trace(record(PE, "\n\n" + F[PE]["wrong"].rstrip()), 10))  # not a pass
        rows, picked, per_prompt, intakes = build_sft_rows.build(
            thinking_run(lines, n=6), False, model_revision=REVISION, thinking=True, per_prompt_cap=0,
            shortest_first=False, dedupe_designs=False)
        self.assertEqual([x["trace_tokens"] for x in picked], [900, 300, 600, 100, 50])
        summary = build_sft_rows.summarise(rows, picked, per_prompt, intakes)
        self.assertEqual(summary["selection"], {"per_prompt_cap": 0, "shortest_first": False, "dedupe_designs": False})
        rows, picked, *_ = build_sft_rows.build(thinking_run(lines, n=6), False, model_revision=REVISION, thinking=True)
        self.assertEqual(len(picked), 2)  # the default: distinct designs, rate cap (5 of 6 pass: 2), shortest first

    def test_teacher_rows_can_be_limited_to_families(self):
        # SFT v4: the base model's traces for every family, a teacher's only for the families named.
        base = thinking_run([self.with_trace(record(PE, "\n\n" + RIGHT.rstrip()), 500)], n=1)
        t = write_teacher_run([teacher_record(PE, RIGHT_B, reasoning_content=self.PLAN),
                               teacher_record("popcount8", F["popcount8"]["right"], reasoning_content=self.PLAN)])
        options = dict(per_prompt_cap=0, shortest_first=False, dedupe_designs=False)
        rows, picked, per_prompt, intakes = build_sft_rows.build(
            base, False, model_revision=REVISION, teacher_paths=[t], thinking=True, teacher_families={"popcount"},
            **options)
        self.assertEqual(sorted((x["origin"], x["task"]) for x in picked), [("base", PE), ("teacher", "popcount8")])
        summary = build_sft_rows.summarise(rows, picked, per_prompt, intakes)
        self.assertEqual(summary["selection"]["teacher_families"], ["popcount"])
        rows, picked, *_ = build_sft_rows.build(base, False, model_revision=REVISION, teacher_paths=[t], thinking=True,
                                                **options)
        self.assertEqual(len(picked), 3)  # unset: a teacher's rows for every family
        with self.assertRaisesRegex(SystemExit, "name no family"):
            build_sft_rows.build(base, False, model_revision=REVISION, teacher_paths=[t], thinking=True,
                                 teacher_families={"popcont"}, **options)

    def test_a_base_row_is_the_answer_as_emitted(self):
        # Thinking on, a base row is the model's own turn (reasoning, </think>, the answer as it came), so the gate
        # can compare every sampled id; an answer ending in whitespace (which the template trims) is not a row.
        answer = "\n\nHere it is.\n" + RIGHT.rstrip()
        rows, *_ = build_sft_rows.build(thinking_run([with_reasoning(record(PE, answer), self.PLAN)]), False,
                                        model_revision=REVISION, thinking=True)
        self.assertEqual(rows[0]["prompt"][1]["content"], f"<think>\n{self.PLAN}</think>{answer}")
        rows, _, _, (intake,) = build_sft_rows.build(
            thinking_run([with_reasoning(record(PE, answer + "\n"), self.PLAN)]), False, model_revision=REVISION,
            thinking=True)
        self.assertEqual(rows, [])
        self.assertEqual([m["status"] for m in intake.manifest], ["dropped_answer_ends_with_whitespace"])

    def test_the_trace_length_rule_is_thinking_on_only(self):
        rows, picked, per_prompt, intakes = sft([record(PE, RIGHT)])
        self.assertIsNone(build_sft_rows.summarise(rows, picked, per_prompt, intakes)["trace_tokens"])

    def test_reasoning_that_opens_with_a_newline_is_not_a_row(self):
        # Lightning's pre-tokenizer (\s*[\r\n]+) joins the served prefill's "\n" and a leading "\n" into one "\n\n"
        # token on re-tokenizing, so the row could not train the ids the model emitted after the prefill.
        base = thinking_run([with_reasoning(record(PE, "\n\n" + RIGHT), "\n" + self.PLAN)])
        t = write_teacher_run([teacher_record(PE, f"<think>\n\n{self.PLAN}</think>\n" + RIGHT)])
        rows, _, _, intakes = build_sft_rows.build(base, False, model_revision=REVISION, teacher_paths=[t],
                                                   thinking=True)
        self.assertEqual(rows, [])
        for intake in intakes:
            self.assertEqual([m["status"] for m in intake.manifest], ["dropped_reasoning_opens_with_newline"])
        rec = with_reasoning(record(PE, "\n\n" + RIGHT), "\n" + self.PLAN)
        self.assertIsNone(train_intake.record_answer(rec, "base", PE, thinking=True))
        rows, *_ = build_sft_rows.build(thinking_run([with_reasoning(record(PE, "\n\n" + RIGHT.rstrip()), "  " + self.PLAN)]),
                                        False, model_revision=REVISION, thinking=True)
        self.assertEqual(len(rows), 1)  # leading spaces keep the boundary

    def test_a_base_row_is_built_from_the_emitted_text(self):
        # vLLM's reasoning parser dropped the "\n" the model emitted before </think>; the row keeps it.
        rec = with_reasoning(record(PE, RIGHT.rstrip()), self.PLAN.rstrip())
        rec["emitted_text"], rec["emitted_canonical"] = f"{self.PLAN}</think>{RIGHT.rstrip()}", True
        rows, *_ = build_sft_rows.build(thinking_run([rec]), False, model_revision=REVISION, thinking=True)
        self.assertEqual(rows[0]["prompt"][1]["content"], f"<think>\n{self.PLAN}</think>{RIGHT.rstrip()}")
        self.assertEqual(train_intake.record_answer(rec, "base", PE, thinking=True), rows[0]["prompt"][1]["content"])

    def test_non_canonical_base_ids_are_kept_and_checked_by_text_and_unannotated_runs_refused(self):
        # The owner's rule: a sampled tokenization that is not the text's canonical one trains as the canonical
        # encoding of the model's own text; the manifest says which check each row gets.
        rec = with_reasoning(record(PE, RIGHT.rstrip()), self.PLAN)
        rec["emitted_canonical"] = False
        canonical = with_reasoning(record(PE, RIGHT_B.rstrip()), self.PLAN)
        path, man = Path(tempfile.mkdtemp()) / "rows.jsonl", Path(tempfile.mkdtemp()) / "man.json"
        out = run_builder("--completions", str(thinking_run([rec, canonical])), "--model-revision", REVISION,
                          "--thinking", "on", "--out", str(path), "--manifest", str(man), "--allow-under-one-step")
        self.assertEqual(out.returncode, 0, out.stderr)
        manifest = json.loads(man.read_text())
        self.assertEqual(sorted(r["token_check"] for r in manifest["rows"]), ["ids", "text"])
        self.assertEqual(manifest["summary"]["base_token_checks"], {"ids": 1, "text": 1})
        bare = write_run([{**with_reasoning(record(PE, RIGHT.rstrip()), self.PLAN), "completion_token_ids": [1]}],
                         settings=settings_for("hand-train", 8, chat_template_kwargs={"enable_thinking": True}))
        with self.assertRaisesRegex(SystemExit, "annotate_emitted.py"):
            build_sft_rows.build(bare, False, model_revision=REVISION, thinking=True)
        other = with_reasoning(record(PE, RIGHT.rstrip()), self.PLAN)
        other["emitted_text"] = f"another plan</think>{RIGHT.rstrip()}"
        with self.assertRaisesRegex(SystemExit, "emitted_text"):
            build_sft_rows.build(thinking_run([other]), False, model_revision=REVISION, thinking=True)

    def test_off_mode_still_strips_and_records_off(self):
        t = write_teacher_run([teacher_record(PE, RIGHT, reasoning_content=self.PLAN)])
        rows, _, _, (intake,) = build_sft_rows.build(None, False, teacher_paths=[t])
        self.assertEqual(rows[0]["prompt"][1]["content"], fenced(RIGHT))
        self.assertEqual(intake.run["thinking"], False)


PC = "popcount8"
PC_RIGHT = F[PC]["right"].rstrip()
# The base model's habit, on a design that is otherwise right: the output declared twice, or assigned as a net.
PC_REDECLARED = PC_RIGHT.replace("output reg [3:0] n);\n", "output [3:0] n);\n  reg [3:0] n;\n")
PC_NET = PC_RIGHT.replace("output reg [3:0] n", "output [3:0] n")
PC_REDECLARED_WRONG = PC_REDECLARED.replace("n = n + x[i]", "n = n | x[i]")  # the fix compiles, the logic fails
LIGHTNING = train_intake.REPAIR_MODEL


def lightning_record(answer, reasoning=None, tokens=100):
    """A record of the approved base model (the only one repairs come from), thinking on when ``reasoning``."""
    rec = record(PC, answer, source=f"model:{LIGHTNING}")
    if reasoning is not None:
        rec = with_reasoning(rec, reasoning)
        rec.update(completion_token_ids=list(range(tokens)), emitted_text=emitted(rec), emitted_canonical=True)
    return rec


def lightning_run(lines, thinking=True, model=LIGHTNING, revision=train_intake.REPAIR_REVISION):
    """A run whose settings sidecar states the model and its revision (repairs read them there)."""
    over = {"model_revision": revision} if revision else {}
    return write_run(lines, n=len(lines), settings=settings_for("hand-train", len(lines), model=model, **over,
                                                                chat_template_kwargs={"enable_thinking": thinking}))


class RepairRows(unittest.TestCase):
    """--repair-failed: an answer of the approved base model that failed to compile only through the output
    declaration habit becomes a row of origin "repaired": the model's own turn byte for byte except the fixed
    declaration lines, re-scored and kept on a full pass, outside the per-prompt cap."""

    PLAN = "Count the ones.\n"

    def run_of(self, *answers_and_tokens):
        return lightning_run([lightning_record("\n\n" + a, self.PLAN, t) for a, t in answers_and_tokens])

    def build(self, run, **kw):
        return build_sft_rows.build(run, False, model_revision=train_intake.REPAIR_REVISION, thinking=True, **kw)

    def test_failing_answers_with_the_habit_become_repaired_rows_outside_the_cap(self):
        run = self.run_of((PC_RIGHT, 500), (PC_RIGHT.replace("n = 0;", "n = 4'd0;"), 400), (PC_REDECLARED, 900),
                          (PC_NET, 300), (F[PC]["broken"].rstrip(), 100))
        rows, picked, per_prompt, intakes = self.build(run, per_prompt_cap=2, repair_failed=True)
        self.assertEqual([(x["origin"], x["trace_tokens"]) for x in picked],  # cap 2, then repairs shortest first
                         [("base", 400), ("base", 500), ("repaired", 300), ("repaired", 900)])
        for row in rows[2:]:  # the model's own turn, its prose and fence kept, only the declaration fixed
            self.assertEqual(row["prompt"][1]["content"], f"<think>\n{self.PLAN}</think>\n\n{PC_RIGHT}")
        entries = {e["completion_id"]: e for e in intakes[0].repairs}
        self.assertEqual(sorted((e["kind"], e["outcome"]) for e in entries.values()),
                         [("l_value", "repaired"), ("redeclared", "repaired")])
        e = next(e for e in entries.values() if e["kind"] == "redeclared")
        self.assertEqual((e["original_status"], e["redeclared"], e["outputs_made_reg"]), ("compile_fail", ["n"], ["n"]))
        self.assertIn("already been declared", e["original_diagnostic"])
        self.assertEqual(e["verdict_after"]["reward"], 1.0)
        self.assertEqual(e["design_sha256_after"], train_intake.text_sha(score.extract_design(PC_RIGHT, PC)[0]))
        self.assertIn("-  reg [3:0] n;", e["diff"])
        self.assertEqual(per_prompt[0]["repaired_kept"], 2)
        summary = build_sft_rows.summarise(rows, picked, per_prompt, intakes)
        self.assertEqual(summary["rows_per_origin"], {"base": 2, "repaired": 2})
        self.assertEqual(summary["repairs"]["outcomes"], {"repaired": 2})
        self.assertEqual(summary["repairs"]["rows_repeating_a_kept_design"], 2)
        self.assertEqual(summary["selection"]["repair_failed"], True)
        self.assertIn("repaired", summary["trace_tokens"]["measured_as"])
        rows, picked, per_prompt, intakes = self.build(run, per_prompt_cap=2)
        self.assertEqual([x["origin"] for x in picked], ["base", "base"])  # off by default
        summary = build_sft_rows.summarise(rows, picked, per_prompt, intakes)  # and no new key when off
        self.assertNotIn("repairs", summary)
        self.assertNotIn("repair_failed", summary["selection"])
        self.assertEqual(set(summary["trace_tokens"]["measured_as"]), {"base", "teacher"})

    def test_the_fence_language_prose_and_a_bare_module_are_kept(self):
        sv = "Sure, here:\n\n```systemverilog" + PC_NET.split("```verilog", 1)[1] + "\nThat counts the bits."
        bare = "module" + PC_NET.split("module", 2)[2].split("```")[0].rstrip()
        bare = "Here it is:\n" + "module" + bare[len("module"):]
        for answer in (sv, bare):
            with self.subTest(answer=answer[:20]):
                rows, picked, *_ = self.build(self.run_of((answer, 100)), repair_failed=True)
                self.assertEqual([x["origin"] for x in picked], ["repaired"])
                self.assertEqual(rows[0]["prompt"][1]["content"],
                                 f"<think>\n{self.PLAN}</think>\n\n" + answer.replace("output [3:0] n",
                                                                                     "output reg [3:0] n"))

    def test_a_repair_that_still_fails_or_runs_too_long_is_not_a_row(self):
        run = self.run_of((PC_REDECLARED_WRONG, 100), (PC_NET, 40000))
        rows, picked, _, (intake,) = self.build(run, repair_failed=True)
        self.assertEqual(rows, [])
        self.assertEqual(sorted(e["outcome"] for e in intake.repairs),
                         ["dropped_over_max_trace_tokens", "fails_after_repair"])

    def test_a_fix_that_changes_more_than_the_declaration_is_refused(self):
        real = train_intake.decl_repair.repair
        with patch.object(train_intake.decl_repair, "repair",
                          lambda *a, **k: real(*a, **k).replace("n = 0;", "n = 4'd0;")):
            rows, _, _, (intake,) = self.build(self.run_of((PC_REDECLARED, 100)), repair_failed=True)
        self.assertEqual(rows, [])
        self.assertEqual([e["outcome"] for e in intake.repairs], ["not_declaration_only"])

    def test_a_repaired_row_must_pass_the_row_guards(self):
        real = train_intake.extra_code_problem
        calls = []

        def second_call_fails(answer, module):  # the original answer passes; the repaired one is refused
            calls.append(answer)
            return "extra_code_outside_scored_design" if len(calls) > 1 else real(answer, module)
        with patch.object(train_intake, "extra_code_problem", second_call_fails):
            rows, _, _, (intake,) = self.build(self.run_of((PC_NET, 100)), repair_failed=True)
        self.assertEqual(rows, [])
        self.assertEqual([e["outcome"] for e in intake.repairs], ["dropped_extra_code_outside_scored_design"])

    def test_only_answers_failing_with_these_errors_alone_are_repaired(self):
        diagnostic = "dut.v:2: error: 'n' has already been declared in this scope.\n"
        fixed, problem, _ = train_intake.repaired_answer(PC_REDECLARED, PC, diagnostic)
        self.assertEqual((fixed, problem), (PC_RIGHT, None))
        fixed, problem, facts = train_intake.repaired_answer(PC_REDECLARED, PC, diagnostic + "dut.v:9: syntax error\n")
        self.assertEqual((fixed, problem, facts["other_errors"]), (None, "other_compile_errors",
                                                                   ["dut.v:9: syntax error"]))

    def test_an_error_past_the_display_cut_still_refuses_the_repair(self):
        # 60 invalid l-values fill the 2,000 characters score.py shows; the undeclared variable after them is another
        # error, which only the whole diagnostic holds.
        body = "".join(f"    n = x[{i % 8}];\n" for i in range(60)) + "    zzz = 1;\n"
        answer = PC_NET.replace("    n = 0;\n", body)
        verdict = score.score(PC, answer, full_log=True)
        self.assertEqual(verdict["reason"], verdict["compile_log"][:2000])
        self.assertIn("zzz", verdict["compile_log"])
        self.assertNotIn("zzz", verdict["reason"])
        self.assertNotIn("compile_log", score.score(PC, answer))  # other callers see no change
        rows, _, _, (intake,) = self.build(self.run_of((answer, 100)), repair_failed=True)
        self.assertEqual(rows, [])
        self.assertEqual([e["outcome"] for e in intake.repairs], ["other_compile_errors"])
        self.assertIn("zzz", intake.repairs[0]["original_diagnostic"])  # recorded whole
        self.assertIn("Could not find variable", intake.repairs[0]["other_errors"][0])

    def test_a_cut_compiler_log_makes_the_answer_ineligible(self):
        real = score._run

        def overflowing(cmd, *args, **kwargs):  # the reader stopped at MAX_OUTPUT_BYTES on the compile
            result, attempts = real(cmd, *args, **kwargs)
            if result is not None and "-o" in cmd and result.returncode != 0:
                result.overflow = True
            return result, attempts
        with patch.object(score, "_run", overflowing):
            verdict = score.score(PC, PC_REDECLARED, full_log=True)
            self.assertEqual(verdict["status"], "compile_fail")
            self.assertNotIn("compile_log", verdict)  # a cut log is never published as whole
            rows, _, _, (intake,) = self.build(self.run_of((PC_REDECLARED, 100)), repair_failed=True)
        self.assertEqual(rows, [])
        self.assertEqual([e["outcome"] for e in intake.repairs], ["diagnostic_incomplete"])

    def test_builds_without_repairs_score_and_store_as_before(self):
        calls = []
        real = score.score

        def spy(*args, **kwargs):
            calls.append((len(args), dict(kwargs)))
            return real(*args, **kwargs)
        t = write_teacher_run([teacher_record(PC, PC_REDECLARED, reasoning_content=self.PLAN)])
        with patch.object(score, "score", spy):
            _, _, _, intakes = self.build(self.run_of((PC_REDECLARED, 100), (PC_RIGHT, 50)), teacher_paths=[t],
                                          max_teacher_share=None)
        self.assertEqual(set(map(str, calls)), {str((2, {}))})  # score.score(task_dir, answer), as before
        for intake in intakes:
            self.assertFalse(any("diagnostic" in x or "reason" in x for x in intake.scored))
            self.assertNotIn("teacher_cap", intake.run)  # only with --max-teacher-share
        _, _, _, intakes = self.build(self.run_of((PC_RIGHT, 50)), max_teacher_share=0.5)
        self.assertEqual(intakes[0].run["teacher_cap"], {"max_teacher_share": 0.5, "rows_dropped": 0})

    def test_thinking_off_rows_are_the_answer_with_the_fix(self):
        rows, picked, *_ = build_sft_rows.build(lightning_run([lightning_record(PC_REDECLARED)], thinking=False),
                                                False, model_revision=train_intake.REPAIR_REVISION,
                                                repair_failed=True)
        self.assertEqual([x["origin"] for x in picked], ["repaired"])
        self.assertEqual(rows[0]["prompt"][1]["content"], PC_RIGHT)

    def test_repairs_come_from_the_approved_base_model_only(self):
        t = write_teacher_run([teacher_record(PC, PC_REDECLARED)])
        with self.assertRaisesRegex(SystemExit, "base"):
            build_sft_rows.build(None, False, teacher_paths=[t], repair_failed=True)
        with self.assertRaisesRegex(SystemExit, "base"):
            train_intake.repair_failed(train_intake.load_teacher(t))
        other = lightning_run([lightning_record("\n\n" + PC_REDECLARED, self.PLAN)], model="another/fine-tune")
        lines = [{**json.loads(x), "source": "model:another/fine-tune"} for x in other.read_text().splitlines()]
        other.write_text("".join(json.dumps(x) + "\n" for x in lines))
        with self.assertRaisesRegex(SystemExit, "repair rows come only from"):
            self.build(other, repair_failed=True)
        with self.assertRaisesRegex(SystemExit, "differs from the settings"):
            build_sft_rows.build(self.run_of((PC_REDECLARED, 100)), False, model_revision="0" * 40, thinking=True,
                                 repair_failed=True)
        # A sidecar without the revision: the command line's revision is not taken in its place.
        bare = lightning_run([lightning_record("\n\n" + PC_REDECLARED, self.PLAN)], revision=None)
        with self.assertRaisesRegex(SystemExit, "stated in the sampler's settings"):
            self.build(bare, repair_failed=True)
        rows, *_ = self.build(bare)  # a build without repairs reads it as before
        self.assertEqual(rows, [])
        fixture = lightning_run([{**lightning_record("\n\n" + PC_REDECLARED, self.PLAN), "source": "fixture:x"}])
        with self.assertRaisesRegex(SystemExit, "come only from"):
            build_sft_rows.build(fixture, True, model_revision=train_intake.REPAIR_REVISION, thinking=True,
                                 repair_failed=True)

    def test_the_cli_writes_each_repair_into_the_manifest_only_when_asked(self):
        d = Path(tempfile.mkdtemp())
        run = self.run_of((PC_RIGHT, 500), (PC_REDECLARED, 900))
        args = ["--completions", run, "--model-revision", train_intake.REPAIR_REVISION, "--thinking", "on",
                "--per-prompt-cap", "1", "--out", d / "rows.jsonl", "--manifest", d / "man.json",
                "--allow-under-one-step"]
        out = run_builder(*args, "--repair-failed")
        self.assertEqual(out.returncode, 0, out.stderr)
        manifest = json.loads((d / "man.json").read_text())
        self.assertEqual([r["origin"] for r in manifest["rows"]], ["base", "repaired"])
        line, (entry,) = manifest["rows"][1], manifest["repairs"]
        self.assertEqual((line["completion_id"], line["design_sha256_after"]),
                         (entry["completion_id"], entry["design_sha256_after"]))
        self.assertEqual(manifest["summary"]["generated_with"], [build_sft_rows.BASE_GENERATED_WITH])
        out = run_builder(*args)
        self.assertEqual(out.returncode, 0, out.stderr)
        manifest = json.loads((d / "man.json").read_text())
        self.assertNotIn("repairs", manifest)
        self.assertNotIn("repairs", manifest["summary"])


class TeacherOnlyUnsolved(unittest.TestCase):
    """--teacher-only-unsolved: a teacher row only where the base model has no pass as written (a repaired pass does
    not count, owner 7 Dec), at most one per question; base and repair rows unchanged."""

    PLAN = "Plan.\n"
    SA = "sat_add_u8"

    def base_record(self, task, answer, tokens=100):
        rec = with_reasoning(record(task, "\n\n" + answer.rstrip(), source=f"model:{LIGHTNING}"), self.PLAN)
        rec.update(completion_token_ids=list(range(tokens)), emitted_text=emitted(rec), emitted_canonical=True)
        return rec

    GPTOSS = "openai/gpt-oss-120b"

    def gptoss_run(self, tasks_answers, model=None):
        model = model or self.GPTOSS
        return write_teacher_run([teacher_record(task, answer, model=model, reasoning_content=self.PLAN)
                                  for task, answer in tasks_answers], settings=teacher_settings_for(model=model))

    def test_only_the_gpt_oss_fallback_is_taken(self):
        base = lightning_run([self.base_record(self.SA, F[self.SA]["wrong"])])
        other = self.gptoss_run([(self.SA, F[self.SA]["right"])], model="example-org/teacher-model")
        with self.assertRaisesRegex(SystemExit, "gpt-oss-120b rows only"):
            build_sft_rows.build(base, False, model_revision=train_intake.REPAIR_REVISION, teacher_paths=[other],
                                 thinking=True, per_prompt_cap=2, repair_failed=True, teacher_only_unsolved=True)

    def test_a_passing_answer_the_guards_dropped_still_counts_as_solved(self):
        rec = with_reasoning(record(self.SA, "\n\n" + F[self.SA]["right"].rstrip() + "\n   ",
                                    source=f"model:{LIGHTNING}"), self.PLAN)
        rec.update(completion_token_ids=list(range(100)), emitted_text=emitted(rec), emitted_canonical=True)
        base = lightning_run([rec])
        t = self.gptoss_run([(self.SA, F[self.SA]["right"])])
        rows, picked, per_prompt, _ = build_sft_rows.build(
            base, False, model_revision=train_intake.REPAIR_REVISION, teacher_paths=[t], thinking=True,
            per_prompt_cap=2, repair_failed=True, teacher_only_unsolved=True)
        self.assertEqual([x["origin"] for x in picked], [], "the base model solved it: no teacher row")

    def test_teachers_fill_only_unsolved_questions_one_row_each(self):
        base = lightning_run([self.base_record(PE, RIGHT), self.base_record(PC, PC_REDECLARED),
                              self.base_record(self.SA, F[self.SA]["wrong"])])
        t = self.gptoss_run([(task, F[task]["right"]) for task in (PE, PC, self.SA, self.SA)])
        lines = [json.loads(x) for x in t.read_text().splitlines()]
        lines[2]["usage"]["completion_tokens"], lines[3]["usage"]["completion_tokens"] = 700, 300
        t.write_text("".join(json.dumps(x) + "\n" for x in lines))
        options = dict(model_revision=train_intake.REPAIR_REVISION, teacher_paths=[t], thinking=True,
                       per_prompt_cap=2, repair_failed=True)
        rows, picked, per_prompt, intakes = build_sft_rows.build(base, False, teacher_only_unsolved=True, **options)
        self.assertEqual(sorted((x["task"], x["origin"], x["trace_tokens"]) for x in picked),
                         [(PC, "repaired", 100), (PC, "teacher", 900), (PE, "base", 100), (self.SA, "teacher", 300)])
        self.assertEqual({p["task"]: p["base_solved"] for p in per_prompt}, {PE: True, PC: False, self.SA: False})
        summary = build_sft_rows.summarise(rows, picked, per_prompt, intakes)
        self.assertIn("a repaired pass does not count", summary["selection"]["teacher_only_unsolved"])
        rows, picked, *_ = build_sft_rows.build(base, False, **options)  # off: a teacher fills a repaired prompt too
        self.assertEqual(sorted(x["task"] for x in picked if x["origin"] == "teacher"), [PC, self.SA])


class SeveralBaseFiles(unittest.TestCase):
    """--completions repeated: every base file's answers form one queue (cap and shortest first across files), base
    solved and repairs consider every file; files must share the model, the task set and no completion id."""

    PLAN = "Plan.\n"

    def run_file(self, answers_and_tokens, seed=RUN_SEED, cid_tag="a"):
        lines = []
        for k, (answer, tokens) in enumerate(answers_and_tokens):
            rec = lightning_record("\n\n" + answer, self.PLAN, tokens)
            rec["completion_id"] = f"{PC}/{cid_tag}/s{k}"
            lines.append(rec)
        return write_run(lines, n=len(lines), settings=settings_for(
            "hand-train", len(lines), model=LIGHTNING, model_revision=train_intake.REPAIR_REVISION, seed=seed,
            chat_template_kwargs={"enable_thinking": True}))

    def test_the_cap_solved_set_and_repairs_span_every_base_file(self):
        rec_seed = RUN_SEED
        first = self.run_file([(PC_RIGHT, 500), (PC_REDECLARED, 50)])
        second = self.run_file([(PC_RIGHT.replace("n = 0;", "n = 4'd0;"), 100), (PC_NET, 60), (PC_RIGHT, 300)],
                               seed=RUN_SEED + 1, cid_tag="b")
        rows, picked, per_prompt, intakes = build_sft_rows.build(
            [first, second], False, model_revision=train_intake.REPAIR_REVISION, thinking=True, per_prompt_cap=2,
            repair_failed=True, teacher_only_unsolved=True)
        self.assertEqual([(x["origin"], x["trace_tokens"]) for x in picked],
                         [("base", 100), ("base", 300), ("repaired", 50), ("repaired", 60)])
        self.assertEqual(per_prompt[0]["passes_by_source"], {str(first): 1, str(second): 2})
        self.assertEqual(per_prompt[0]["base_received"], 5)
        self.assertEqual([len(i.repairs) for i in intakes], [1, 1])
        self.assertEqual(rec_seed, RUN_SEED)
        rows, picked, *_ = build_sft_rows.build([first], False, model_revision=train_intake.REPAIR_REVISION,
                                                thinking=True, per_prompt_cap=2)
        single, *_ = build_sft_rows.build(first, False, model_revision=train_intake.REPAIR_REVISION, thinking=True,
                                          per_prompt_cap=2)
        self.assertEqual(rows, single)  # a list of one file is the single-file build

    def test_files_must_share_model_and_ids_must_differ(self):
        first = self.run_file([(PC_RIGHT, 500)])
        with self.assertRaisesRegex(SystemExit, "unique across sources"):
            build_sft_rows.build([first, self.run_file([(PC_RIGHT, 400)], seed=RUN_SEED + 1)], False,
                                 model_revision=train_intake.REPAIR_REVISION, thinking=True)
        # Astra round 5: one sampled turn (same model, question, slot and request seed) in two files.
        with self.assertRaisesRegex(SystemExit, "sampled turn"):
            build_sft_rows.build([first, self.run_file([(PC_RIGHT, 400)], cid_tag="z")], False,
                                 model_revision=train_intake.REPAIR_REVISION, thinking=True)
        other = write_run([{**lightning_record("\n\n" + PC_RIGHT, self.PLAN), "source": "model:other",
                            "completion_id": "x/s0"}], n=1, settings=settings_for(
            "hand-train", 1, model="other", chat_template_kwargs={"enable_thinking": True}))
        with self.assertRaisesRegex(SystemExit, "several models"):
            build_sft_rows.build([first, other], False, model_revision=train_intake.REPAIR_REVISION, thinking=True)
        with self.assertRaisesRegex(SystemExit, "each uses its own"):
            build_sft_rows.build([first, other], False, model_revision=train_intake.REPAIR_REVISION, thinking=True,
                                 settings_path=Path(str(first) + ".settings.json"))
        d = Path(tempfile.mkdtemp())
        out = run_builder("--completions", first, "--completions", self.run_file([(PC_NET, 60)], seed=RUN_SEED + 2,
                                                                                cid_tag="c"),
                          "--model-revision", train_intake.REPAIR_REVISION, "--thinking", "on", "--out",
                          d / "r.jsonl", "--manifest", d / "m.json", "--allow-under-one-step")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(len(json.loads((d / "m.json").read_text())["summary"]["sources"]), 2)


class NebiusBase(unittest.TestCase):
    """A base-nebius file (chip/nebius_lightning.py accepted.jsonl): read as base samples, its records exact turns,
    its prompt ids vLLM's where a vLLM file holds the question; its declaration-habit failures give repair rows (owner,
    6 Dec); a non-canonical turn is dropped and recorded."""

    PLAN = "Plan.\n"

    def record(self, answer, index=0, prompt=(5, 6, 7), **over):
        return nebius_record(PC, self.PLAN, "\n\n" + answer, list(prompt), list(range(40, 60)) + [11], index, **over)

    def test_an_exact_nebius_file_is_a_base_source(self):
        path = write_nebius_run([self.record(PC_RIGHT), self.record(PC_REDECLARED, 1)], n=2)
        rows, picked, repairs, intakes = build_sft_rows.build(path, False, thinking=True, repair_failed=True)
        self.assertEqual(sorted(x["origin"] for x in picked), ["base-nebius", "repaired"])
        base = next(i for i, x in enumerate(picked) if x["origin"] == "base-nebius")
        self.assertEqual(picked[base]["trace_tokens"], 21)
        self.assertEqual(rows[base]["prompt"][1]["content"], f"<think>\n{self.PLAN}</think>\n\n{PC_RIGHT}")
        fixed = rows[1 - base]["prompt"][1]["content"]
        self.assertTrue(fixed.startswith(f"<think>\n{self.PLAN}</think>\n\n"))
        self.assertNotIn("  reg [3:0] n;", fixed)  # the redeclared answer, repaired at its declaration only
        run = intakes[0].run
        self.assertEqual((run["origin"], run["model"], run["model_revision"], run["tokenizer_revision"]),
                         ("base-nebius", train_intake.NEBIUS_MODEL, None, train_intake.REPAIR_REVISION))
        self.assertNotIn("repairs_refused", run)
        summary = build_sft_rows.summarise(rows, picked, repairs, intakes)
        self.assertEqual(summary["generated_with"], [f"nebius: {train_intake.NEBIUS_MODEL}"])

    def test_a_non_canonical_turn_gives_no_base_row_but_a_repair_and_counts_as_solved(self):
        path = write_nebius_run([self.record(PC_RIGHT, emitted_canonical=False),
                                 self.record(PC_REDECLARED, 1, emitted_canonical=False)], n=2)
        rows, picked, _, intakes = build_sft_rows.build(path, False, thinking=True, repair_failed=True)
        self.assertEqual([x["origin"] for x in picked], ["repaired"])  # no base row; a repair (owner, 6 Dec)
        self.assertNotIn("no_base_row", picked[0])
        self.assertEqual([x.get("no_base_row") for x in intakes[0].scored], ["nebius_non_canonical"] * 2)
        self.assertIn(PC, build_sft_rows.base_solved(intakes, True))  # Lightning solved it: no gpt-oss row
        with patch.object(train_intake, "NEBIUS_REPAIR_NON_CANONICAL", False):  # the switch off: no repair either
            rows, picked, _, intakes = build_sft_rows.build(path, False, thinking=True, repair_failed=True)
        self.assertEqual(picked, [])
        self.assertEqual([e["outcome"] for e in intakes[0].repairs], ["not_tried_nebius_non_canonical"])

    def test_a_flag_that_disagrees_with_the_ids_aborts(self):
        path = write_nebius_run([self.record(PC_RIGHT)], n=1)
        with patch.object(train_intake, "nebius_ids_canonical", lambda record: False), \
                self.assertRaisesRegex(SystemExit, "emitted_canonical says True"):
            build_sft_rows.build(path, False, thinking=True)

    def test_a_vllm_file_holding_a_nebius_marked_record_is_refused(self):
        rec = with_reasoning(record(PC, "\n\n" + PC_RIGHT, source=f"model:{LIGHTNING}"), self.PLAN)
        rec.update(completion_token_ids=list(range(100)), emitted_text=emitted(rec), emitted_canonical=True,
                   provider="nebius")
        with self.assertRaisesRegex(SystemExit, "served_model"):
            build_sft_rows.build(lightning_run([rec]), False, model_revision=train_intake.REPAIR_REVISION,
                                 thinking=True)

    def test_a_nebius_repair_needs_the_nebius_settings(self):
        for key, value in (("tokenizer_sha256", "0"), ("api", "vllm"), ("model", "other/x"), ("prompt_form", "text")):
            with self.subTest(key=key):
                settings = {"origin": "base-nebius", "api": "nebius", "prompt_form": "ids", "model": train_intake.NEBIUS_MODEL,
                            "tokenizer_model": train_intake.REPAIR_MODEL,
                            "tokenizer_revision": train_intake.REPAIR_REVISION,
                            "tokenizer_sha256": train_intake.NEBIUS_TOKENIZER_SHA256, key: value}
                self.assertIsNotNone(train_intake.repair_source_problem(settings, f"model:{train_intake.NEBIUS_MODEL}"))
        good = {"origin": "base-nebius", "api": "nebius", "prompt_form": "ids", "model": train_intake.NEBIUS_MODEL,
                "tokenizer_model": train_intake.REPAIR_MODEL, "tokenizer_revision": train_intake.REPAIR_REVISION,
                "tokenizer_sha256": train_intake.NEBIUS_TOKENIZER_SHA256}
        self.assertIsNone(train_intake.repair_source_problem(good, f"model:{train_intake.NEBIUS_MODEL}"))
        self.assertIsNotNone(train_intake.repair_source_problem(good, f"model:{train_intake.REPAIR_MODEL}"))
        self.assertIsNotNone(train_intake.repair_source_problem({**good, "origin": "teacher"},
                                                                f"model:{train_intake.REPAIR_MODEL}"))

    def test_a_run_sent_prompt_text_is_refused(self):
        # Astra round 2: with prompt_form "text" the server tokenizes; the ids it served would be unknown.
        path = write_nebius_run([self.record(PC_RIGHT)], settings=nebius_settings_for("hand-train", 1, prompt_form="text"))
        with self.assertRaisesRegex(SystemExit, "prompt_form"):
            build_sft_rows.build(path, False, thinking=True)

    def test_anything_but_an_exact_turn_is_refused(self):
        for over, why in (({"served_model": "other"}, "served_model"), ({"rebuild": {"status": "no_ids"}}, "exact"),
                          ({"completion_token_ids": [1, 2]}, "im_end"), ({"provider": "x"}, "provider"),
                          ({"emitted_tokenizer_sha256": "0"}, "tokenizer")):
            with self.subTest(over=over), self.assertRaisesRegex(SystemExit, why):
                build_sft_rows.build(write_nebius_run([self.record(PC_RIGHT, **over)]), False, thinking=True)
        with self.assertRaisesRegex(SystemExit, "thinking on"):
            build_sft_rows.build(write_nebius_run([self.record(PC_RIGHT)]), False)
        with self.assertRaisesRegex(SystemExit, "tokenizer_revision"):
            build_sft_rows.build(write_nebius_run([self.record(PC_RIGHT)], settings=nebius_settings_for(
                tokenizer_revision="0" * 40)), False, thinking=True)

    def test_prompt_ids_must_be_the_ones_vllm_was_sent(self):
        vllm = lightning_record("\n\n" + PC_RIGHT, self.PLAN)
        vllm["prompt_token_ids"] = [5, 6, 7]
        base = lightning_run([vllm])
        same = write_nebius_run([self.record(PC_RIGHT)])
        rows, picked, *_ = build_sft_rows.build([base, same], False, model_revision=train_intake.REPAIR_REVISION,
                                                thinking=True, per_prompt_cap=0, dedupe_designs=False)
        self.assertEqual(sorted(x["origin"] for x in picked), ["base", "base-nebius"])
        with self.assertRaisesRegex(SystemExit, "differ from the ids vLLM was sent"):
            build_sft_rows.build([base, write_nebius_run([self.record(PC_RIGHT, prompt=(5, 6, 8))])], False,
                                 model_revision=train_intake.REPAIR_REVISION, thinking=True)


class PerPromptCap(unittest.TestCase):
    PLAN = "Plan.\n"

    def test_an_explicit_cap_takes_the_shortest_base_traces_with_duplicates_and_teachers_fill_the_rest(self):
        lines = []
        for answer, tokens in ((RIGHT, 100), (RIGHT_RESPACED, 200), (RIGHT_B, 300)):
            rec = with_reasoning(record(PE, "\n\n" + answer.rstrip()), self.PLAN)
            rec["completion_token_ids"] = list(range(tokens))
            lines.append(rec)
        t = write_teacher_run([teacher_record(PE, RIGHT_C, reasoning_content=self.PLAN),
                               teacher_record("popcount8", F["popcount8"]["right"], reasoning_content=self.PLAN)])
        lines_t = [json.loads(x) for x in t.read_text().splitlines()]
        lines_t[0]["usage"]["completion_tokens"] = 10  # shorter than every base trace
        t.write_text("".join(json.dumps(x) + "\n" for x in lines_t))
        rows, picked, per_prompt, intakes = build_sft_rows.build(
            thinking_run(lines, n=3), False, model_revision=REVISION, teacher_paths=[t], thinking=True,
            per_prompt_cap=2)
        # RIGHT and RIGHT_RESPACED are one design: both kept, the two shortest base passes; the teacher's shorter
        # trace takes no base slot.
        self.assertEqual([(x["origin"], x["task"], x["trace_tokens"]) for x in picked],
                         [("teacher", "popcount8", 900), ("base", PE, 100), ("base", PE, 200)])
        summary = build_sft_rows.summarise(rows, picked, per_prompt, intakes)
        self.assertIn("duplicate designs allowed", summary["selection"]["per_prompt_cap_rule"])
        rows, picked, *_ = build_sft_rows.build(thinking_run(lines[:1], n=1), False, model_revision=REVISION,
                                                teacher_paths=[t], thinking=True, per_prompt_cap=2)
        self.assertEqual([(x["origin"], x["trace_tokens"]) for x in picked if x["task"] == PE],
                         [("base", 100), ("teacher", 10)])  # one base pass: a teacher fills the slot left


class TeacherRows(unittest.TestCase):
    """Teacher answers (OpenRouter) beside the base's own: explicit schema, reasoning stripped, cross-source dedupe,
    base-rate cap, per-source counts."""

    def test_round_robin_fill_and_base_rate_cap(self):
        # base: PE 8 slots, 1 pass (RIGHT) -> rate 0.125 -> cap 4; teacher: RIGHT again (dedupe), B, C.
        base = write_run([record(PE, RIGHT)] + [record(PE, "no") for _ in range(7)])
        teacher = write_teacher_run([teacher_record(PE, RIGHT_RESPACED), teacher_record(PE, RIGHT_B),
                                     teacher_record(PE, RIGHT_C), teacher_record("popcount8", F["popcount8"]["right"])])
        rows, picked, per_prompt, intakes = build_sft_rows.build(base, False, model_revision=REVISION,
                                                                 teacher_paths=[teacher])
        self.assertEqual([i.origin for i in intakes], ["base", "teacher"])
        pe = [x for x in picked if x["task"] == PE]
        self.assertEqual([(x["origin"], x["message"]["content"]) for x in pe],
                         [("base", RIGHT), ("teacher", RIGHT_B.strip()), ("teacher", RIGHT_C.strip())])
        by_task = {p["task"]: p for p in per_prompt}
        self.assertEqual((by_task[PE]["base_pass_rate"], by_task[PE]["kept"]), (0.125, 3))
        # popcount8 has no base sample: rate 0, cap 4, one design
        self.assertEqual((by_task["popcount8"]["base_pass_rate"], by_task["popcount8"]["kept"]), (None, 1))
        s = build_sft_rows.summarise(rows, picked, per_prompt, intakes)
        self.assertEqual(s["rows_per_origin"], {"base": 1, "teacher": 3})
        self.assertEqual(s["generated_with"], [build_sft_rows.BASE_GENERATED_WITH, f"openrouter: {TEACHER}"])
        self.assertEqual(build_sft_rows.BASE_GENERATED_WITH,
                         "modal: nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16")
        self.assertEqual(s["sources"][1]["providers"], {"ExampleProvider": 4})
        self.assertEqual(s["sources"][1]["rows_per_provider"], {"ExampleProvider": 3})
        self.assertEqual(s["rows_per_family_and_source"]["encoder"], {f"model:{MODEL}": 1, f"model:{TEACHER}": 2})
        self.assertIn(f"teacher {TEACHER}", build_sft_rows.headline(s))

    def test_high_base_rate_caps_teacher_rows(self):
        # base passes 6 of 8 with one design (rate 0.75 -> cap 2): one teacher design fills the second place.
        base = write_run([record(PE, RIGHT) for _ in range(6)] + [record(PE, "no") for _ in range(2)])
        teacher = write_teacher_run([teacher_record(PE, RIGHT_B), teacher_record(PE, RIGHT_C)])
        rows, picked, _, _ = build_sft_rows.build(base, False, model_revision=REVISION, teacher_paths=[teacher])
        self.assertEqual([x["message"]["content"] for x in picked], [RIGHT, RIGHT_B.strip()])

    def test_teacher_only_and_two_teachers(self):
        other = "other-org/other-model"
        t1 = write_teacher_run([teacher_record(PE, RIGHT), teacher_record(PE, RIGHT_B)])
        t2 = write_teacher_run([teacher_record(PE, RIGHT_C, model=other)],
                               settings=teacher_settings_for(model=other))
        rows, picked, _, intakes = build_sft_rows.build(None, False, teacher_paths=[t1, t2])
        self.assertEqual([x["message"]["content"] for x in picked], [t.strip() for t in (RIGHT, RIGHT_C, RIGHT_B)])  # round robin
        s = build_sft_rows.summarise(rows, picked, [], intakes)
        self.assertEqual(s["generated_with"], [f"openrouter: {TEACHER}", f"openrouter: {other}"])
        # a second file of the same teacher model is named once
        t3 = write_teacher_run([teacher_record("popcount8", F["popcount8"]["right"])])
        t3.write_text(t3.read_text().replace("/t0", "/t0-second-run"))
        rows, picked, per_prompt, intakes = build_sft_rows.build(None, False, teacher_paths=[t1, t3])
        s = build_sft_rows.summarise(rows, picked, per_prompt, intakes)
        self.assertEqual(s["generated_with"], [f"openrouter: {TEACHER}"])
        with self.assertRaisesRegex(SystemExit, "no source"):
            build_sft_rows.build(None, False)

    def test_reasoning_stripped_before_scoring(self):
        think = "<think>module wrong(); endmodule</think>\n\n" + RIGHT
        lone = "I plan the encoder first.</think>\n" + RIGHT
        field = teacher_record(PE, RIGHT, reasoning="let me think", reasoning_details=[{"text": "x"}])
        t = write_teacher_run([teacher_record(PE, think), teacher_record(PE, lone), field,
                               teacher_record(PE, "<think>never closed " + RIGHT),
                               teacher_record(PE, "<think>only thoughts</think>  ")], n=8)
        rows, picked, _, (intake,) = build_sft_rows.build(None, False, teacher_paths=[t])
        self.assertEqual(rows[0]["prompt"][1], {"role": "assistant", "content": fenced(RIGHT)})
        self.assertEqual(len(rows), 1)  # three passing copies of one design
        statuses = [m["status"] for m in intake.manifest]
        self.assertEqual(statuses[3:], ["dropped_unclosed_think", "dropped_empty_after_stripping"])
        self.assertEqual(intake.manifest[2]["reasoning_fields_dropped"], ["reasoning", "reasoning_details"])
        for x in intake.scored:
            self.assertNotRegex(x["message"]["content"], "think")
            self.assertEqual(list(x["message"]), ["role", "content"])

    def test_strip_reasoning(self):
        self.assertEqual(train_intake.strip_reasoning("<think>a</think>b<think>c</think> d "), ("b d", 33, None))
        self.assertEqual(train_intake.strip_reasoning("plan</think>ans")[0], "ans")
        self.assertEqual(train_intake.strip_reasoning("<think>x")[2], "unclosed_think")
        self.assertEqual(train_intake.strip_reasoning("  ")[2], "empty_after_stripping")

    def test_non_stop_finish_dropped(self):
        a, b = teacher_record(PE, RIGHT), teacher_record(PE, RIGHT_B)
        a["finish_reason"], b["finish_reason"] = "length", "content_filter"
        intake = train_intake.load_teacher(write_teacher_run([a, b]))
        self.assertEqual([m["status"] for m in intake.manifest], ["dropped_truncated", "dropped_finish_reason"])
        self.assertEqual(intake.scored, [])

    def test_teacher_schema_refusals(self):
        def refused(msg, lines, settings=None):
            with self.subTest(msg=msg), self.assertRaisesRegex(SystemExit, msg):
                train_intake.load_teacher(write_teacher_run(lines, settings=settings))
        ok = teacher_record(PE, RIGHT)
        refused("origin", [ok], settings=settings_for())  # base settings are not teacher settings
        refused("api", [ok], settings=teacher_settings_for(api="vllm"))
        refused("taskset_digest", [ok], settings=teacher_settings_for(taskset_digest="0" * 64))
        refused("OpenRouter model id", [ok], settings=teacher_settings_for(model="teacher"))
        refused("not model:", [teacher_record(PE, RIGHT, model="other-org/x")])
        refused("token ids", [{**ok, "completion_token_ids": [1, 2]}])
        refused("token ids", [{**ok, "prompt_token_ids": [1, 2]}])
        refused("provider", [{**ok, "provider": ""}])
        refused("usage", [{**ok, "usage": {"prompt_tokens": 1}}])
        refused("sample_index", [{**ok, "sample_index": 4}])
        refused("appears twice", [{**ok, "sample_index": 0}, {**ok, "sample_index": 0, "completion_id": "d"}])
        refused("held out", [{**ok, "task": "gray_encode6"}])
        with self.assertRaisesRegex(SystemExit, "settings file"):
            train_intake.load_teacher(write_teacher_run([ok]), settings_path=Path("/nonexistent/s.json"))
        # a request seed the sampler sent is kept and not checked (providers need not honour it)
        intake = train_intake.load_teacher(write_teacher_run([{**ok, "request_seed": 3, "reasoning_chars": 120}]))
        self.assertEqual(len(intake.scored), 1)
        self.assertEqual((intake.manifest[0]["request_seed"], intake.manifest[0]["reasoning_chars"]), (3, 120))
        refused("request_seed", [{**ok, "request_seed": "3"}])
        refused("reasoning_chars", [{**ok, "reasoning_chars": 1.5}])

    def test_base_paths_refuse_teacher_files(self):
        t = write_teacher_run([teacher_record(PE, RIGHT), teacher_record(PE, "no")])
        with self.assertRaises(SystemExit):
            build_offline_grpo.build(t, False, require_pass=False, model_revision=REVISION)
        # teacher settings beside base-shaped records: refused on origin before anything else
        base = write_run([record(PE, RIGHT)], settings=settings_for(origin="teacher"))
        with self.assertRaisesRegex(SystemExit, "origin"):
            build_offline_grpo.build(base, False, model_revision=REVISION)
        with self.assertRaisesRegex(SystemExit, "origin"):
            build_sft_rows.build(base, False, model_revision=REVISION)

    def test_completion_ids_unique_across_sources(self):
        base = write_run([record(PE, RIGHT)])
        clash = teacher_record(PE, RIGHT_B)
        clash["completion_id"] = f"{PE}/{MODEL}/s0"
        with self.assertRaisesRegex(SystemExit, "unique across sources"):
            build_sft_rows.build(base, False, model_revision=REVISION, teacher_paths=[write_teacher_run([clash])])


class IntakeRefusals(unittest.TestCase):
    def _taskset_with_role(self, role):
        t = load_taskset("hand-train")
        return TaskSet("relabelled", role, t.tasks, t.digest)

    def test_non_train_roles_refused_by_both_builders(self):
        for role in ("val", "eval", "dev", "eval-params", "hand-heldout"):
            with self.subTest(role=role), patch.object(train_intake, "load_taskset",
                                                       return_value=self._taskset_with_role(role)):
                for build in (lambda p: build_offline_grpo.build(p, False, model_revision=REVISION),
                              lambda p: build_sft_rows.build(p, False, model_revision=REVISION)):
                    with self.assertRaisesRegex(SystemExit, f"role {role}"):
                        build(write_run([record(PE, RIGHT)]))

    def test_item_in_a_val_folder_refused(self):
        d = Path(write_run([]).parent) / "val-seed9"
        (d / "abc").mkdir(parents=True)
        (d / "manifest.jsonl").write_text(json.dumps({"split": "val", "seed": 9}) + "\n")
        self.assertEqual(train_intake.item_role(d / "abc"), "val")
        self.assertEqual(train_intake.item_role(ROOT / "tasks" / PE), "hand-train")
        self.assertEqual(train_intake.item_role(ROOT / "tasks" / "gray_encode6"), "hand-heldout")
        with patch.object(train_intake, "item_role", return_value="val"), \
                self.assertRaisesRegex(SystemExit, "lives in a 'val' folder"):
            sft([record(PE, RIGHT)])

    def test_unrecognised_sources_refused(self):
        for source in ("", "model:", "human:alice", "teacher", None, "reference:x"):
            c = record(PE, RIGHT, source=source)
            with self.subTest(source=source), self.assertRaises(SystemExit):
                grpo([c, record(PE, "no")])

    def test_repeated_slot_or_id_refused(self):
        a, b = record(PE, RIGHT), record(PE, "no")
        with self.assertRaisesRegex(SystemExit, "sample slot"):
            seed = request_seed(RUN_SEED, PE, 0)
            grpo([{**a, "completion_id": "x", "sample_index": 0, "request_seed": seed},
                  {**b, "completion_id": "y", "sample_index": 0, "request_seed": seed}])
        with self.assertRaisesRegex(SystemExit, "appears twice"):
            grpo([{**a, "completion_id": "x"}, {**b, "completion_id": "x"}])

    def test_run_binding(self):
        a, b = record(PE, RIGHT), record(PE, "no")
        cases = {
            "settings file": dict(settings_path=Path("/nonexistent/settings.json")),
            "chat_template_kwargs": dict(settings=settings_for(chat_template_kwargs={"enable_thinking": True})),
            "taskset_digest": dict(settings=settings_for(taskset_digest="0" * 64)),
            "is not model:other": dict(settings=settings_for(model="other")),
            "sample_index": dict(settings=settings_for(n=1)),
            "token_ids": dict(settings=settings_for(token_ids=False)),
        }
        for msg, kw in cases.items():
            with self.subTest(msg=msg), self.assertRaisesRegex(SystemExit, msg):
                path = write_run([a, b], settings=kw.get("settings"))
                build_offline_grpo.build(path, False, require_pass=False, model_revision=REVISION,
                                         settings_path=kw.get("settings_path"))
        with self.assertRaisesRegex(SystemExit, "request_seed"):
            grpo([{**a, "sample_index": 0, "request_seed": 1}, b])
        with self.assertRaisesRegex(SystemExit, "--model-revision"):
            build_offline_grpo.build(write_run([a, b]), False)

    def test_an_answer_without_token_ids_is_dropped_and_counted(self):
        a, b = record(PE, RIGHT), {**record(PE, RIGHT_RESPACED), "token_ids_missing": True}
        intake = train_intake.load(write_run([a, b]), False, model_revision=REVISION)
        self.assertEqual([m["status"] for m in intake.manifest][1], "dropped_no_token_ids")
        self.assertEqual(len(intake.scored), 1)
        self.assertEqual(train_intake.slot_counts(intake)["no_token_ids"], 1)

    def test_a_teacher_answer_without_a_cost_makes_the_total_unknown(self):
        priced = teacher_record(PE, RIGHT)
        unpriced = {**teacher_record(PE, RIGHT_RESPACED), "usage": {"prompt_tokens": 5, "completion_tokens": 7,
                                                                     "cost": None}}
        usage = train_intake.load_teacher(write_teacher_run([priced, unpriced])).run["usage"]
        self.assertEqual((usage["cost"], usage["answers_without_cost"]), (None, 1))
        usage = train_intake.load_teacher(write_teacher_run([priced])).run["usage"]
        self.assertEqual(usage["cost"], priced["usage"]["cost"])

    def test_teacher_files_from_either_bake_off_are_read(self):
        for api in ("openrouter", "nebius"):
            with self.subTest(api=api):
                path = write_teacher_run([teacher_record(PE, RIGHT)], settings=teacher_settings_for(api=api))
                self.assertEqual(train_intake.load_teacher(path).run["api"], api)
        with self.assertRaisesRegex(SystemExit, "api is 'other'"):
            train_intake.load_teacher(write_teacher_run([teacher_record(PE, RIGHT)],
                                                        settings=teacher_settings_for(api="other")))

    def test_a_builder_never_writes_over_a_paid_input(self):
        path = write_run([record(PE, RIGHT)])
        for script, out in (("build_offline_grpo.py", path), ("build_sft_rows.py", Path(f"{path}.settings.json"))):
            with self.subTest(script=script):
                before = path.read_bytes()
                run = subprocess.run([sys.executable, str(ROOT / script), "--completions", str(path), "--out",
                                      str(out), "--manifest", str(path.parent / "m.json"), "--model-revision",
                                      REVISION], capture_output=True, text=True)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn("an input", run.stderr)
                self.assertEqual(path.read_bytes(), before)

    def test_both_loaders_stream_the_completions_file(self):
        base = write_run([record(PE, RIGHT)])
        teacher = write_teacher_run([teacher_record(PE, RIGHT)])
        inputs = {base, teacher}

        def refuse_whole(real):
            def read(path, *args, **kwargs):
                if path in inputs:
                    raise AssertionError(f"{path.name} is read whole")
                return real(path, *args, **kwargs)
            return read

        with patch.object(Path, "read_text", refuse_whole(Path.read_text)), \
                patch.object(Path, "read_bytes", refuse_whole(Path.read_bytes)):
            self.assertEqual(len(train_intake.load(base, False, model_revision=REVISION).scored), 1)
            self.assertEqual(len(train_intake.load_teacher(teacher).scored), 1)

    def test_reasoning_refused(self):
        c = record(PE, RIGHT)
        c["message"]["reasoning_content"] = "let me think"
        with self.assertRaisesRegex(SystemExit, "reasoning"):
            sft([c])
        # thinking left in the content (a template that ignored the thinking-off switch, no reasoning parser)
        for text in ("<think>plan</think>\n" + RIGHT, RIGHT + "</think>"):
            with self.subTest(text=text[:20]), self.assertRaisesRegex(SystemExit, "think tag"):
                sft([record(PE, text)])


class GeneratedTrainPool(unittest.TestCase):
    """The recipe commands pass a generate.py train folder, not hand-train: both builders must accept its items."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.items = Path(cls.tmp.name) / "train-seed1"
        subprocess.run([sys.executable, "generate.py", "--split", "train", "--seed", "1", "--n", "6", "--workers", "2",
                        "--out", str(cls.items)], cwd=ROOT, check=True, capture_output=True)
        cls.taskset = load_taskset(str(cls.items))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_both_arms_read_a_generated_train_folder(self):
        lines = []
        for t in self.taskset.tasks:
            self.assertEqual(train_intake.item_role(t.dir), "train")
            base = {"task": t.id, "task_dir": display_path(t.dir), "spec_sha256": t.spec_sha256, "source": f"model:{MODEL}",
                    "finish_reason": "stop", "completion_id": "c"}
            ref = "```verilog\n" + (t.dir / "ref.v").read_text() + "```"
            lines += [{**base, "message": {"role": "assistant", "content": ref}},
                      {**base, "message": {"role": "assistant", "content": "no design"}}]
        path = write_run(lines, tasks=str(self.items), n=2)
        rows, manifest, _, _, intake = build_offline_grpo.build(path, False, tasks=str(self.items),
                                                                model_revision=REVISION)
        n = len(self.taskset.tasks)
        self.assertEqual((len(rows), intake.run["run_seed"]), (n, RUN_SEED))
        self.assertEqual(sum(1 for m in manifest if m.get("matches_reference")), n)
        sft_rows, picked, _, _ = build_sft_rows.build(path, False, tasks=str(self.items), model_revision=REVISION)
        self.assertEqual(len(sft_rows), n)
        families = {t.family for t in self.taskset.tasks}
        capped, _, _, _ = build_sft_rows.build(path, False, tasks=str(self.items), model_revision=REVISION,
                                               max_family_share=1.0 / len(families))
        counts = {}
        for r in capped:
            fam = next(t.family for t in self.taskset.tasks if r["prompt"][0] == task_messages(t)[0])
            counts[fam] = counts.get(fam, 0) + 1
        self.assertLessEqual(max(counts.values()), len(capped) / len(families) + 1e-9)


def run_builder(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "build_sft_rows.py", *map(str, args)], cwd=ROOT, capture_output=True,
                          text=True)


def complete_teacher_run(lines, tasks="hand-train") -> Path:
    """A teacher file whose producer finished: every requested slot answered and a summary.json with stopped_early
    null and nothing outstanding."""
    settings = {**teacher_settings_for(tasks, n=1), "tasks": sorted({x["task"] for x in lines})}
    path = write_teacher_run(lines, n=1, settings=settings)
    (path.parent / "summary.json").write_text(json.dumps({"stopped_early": None, "models": [
        {"model": TEACHER, "outstanding_requests": [], "paid_unanswered": []}]}))
    return path


class Publication(unittest.TestCase):
    """A partial teacher run never builds without --allow-partial; rows and manifest appear together or not at all."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.out, self.man = self.d / "rows.jsonl", self.d / "manifest.json"

    def build(self, teacher, *extra):
        return run_builder("--teacher-completions", teacher, "--out", self.out, "--manifest", self.man,
                           "--allow-under-one-step", *extra)

    def test_a_complete_teacher_run_builds(self):
        r = self.build(complete_teacher_run([teacher_record(PE, RIGHT), teacher_record("popcount8",
                                                                                      F["popcount8"]["right"])]))
        self.assertEqual(r.returncode, 0, r.stderr)
        manifest = json.loads(self.man.read_text())
        self.assertEqual(manifest["summary"]["rows_sha256"], train_intake.answers.file_sha256(self.out))

    def test_a_run_without_its_summary_or_with_missing_slots_is_refused(self):
        partial = complete_teacher_run([teacher_record(PE, RIGHT), teacher_record("popcount8",
                                                                                  F["popcount8"]["right"])])
        (partial.parent / "summary.json").unlink()
        r = self.build(partial)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("summary.json", r.stderr)
        self.assertFalse(self.out.exists() or self.man.exists())
        missing = write_teacher_run([teacher_record(PE, RIGHT)])  # 16 tasks x 4 slots asked, 1 answered
        (missing.parent / "summary.json").write_text(json.dumps({"stopped_early": None, "models": [
            {"model": TEACHER, "outstanding_requests": [], "paid_unanswered": []}]}))
        r = self.build(missing)
        self.assertIn("missing", r.stderr)
        stopped = complete_teacher_run([teacher_record(PE, RIGHT)])
        (stopped.parent / "summary.json").write_text(json.dumps({"stopped_early": "budget", "models": []}))
        self.assertIn("stopped early", self.build(stopped).stderr)
        r = self.build(missing, "--allow-partial")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(json.loads(self.man.read_text())["summary"]["sources"][0]["partial"])

    def test_zero_rows_never_overwrite_and_outputs_appear_together(self):
        good = complete_teacher_run([teacher_record(PE, RIGHT), teacher_record("popcount8", F["popcount8"]["right"])])
        self.assertEqual(self.build(good).returncode, 0)
        before = self.out.read_bytes(), self.man.read_bytes()
        failing = complete_teacher_run([teacher_record(PE, F[PE]["wrong"])])
        r = self.build(failing)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual((self.out.read_bytes(), self.man.read_bytes()), before, "zero rows left the outputs alone")
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), ["manifest.json", "rows.jsonl"])


class TrainOverrides(unittest.TestCase):
    def test_the_builder_prints_the_overrides_and_refuses_under_one_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, man = Path(tmp) / "r.jsonl", Path(tmp) / "m.json"
            teacher = complete_teacher_run([teacher_record(PE, RIGHT)])
            r = run_builder("--teacher-completions", teacher, "--out", out, "--manifest", man)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("fewer than 32 rows", r.stderr)
            self.assertFalse(out.exists() or man.exists())
            r = run_builder("--teacher-completions", teacher, "--out", out, "--manifest", man,
                            "--allow-under-one-step")
            self.assertEqual(r.returncode, 0, r.stderr)
            overrides = json.loads(man.read_text())["summary"]["train_overrides"]
            self.assertEqual(set(overrides), {"2_passes", "3_passes"})
            self.assertIn("--output_dir={run}/sft", overrides["2_passes"])
            sized = build_sft_rows.train_overrides(train_intake.sizing(1000, build_sft_rows.ROWS_PER_STEP))
            self.assertEqual(sized["2_passes"], "--max_steps=62 --save_steps=62 --output_dir={run}/sft")
            for value in [*overrides.values(), *sized.values()]:  # one merged save, at the last step
                steps = re.search(r"--max_steps=(\d+) --save_steps=(\d+)", value)
                self.assertIsNotNone(steps, value)
                self.assertEqual(steps.group(1), steps.group(2))
            self.assertIn(overrides["2_passes"], r.stdout.splitlines()[-1])


class Sizing(unittest.TestCase):
    def test_steps_and_saves(self):
        s = train_intake.sizing(1000, 64)
        self.assertEqual(s["steps_per_pass"], 15)
        self.assertEqual((s["2_passes"]["max_steps"], s["2_passes"]["save_steps"], s["2_passes"]["saves"]), (30, 4, 7))
        self.assertEqual((s["3_passes"]["max_steps"], s["3_passes"]["save_steps"], s["3_passes"]["saves"]), (45, 6, 7))
        for rows in range(64 * 21, 64 * 400, 37):  # from 21 steps a pass: 42 steps at 2 passes
            for p in ("2_passes", "3_passes"):
                self.assertIn(train_intake.sizing(rows, 64)[p]["saves"], range(6, 9), rows)
        self.assertEqual(train_intake.sizing(64 * 3, 64)["2_passes"]["saves"], 6)
        self.assertIn("warning", train_intake.sizing(10, 64))


def yaml_top(path: Path) -> dict:
    return {m.group(1): m.group(2).split("#")[0].strip()
            for m in re.finditer(r"^([A-Za-z_][A-Za-z0-9_]*):[ \t]*([^\n]*)$", path.read_text(), re.M)}


def yaml_list(path: Path, key: str) -> list:
    lines = path.read_text().splitlines()
    out = []
    for line in lines[lines.index(f"{key}:") + 1:]:
        if not line.startswith("- "):
            break
        out.append(line[2:].split("#")[0].strip())
    return out


class Configs(unittest.TestCase):
    CONFIGS = sorted((ROOT / "configs").glob("*.yaml"))
    GRPO_LORA = ROOT / "configs" / "offline-grpo-lightning-verilog-real-lora.yaml"
    SFT_LORA = ROOT / "configs" / "sft-lightning-verilog-lora.yaml"

    def test_no_stale_or_dev_set_text(self):
        for cfg in self.CONFIGS:
            text = cfg.read_text().lower()
            for bad in ("development set", "dev set", "development verilog", "16 prompts", "16 train prompts",
                        "\u2014"):
                with self.subTest(config=cfg.name, bad=bad):
                    self.assertNotIn(bad, text)

    def test_outputs_on_external_scratch(self):
        for cfg in self.CONFIGS:
            out = Path(yaml_top(cfg)["output_dir"])
            with self.subTest(config=cfg.name):
                self.assertTrue(out.is_absolute())
                self.assertFalse(str(out).startswith(str(ROOT.parent.parent)))

    def test_lora_configs_hold_nothing_back(self):
        for cfg in (self.GRPO_LORA, self.SFT_LORA, ROOT / "configs" / "offline-grpo-lightning-verilog-smoke.yaml"):
            with self.subTest(config=cfg.name):
                self.assertNotIn("test_size", yaml_top(cfg))

    def test_sft_mirrors_grpo_lora_layout(self):
        g, s = yaml_top(self.GRPO_LORA), yaml_top(self.SFT_LORA)
        # GRPO starts from a merged SFT checkpoint (a new run from its weights), SFT from the release.
        self.assertEqual(s["model_name_or_path"], "nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16")
        self.assertNotIn("resume_from_checkpoint", g)
        # 16k completions plus the prompt fit both
        self.assertEqual((int(g["max_completion_length"]), int(g["max_prompt_length"])), (16384, 1024))
        self.assertGreaterEqual(int(s["max_length"]), 16384 + 1024 + 64)
        for key in ("expert_parallel_size", "use_peft", "lora_r", "lora_alpha", "moe_balancing", "pad_token"):
            with self.subTest(key=key):
                self.assertEqual(s[key], g[key])
        self.assertEqual(yaml_list(self.SFT_LORA, "lora_target_modules"),
                         yaml_list(self.GRPO_LORA, "lora_target_modules"))
        self.assertEqual((s["train_on_completions_only"], s["conversation_field"]), ("true", "prompt"))
        self.assertEqual(s["assistant_message_template"], '"<|im_start|>assistant\\n<think></think>"')
        # 2 x H200 with ep2 (one EP group filling the node): rows a step = 1 x accumulation x 2 ranks
        self.assertEqual((s["expert_parallel_size"], g["expert_parallel_size"]), ("2", "2"))
        self.assertEqual(int(s["gradient_accumulation_steps"]) * 2, build_sft_rows.ROWS_PER_STEP)
        self.assertEqual(int(g["gradient_accumulation_steps"]) * 2, build_offline_grpo.ROWS_PER_STEP)
        smoke = ROOT / "configs" / "offline-grpo-lightning-verilog-smoke.yaml"
        self.assertEqual(yaml_top(smoke)["expert_parallel_size"], "2")
        for cfg in (self.SFT_LORA, self.GRPO_LORA, smoke):
            text = cfg.read_text()
            with self.subTest(config=cfg.name):
                self.assertIn("--nproc_per_node=2", text)
                self.assertNotIn("--nproc_per_node=8", text)

    def test_sft_saves_one_merged_model_to_the_run_directory_the_plan_names(self):
        s = yaml_top(self.SFT_LORA)
        # nemotron_h expert LoRA folds only at save time: one merged (~59 GiB) save, at the end
        self.assertEqual((s["merge_expert_lora_on_save"], s["save_total_limit"]), ("true", "1"))
        self.assertTrue(s["output_dir"].startswith("/vol/"), "on the Modal volume, which outlives the container")
        self.assertIn("--output_dir={run}", self.SFT_LORA.read_text())
        self.assertNotIn("/scratch", s["output_dir"])

    def test_smoke_has_a_kl_step(self):
        smoke = (ROOT / "configs" / "offline-grpo-lightning-verilog-smoke.yaml").read_text()
        self.assertIn("--kl_beta=0.05 --max_steps=3 --warmup_steps=0", smoke)


class NebiusCanonical(unittest.TestCase):
    """The intake derives a Nebius answer's canonicality from its ids with the pinned tokenizer (Astra, builder round
    5: a record's emitted_canonical flag alone once made a non-canonical answer a base row)."""

    TOKENIZER = Path.home() / "Documents" / "halo-entry" / "lightning-tokenizer" / "tokenizer.json"

    def setUp(self):
        try:
            import tokenizers  # noqa: F401, PLC0415 - run this class with the venv that has tokenizers
        except ImportError:
            self.skipTest("tokenizers is not installed in this Python (run with venv-tok)")
        if not self.TOKENIZER.is_file():
            self.skipTest(f"no pinned tokenizer at {self.TOKENIZER}")
        for name, value in (("nebius_tokenizer_path", self.TOKENIZER), ("_nebius_tokenizer", [])):
            p = patch.object(train_intake, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_canonicality_comes_from_the_ids(self):
        import tokenizers  # noqa: PLC0415
        tok = tokenizers.Tokenizer.from_file(str(self.TOKENIZER))
        text = "module counter(input clk);"
        canonical = tok.encode(text, add_special_tokens=False).ids
        split = tok.encode(text[:3], add_special_tokens=False).ids + tok.encode(text[3:], add_special_tokens=False).ids
        self.assertNotEqual(split, canonical)
        self.assertEqual(tok.decode(split, skip_special_tokens=False), text)
        self.assertTrue(REAL_NEBIUS_IDS_CANONICAL({"completion_token_ids": canonical + [11], "emitted_text": text}))
        self.assertFalse(REAL_NEBIUS_IDS_CANONICAL({"completion_token_ids": split + [11], "emitted_text": text}))
        other = tok.encode("unrelated", add_special_tokens=False).ids  # Astra round 6: ids that are not the text
        with self.assertRaisesRegex(SystemExit, "do not decode to its emitted_text"):
            REAL_NEBIUS_IDS_CANONICAL({"completion_token_ids": other + [11], "emitted_text": text})
        with self.assertRaisesRegex(SystemExit, "outside the pinned tokenizer's vocabulary"):  # decode would skip it
            REAL_NEBIUS_IDS_CANONICAL({"completion_token_ids": canonical + [10**7, 11], "emitted_text": text})

    def test_the_pinned_tokenizer_is_required(self):
        with patch.object(train_intake, "nebius_tokenizer_path", None), \
                self.assertRaisesRegex(SystemExit, "--nebius-tokenizer"):
            REAL_NEBIUS_IDS_CANONICAL({"completion_token_ids": [1, 11]})
        other = Path(tempfile.mkdtemp()) / "tokenizer.json"
        other.write_text("{}")
        with patch.object(train_intake, "nebius_tokenizer_path", other), \
                self.assertRaisesRegex(SystemExit, "not the pinned tokenizer"):
            REAL_NEBIUS_IDS_CANONICAL({"completion_token_ids": [1, 11]})


LESSON = "You write Verilog.\nDeclare each port once.\n"


def lesson_settings(n, text=LESSON, **over):
    fields = {"system_prompt": text, "system_prompt_sha256": train_intake.system_prompt_sha256(text),
              "system_prompt_use": train_intake.SYSTEM_PROMPT_USE, **over}
    return nebius_settings_for(n=n, **fields)


class ContextDistill(unittest.TestCase):
    """A base-nebius run sampled with a system prompt (nebius_lightning.py --system-file, owner 8 Dec): read only with
    the same text (--sampling-system-file), every other pairing refused; rows never carry the prompt; with
    --per-prompt-cap 1 the shortest passing answer is kept; an answer that names the prompt is skipped."""

    def record(self, answer, index, length, plan="Plan.\n"):
        return nebius_record(PC, plan, "\n\n" + answer, [5, 6, 7], list(range(40, 40 + length)) + [11], index)

    def run_of(self, records, settings=None):
        return write_nebius_run(records, n=len(records), settings=settings or lesson_settings(len(records)))

    def test_shortest_passing_answer_is_kept_and_the_row_has_no_system_turn(self):
        path = self.run_of([self.record(PC_RIGHT, 0, 30), self.record(PC_RIGHT, 1, 12),
                            self.record(PC_REDECLARED, 2, 5)])
        rows, picked, _, intakes = build_sft_rows.build(path, False, thinking=True, per_prompt_cap=1,
                                                        sampling_system=LESSON)
        self.assertEqual([(x["completion_id"], x["trace_tokens"]) for x in picked], [(f"{PC}/{train_intake.NEBIUS_MODEL}/s1", 13)])
        self.assertEqual([m["role"] for m in rows[0]["prompt"]], ["user", "assistant"])
        self.assertEqual(rows[0]["prompt"][:1], task_messages(load_taskset("hand-train").get(PC)))
        self.assertNotIn(LESSON.strip(), json.dumps(rows))
        run = intakes[0].run
        self.assertEqual((run["sampling_system_prompt"], run["sampling_system_prompt_sha256"],
                          run["sampling_system_prompt_use"]),
                         (LESSON, train_intake.system_prompt_sha256(LESSON), train_intake.SYSTEM_PROMPT_USE))
        self.assertEqual(run["lesson_mentions_skipped"]["count"], 0)

    def test_every_mismatched_pairing_is_refused(self):
        lesson_run = self.run_of([self.record(PC_RIGHT, 0, 10)])
        plain_run = write_nebius_run([self.record(PC_RIGHT, 0, 10)], n=1)
        cases = [(lesson_run, None, "sampled with a system prompt"),
                 (plain_run, LESSON, "sampled without a system prompt"),
                 (lesson_run, LESSON + "x", "is not the --sampling-system-file text")]
        for path, given, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(SystemExit, message):
                build_sft_rows.build(path, False, thinking=True, per_prompt_cap=1, sampling_system=given)

    def test_recorded_fields_must_agree_with_each_other(self):
        bad = [lesson_settings(1, system_prompt="other text"),  # text changed, sha kept
               lesson_settings(1, system_prompt_use="anything"),
               lesson_settings(1, system_prompt=""),
               {k: v for k, v in lesson_settings(1).items() if k != "system_prompt"},  # sha alone
               lesson_settings(1, origin="base")]
        for settings in bad:
            with self.subTest(settings={k: settings.get(k) for k in train_intake.SYSTEM_PROMPT_KEYS + ("origin",)}):
                path = self.run_of([self.record(PC_RIGHT, 0, 10)], settings)
                with self.assertRaises(SystemExit):
                    build_sft_rows.build(path, False, thinking=True, per_prompt_cap=1, sampling_system=LESSON)

    def test_not_with_repair_rows(self):
        path = self.run_of([self.record(PC_REDECLARED, 0, 10)])
        with self.assertRaisesRegex(SystemExit, "--repair-failed"):
            build_sft_rows.build(path, False, thinking=True, per_prompt_cap=1, repair_failed=True,
                                 sampling_system=LESSON)

    def test_an_answer_that_names_the_prompt_is_skipped_for_the_next_pass(self):
        path = self.run_of([self.record(PC_RIGHT, 0, 8, plan="The system prompt says declare once.\n"),
                            self.record(PC_RIGHT, 1, 20)])
        _, picked, _, intakes = build_sft_rows.build(path, False, thinking=True, per_prompt_cap=1,
                                                     sampling_system=LESSON)
        self.assertEqual([x["sample_index"] if "sample_index" in x else x["completion_id"][-2:] for x in picked],
                         ["s1"])
        skipped = intakes[0].run["lesson_mentions_skipped"]
        self.assertEqual((skipped["count"], skipped["completion_ids"]), (1, [f"{PC}/{train_intake.NEBIUS_MODEL}/s0"]))
        for text, hit in (("as instructed, one port list", True), ("We are told to be brief", True),
                          ("the transition table first", False), ("declare each port once", False)):
            self.assertEqual(build_sft_rows.mentions_lesson({"reasoning": text}), hit, text)

    def test_a_reasoning_that_quotes_eight_words_of_the_prompt_is_skipped(self):
        lesson = "Inside the clocked block every right hand side reads the values from before this edge.\n"
        quoted = "Remember: every right hand side reads the values from before this edge, so use next.\n"
        near = "Every right hand side reads old values here.\n"  # seven words in a row at most: kept
        path = self.run_of([self.record(PC_RIGHT, 0, 6, plan=quoted), self.record(PC_RIGHT, 1, 9, plan=near),
                            self.record(PC_RIGHT, 2, 30)], lesson_settings(3, text=lesson))
        _, picked, _, intakes = build_sft_rows.build(path, False, thinking=True, per_prompt_cap=1,
                                                     sampling_system=lesson)
        self.assertEqual([x["completion_id"][-2:] for x in picked], ["s1"])
        skipped = intakes[0].run["lesson_mentions_skipped"]
        self.assertEqual((skipped["count"], skipped["of_passes"], skipped["by_kind"]), (1, 3, {"quote": 1}))

    def test_a_plain_run_still_builds_without_the_flag(self):
        path = write_nebius_run([self.record(PC_RIGHT, 0, 10)], n=1)
        _, picked, _, intakes = build_sft_rows.build(path, False, thinking=True, per_prompt_cap=1)
        self.assertEqual(len(picked), 1)
        self.assertNotIn("sampling_system_prompt", intakes[0].run)


REAL_NEBIUS_IDS_CANONICAL = train_intake.nebius_ids_canonical
_CANONICAL = patch.object(train_intake, "nebius_ids_canonical", lambda record: record["emitted_canonical"] is True)


def setUpModule():
    # The fixtures' sampled ids are made up: their canonicality is the record's flag here.
    # NebiusCanonical (test_train_arms) runs the real check on the pinned tokenizer.
    _CANONICAL.start()


def tearDownModule():
    _CANONICAL.stop()


if __name__ == "__main__":
    unittest.main()
