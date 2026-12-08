"""Bench strength: sequential benches tell synchronous from asynchronous reset, and FSM benches observe every
transition's destination.
Run: python3 -m unittest discover -s tests -v (needs Icarus Verilog)"""

import collections
import dataclasses
import itertools
import json
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import gen_bench  # noqa: E402
import score  # noqa: E402
import tasksets  # noqa: E402
from vgen import ctrl  # noqa: E402
from vgen.families import FAMILIES, build_item, draw_params, randfsm  # noqa: E402
from vgen.items import STATE_OUTPUTS, async_reset_design, item_rng, port_lines, render_files, required_designs  # noqa: E402
from vgen.items import write_dir  # noqa: E402

EXPECTED_SEQ = ("counter", "debounce", "fourphase", "handshake", "lfsr", "lifo", "lockarb", "oneshot", "pwm", "randfsm",
                "rrarb", "seqdetect", "shiftreg", "syncfifo", "traffic", "vending")
# Two committed official FSM items at 0b63d4ba whose benches let single-destination substitutions through (4 and 1),
# as (state, input, new destination).
WEAK_FSM_DIR = ROOT / "tests" / "fixtures" / "weak-fsm"  # immutable copies; regeneration never touches them
KNOWN_SURVIVORS = {
    "04d7fe7e34dd2ffc": [(3, 0, 0), (3, 3, 1), (5, 3, 1), (5, 3, 2)],
    "d492ba445bd9b629": [(2, 0, 1)],
}
WEAK_FSMS = {
    "04d7fe7e34dd2ffc": {
        "next": [[1, 4, 1, 0], [1, 1, 0, 1], [4, 4, 2, 1], [1, 2, 3, 2], [3, 1, 5, 3], [5, 1, 3, 5]],
        "nin": 2, "nout": 1, "out": [1, 1, 1, 0, 1, 1], "reset_low": False, "states": 6,
    },
    "d492ba445bd9b629": {
        "next": [[0, 0, 0, 5], [1, 3, 5, 5], [2, 3, 0, 4], [2, 0, 5, 4], [2, 1, 3, 0], [3, 1, 2, 0]],
        "nin": 2, "nout": 1, "out": [0, 1, 1, 1, 1, 1], "reset_low": True, "states": 6,
    },
}


def item_of(family: str, index: int, region: str = "eval"):
    fam = FAMILIES[family]
    p = draw_params(fam, item_rng("bench-test", 7, index, "params"), region)
    return build_item(fam, p, item_rng("bench-test", 7, index, "surface"), item_rng("bench-test", 7, index, "stimulus"))


SEQ_FAMILIES = tuple(name for name, fam in FAMILIES.items()
                     if item_of(name, 0, "eval" if fam.HELDOUT else "train").kind == "seq")


def item_with_reset(family: str, reset_low: bool):
    """The first test draw of ``family`` with that reset polarity."""
    fam = FAMILIES[family]
    for index in range(200):
        p = draw_params(fam, item_rng("bench-test", 7, index, "params"), "eval" if fam.HELDOUT else "train")
        if p["reset_low"] == reset_low:
            return build_item(fam, p, item_rng("bench-test", 7, index, "surface"),
                              item_rng("bench-test", 7, index, "stimulus"))
    raise AssertionError(f"{family}: no draw with reset_low={reset_low}")


def ceiling_from_hex(hex_text: str, item) -> int:
    """The most frequent expected output word, read back from vectors.hex: the low output bits of each line."""
    ow = sum(w for _, w in item.outputs)
    words = [int(line, 16) & ((1 << ow) - 1) for line in hex_text.split()]
    return max(words.count(w) for w in set(words))


def mealy_design(item) -> str:
    """The reference behind a wrapper that flips the lowest output bit while the non-reset inputs differ from their
    value at the latest rising edge."""
    core = f"{item.module}_core"
    body = re.sub(rf"\bmodule\s+{item.module}\b", f"module {core}", item.ref, count=1)
    data = [(n, w) for n, w in item.inputs if n != item.reset[0]]
    iw = sum(w for _, w in data)
    cat = "{" + ", ".join(n for n, _ in data) + "}"
    wires = "".join(f"  wire {f'[{w - 1}:0] ' if w > 1 else ''}c_{n};\n" for n, w in item.outputs)
    conns = ", ".join([".clk(clk)"] + [f".{n}({n})" for n, _ in item.inputs] + [f".{n}(c_{n})" for n, _ in item.outputs])
    (first, fw), *rest = item.outputs
    flip = f"{{c_{first}[{fw - 1}:1], c_{first}[0] ^ moved}}" if fw > 1 else f"c_{first} ^ moved"
    assigns = f"  assign {first} = {flip};\n" + "".join(f"  assign {n} = c_{n};\n" for n, _ in rest)
    return (f"{body}\nmodule {item.module} (\n{port_lines('seq', item.inputs, item.outputs)}\n);\n{wires}"
            f"  {core} u_core ({conns});\n  reg [{iw - 1}:0] in_q;\n  always @(posedge clk) in_q <= {cat};\n"
            f"  wire moved = in_q != {cat};\n{assigns}endmodule\n")


def fsm_plan(item_dir: Path, params: dict) -> list:
    """[(reset_active, input)] read back from a committed FSM item's vectors.hex (the pulse marker bit ignored)."""
    meta = json.loads((item_dir / "meta.json").read_text())
    iw = sum(p["width"] for p in meta["inputs"])
    ow = sum(p["width"] for p in meta["outputs"])
    on = 0 if params["reset_low"] else 1
    plan = []
    for line in (item_dir / "vectors.hex").read_text().split():
        ins = (int(line, 16) & ((1 << (iw + ow)) - 1)) >> ow
        plan.append((int((ins >> (iw - 1)) == on), ins & ((1 << (iw - 1)) - 1)))
    return plan


def committed_fsm_items():
    """The two weak randfsm items of the retired eval-seed2 draw, copied byte for byte from commit 0b63d4ba."""
    for d in sorted(WEAK_FSM_DIR.iterdir()):
        yield d, json.loads((d / "item.json").read_text())["params"]


def simulate(nxt, out, plan) -> list:
    """Outputs after each edge of ``plan`` ([(reset_active, input)]), written here apart from randfsm.golden_run."""
    st, res = 0, []
    for reset, a in plan:
        st = 0 if reset else nxt[st][a]
        res.append(out[st])
    return res


def shortest_difference(nxt_a, nxt_b, out, na, depth=10):
    """The shortest input word after reset on which the two tables end with different outputs, by trying every word
    in order of length; None if none up to ``depth``."""
    for n in range(1, depth + 1):
        for word in itertools.product(range(na), repeat=n):
            sa = sb = 0
            for a in word:
                sa, sb = nxt_a[sa][a], nxt_b[sb][a]
            if out[sa] != out[sb]:
                return list(word)
    return None


def table_and_plan(item):
    """An FSM item's table (randfsm params, or the control machine with packed words) and its bench as
    [(reset_active, input word)]."""
    fam = FAMILIES[item.family]
    rst, on = item.reset[0], item.reset[1]
    ins = [(n, w) for n, w in item.inputs if n != rst]
    if item.family == "randfsm":
        fsm = item.params
    else:
        m = fam.machine(item.params)
        fsm = {"states": len(m["keys"]), "nin": sum(w for _, w in ins), "nout": 1, "next": m["next"], "out": m["out"]}
    plan = [(int(i[rst] == on), ctrl.pack(ins, i)) for i, _ in item.vectors]
    return fsm, plan


class ResetKind(unittest.TestCase):
    def test_sequential_families_are_all_covered(self):
        # Derived from the registry by building one item each; the list pins that none is dropped unnoticed.
        self.assertEqual(sorted(SEQ_FAMILIES), sorted(EXPECTED_SEQ))

    def test_async_reset_fails_every_generated_sequential_family_at_both_polarities(self):
        for name in SEQ_FAMILIES:
            for reset_low in (False, True):
                with self.subTest(family=name, reset_low=reset_low):
                    item = item_with_reset(name, reset_low)
                    self.assertEqual(item.reset, (item.inputs[0][0], 0 if reset_low else 1, "sync"))
                    wrong = async_reset_design(item)
                    with tempfile.TemporaryDirectory() as tmp:
                        write_dir(Path(tmp) / "new", render_files(item, item.vectors))
                        old = dataclasses.replace(item, reset=None, moore=False)
                        write_dir(Path(tmp) / "old", render_files(old, old.vectors))
                        self.assertEqual(score.score(str(Path(tmp) / "new"), item.ref)["reward"], 1.0)
                        v = score.score(str(Path(tmp) / "new"), wrong)
                        self.assertEqual(v["status"], "ran")
                        self.assertLess(v["passed"], v["total"])
                        # The bench without the pulse cannot see the difference: that is what the pulse adds.
                        if name == "counter":
                            self.assertEqual(score.score(str(Path(tmp) / "old"), wrong)["reward"], 1.0)

    def test_every_sequential_spec_states_state_only_outputs(self):
        for name in SEQ_FAMILIES:
            for reset_low in (False, True):
                item = item_with_reset(name, reset_low)
                with self.subTest(family=name, reset_low=reset_low):
                    self.assertTrue(item.moore)
                    if name != "randfsm":  # its three phrasings say it in their own words
                        self.assertIn(STATE_OUTPUTS, item.spec)
        with self.assertRaisesRegex(ValueError, "output-stability"):
            required_designs(dataclasses.replace(item_of("counter", 0, "train"), moore=False))

    def test_missing_reset_metadata_raises(self):
        item = item_of("counter", 0, "train")
        with self.assertRaisesRegex(ValueError, "reset metadata"):
            required_designs(dataclasses.replace(item, reset=None))
        with tempfile.TemporaryDirectory() as tmp:
            golden = Path(tmp) / "golden.py"
            golden.write_text('NAME = "t"\nFAMILY = "t"\nKIND = "seq"\nINPUTS = [("d", 1)]\nOUTPUTS = [("q", 1)]\n'
                              "def batches():\n    return []\n")
            with self.assertRaisesRegex(SystemExit, "lacks RESET"):
                gen_bench.load_golden(Path(tmp))

    def test_moore_outputs_must_hold_while_inputs_change(self):
        # A Mealy variant that is right whenever the inputs equal those of the latest edge, and wrong once they change
        # before the next edge: the old probe recorded the outputs after the change, so it passed.
        for name in SEQ_FAMILIES:
            with self.subTest(family=name):
                item = item_with_reset(name, False)
                self.assertTrue(item.moore)
                mealy = mealy_design(item)
                with tempfile.TemporaryDirectory() as tmp:
                    write_dir(Path(tmp) / "new", render_files(item, item.vectors))
                    write_dir(Path(tmp) / "old", render_files(dataclasses.replace(item, moore=False), item.vectors))
                    self.assertEqual(score.score(str(Path(tmp) / "new"), item.ref)["reward"], 1.0)
                    self.assertEqual(score.score(str(Path(tmp) / "old"), mealy)["reward"], 1.0)
                    v = score.score(str(Path(tmp) / "new"), mealy)
                    self.assertEqual(v["status"], "ran")
                    self.assertLess(v["passed"], v["total"])

    def test_async_reset_fails_every_hand_sequential_task(self):
        for task in tasksets.hand_splits()["train"] + tasksets.hand_splits()["heldout"]:
            meta = json.loads((ROOT / "tasks" / task / "meta.json").read_text())
            if meta["kind"] != "seq":
                continue
            with self.subTest(task=task):
                self.assertEqual(meta.get("reset"), {"port": "rst", "active": 1, "kind": "sync"})
                ref = (ROOT / "tasks" / task / "ref.v").read_text()
                wrong, n = re.subn(r"always @\(posedge clk\)", "always @(posedge clk or posedge rst)", ref)
                self.assertGreater(n, 0)
                v = score.score(task, wrong)
                self.assertEqual(v["status"], "ran")
                self.assertLess(v["passed"], v["total"])

    def test_reset_pulse_leaves_check_count_and_ceiling_alone(self):
        for name in SEQ_FAMILIES:
            with self.subTest(family=name):
                item = item_with_reset(name, False)
                with_pulse = render_files(item, item.vectors)
                without = render_files(dataclasses.replace(item, reset=None, moore=False), item.vectors)
                for files in (with_pulse, without):
                    meta = json.loads(files["meta.json"])
                    self.assertEqual(meta["checks"], len(item.vectors))
                    self.assertEqual(meta["constant_ceiling_checks"], ceiling_from_hex(files["vectors.hex"], item))


class FsmDestinations(unittest.TestCase):
    def test_substitution_harness(self):
        # At 0b63d4ba the committed benches of these items let 4 and 1 substitutions through (replayed by hand).
        self.assertEqual(len(list(randfsm.substitutions(WEAK_FSMS["04d7fe7e34dd2ffc"]))), 6 * 4 * 5)
        p = WEAK_FSMS["04d7fe7e34dd2ffc"]
        bad = randfsm.substituted(p, 3, 0, 0)  # S3 on 00 goes to S0 instead of S1
        self.assertIsNotNone(randfsm.distinguishing_word(p, bad))

    def test_new_benches_kill_every_substitution_of_the_weak_items(self):
        for item_id, p in WEAK_FSMS.items():
            for seed in range(5):
                with self.subTest(item=item_id, seed=seed):
                    item = build_item(randfsm, p, random.Random(seed), random.Random(seed))
                    for vectors in (item.vectors, item.big_vectors):
                        plan = [(int(ins[item.inputs[0][0]] == item.reset[1]), ins[item.inputs[1][0]])
                                for ins, _ in vectors]
                        self.assertEqual(randfsm.surviving_substitutions(p, plan), [])

    def test_fresh_draws_kill_every_substitution(self):
        for index in range(60):
            item = item_of("randfsm", index)
            plan = [(int(ins[item.inputs[0][0]] == item.reset[1]), ins[item.inputs[1][0]]) for ins, _ in item.vectors]
            self.assertEqual(randfsm.surviving_substitutions(item.params, plan), [], item.params)

    def test_weak_fsm_fixtures_let_through_only_the_known_substitutions(self):
        seen = set()
        for d, p in committed_fsm_items():
            seen.add(d.name)
            with self.subTest(item=d.name):
                self.assertEqual(randfsm.surviving_substitutions(p, fsm_plan(d, p)), KNOWN_SURVIVORS.get(d.name, []))
        self.assertLessEqual(set(KNOWN_SURVIVORS), seen)

    def test_known_survivors_checked_by_an_independent_simulator(self):
        for item_id, subs in KNOWN_SURVIVORS.items():
            p = WEAK_FSMS[item_id]
            plan = fsm_plan(WEAK_FSM_DIR / item_id, p)
            for q, a, t in subs:
                with self.subTest(item=item_id, sub=(q, a, t)):
                    other = [row[:] for row in p["next"]]
                    other[q][a] = t
                    self.assertEqual(simulate(p["next"], p["out"], plan), simulate(other, p["out"], plan))
                    word = shortest_difference(p["next"], other, p["out"], 1 << p["nin"])
                    self.assertIsNotNone(word, "the substitution changes behaviour")
                    run = [(1, 0)] + [(0, b) for b in word]
                    self.assertNotEqual(simulate(p["next"], p["out"], run)[-1], simulate(other, p["out"], run)[-1])

    def test_substitution_mutants_agree_with_icarus(self):
        # The Python replay agrees with the simulator on the old fixtures: the known survivors pass their bench, and
        # the substitutions the replay says are caught fail it.
        simulated = 0
        for item_id, subs in KNOWN_SURVIVORS.items():
            d, p = WEAK_FSM_DIR / item_id, WEAK_FSMS[item_id]
            meta = json.loads((d / "meta.json").read_text())
            ports = (meta["inputs"][0]["name"], meta["inputs"][1]["name"], meta["outputs"][0]["name"])
            caught = [s for s in randfsm.substitutions(p) if s not in subs][:: 17][:4]
            for q, a, t in subs + caught:
                with self.subTest(item=item_id, sub=(q, a, t)):
                    v = score.score(str(d), randfsm.rtl(randfsm.substituted(p, q, a, t), meta["module"], ports))
                    self.assertEqual(v["status"], "ran")
                    self.assertEqual(v["passed"] == v["total"], (q, a, t) in subs)
                    simulated += 1
        self.assertEqual(simulated, sum(len(s) + 4 for s in KNOWN_SURVIVORS.values()))

    def test_every_behaviour_changing_edge_is_visited(self):
        # The walk aims for randfsm.COVER visits per edge but does not promise them; what every bench guarantees is
        # at least one visit of each edge whose change alters behaviour, since each such substitution must fail.
        cases = [item_of("randfsm", i) for i in range(10)]
        control = ("traffic", "vending", "handshake", "rrarb", "lockarb", "syncfifo", "lifo", "fourphase", "pwm")
        cases += [item_with_reset(name, low) for name in control for low in (False, True)]
        for item in cases:
            with self.subTest(family=item.family, params=item.params):
                fsm, plan = table_and_plan(item)
                visits = collections.Counter()
                st = 0
                for reset, a in plan:
                    if not reset:
                        visits[(st, a)] += 1
                    st = 0 if reset else fsm["next"][st][a]
                live = {(q, a) for q, a, _ in randfsm._live(fsm)}
                self.assertTrue(live)
                self.assertEqual({e for e in live if visits[e] == 0}, set())


if __name__ == "__main__":
    unittest.main()
