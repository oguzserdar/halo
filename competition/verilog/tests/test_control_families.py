"""The control families added on 6 Dec (rrarb, lockarb, syncfifo, lifo, fourphase, pwm): hand-computed traces of each
machine, their operations and regions, specs without a table, ctrl.minimal, and one full check_item per family.
Run: python3 -m unittest discover -s tests -v"""

import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from vgen import ctrl  # noqa: E402
from vgen.families import FAMILIES, OPERATION, SPLIT, _support, build_item, is_admissible  # noqa: E402
from vgen.items import check_item, identity, item_rng  # noqa: E402

NEW = {"rrarb": "round_robin_arbitration", "lockarb": "locked_priority_arbitration", "syncfifo": "fifo_flags",
       "lifo": "lifo_stack", "fourphase": "four_phase_handshake", "pwm": "pwm_generation"}
HELD_OPERATIONS = {"sequence_detect", "fsm_from_table", "debounce", "gray_code", "hamming_code", "abs_diff",
                   "constant_divide", "one_shot", "bit_field"}


def run(family: str, p: dict, words: list) -> list:
    """The output word after each edge, from reset, for the input words given."""
    fsm, s, out = FAMILIES[family].machine({**p, "reset_low": False}), 0, []
    for a in words:
        s = fsm["next"][s][a]
        out.append(fsm["out"][s])
    return out


RR = {"n": 3, "mode": "rotate", "idle": "clear", "order": "up", "start": "first", "out": "onehot"}
LOCK = {"n": 3, "prio": "low", "lock": "owner", "idle": "clear", "out": "onehot"}
FIFO = {"depth": 3, "at_full": "refuse", "at_empty": "refuse", "almost": 0, "count": True}
LIFO = {"depth": 2, "w": 1, "both": "replace", "count": False, "empty_top": "zero"}
FOUR = {"sync": 0, "setup": 0, "status": "busy", "queue": False}
PWM = {"w": 2, "period": 4, "align": "left", "active_low": False, "enable": False, "show_count": False}


def fifo_word(c, full, empty):
    return c << 2 | full << 1 | empty


class Traces(unittest.TestCase):
    def test_round_robin(self):
        self.assertEqual(run("rrarb", RR, [0b111, 0b111, 0b111, 0b101, 0b000, 0b100]), [1, 2, 4, 1, 0, 4])
        self.assertEqual(run("rrarb", {**RR, "mode": "hold"}, [0b111, 0b111, 0b110, 0b110, 0b000]), [1, 1, 2, 2, 0])
        self.assertEqual(run("rrarb", {**RR, "idle": "park"}, [0b001, 0b000, 0b010]), [1, 1, 2])
        self.assertEqual(run("rrarb", {**RR, "order": "down", "start": "last"}, [0b111] * 3), [4, 2, 1])
        # Index output: valid above a 2-bit index.
        self.assertEqual(run("rrarb", {**RR, "out": "index"}, [0b100, 0b000, 0b011]), [0b110, 0, 0b100])

    def test_locked_priority(self):
        words = [(0b100, 0), (0b101, 1), (0b001, 1), (0b011, 0), (0b010, 0), (0b000, 1)]
        packed = [r << 1 | k for r, k in words]
        self.assertEqual(run("lockarb", LOCK, packed), [4, 4, 1, 1, 2, 0])
        self.assertEqual(run("lockarb", {**LOCK, "lock": "always"}, packed), [4, 4, 4, 1, 2, 2])
        self.assertEqual(run("lockarb", {**LOCK, "prio": "high"}, [0b011 << 1]), [2])
        self.assertEqual(run("lockarb", {**LOCK, "idle": "park"}, [0b010 << 1, 0]), [2, 2])

    def test_fifo_flags(self):
        counts = [1, 2, 3, 3, 2, 1, 0, 0, 0, 1]
        want = [fifo_word(c, int(c == 3), int(c == 0)) for c in counts]
        self.assertEqual(run("syncfifo", FIFO, [2, 2, 2, 2, 3, 1, 1, 1, 1, 3]), want)
        counts = [1, 2, 3, 3, 2, 1, 0, 0]
        want = [fifo_word(c, int(c == 3), int(c == 0)) for c in counts]
        self.assertEqual(run("syncfifo", {**FIFO, "at_full": "pass", "at_empty": "pass"}, [2, 2, 2, 3, 1, 1, 1, 3]),
                         want)
        # Depth 4, margin 1, no count: (full, empty, almost full, almost empty) for counts 1, 2, 3, 4, 3.
        self.assertEqual(run("syncfifo", {**FIFO, "depth": 4, "almost": 1, "count": False}, [2, 2, 2, 2, 1]),
                         [0b0001, 0b0000, 0b0010, 0b1010, 0b0010])

    def test_lifo(self):
        # Input {push, pop, din}; output {top, empty, full}.
        self.assertEqual(run("lifo", LIFO, [0b101, 0b100, 0b101, 0b111, 0b010, 0b010, 0b010, 0b111]),
                         [0b100, 0b001, 0b001, 0b101, 0b100, 0b010, 0b010, 0b100])
        self.assertEqual(run("lifo", {**LIFO, "both": "pop_wins"}, [0b101, 0b111]), [0b100, 0b010])
        self.assertEqual(run("lifo", {**LIFO, "both": "push_wins"}, [0b101, 0b110]), [0b100, 0b001])
        # While empty, "last" shows the word the latest pop removed.
        self.assertEqual(run("lifo", {**LIFO, "empty_top": "last"}, [0b101, 0b010, 0b010, 0b100]),
                         [0b100, 0b110, 0b110, 0b000])
        # The count rides above the other outputs.
        self.assertEqual(run("lifo", {**LIFO, "count": True}, [0b101, 0b100]), [1 << 3 | 0b100, 2 << 3 | 0b001])

    def test_four_phase(self):
        trace = [(1, 0), (0, 0), (0, 1), (0, 1), (0, 0), (0, 0)]
        packed = [s << 1 | a for s, a in trace]
        self.assertEqual(run("fourphase", FOUR, packed), [3, 3, 1, 1, 0, 0])
        self.assertEqual(run("fourphase", {**FOUR, "status": "done"}, packed), [2, 2, 0, 0, 1, 0])
        self.assertEqual(run("fourphase", {**FOUR, "status": "none"}, packed), [1, 1, 0, 0, 0, 0])
        # One synchronizer flop: ack is acted on one edge late.
        self.assertEqual(run("fourphase", {**FOUR, "sync": 1}, [0b10, 0b01, 0b00, 0b00]), [3, 3, 1, 0])
        self.assertEqual(run("fourphase", {**FOUR, "setup": 1}, [0b10, 0b00]), [1, 3])
        # A start during a transfer is remembered only with queue.
        queued = [0b10, 0b11, 0b00, 0b00]
        self.assertEqual(run("fourphase", {**FOUR, "status": "none", "queue": True}, queued), [1, 0, 0, 1])
        self.assertEqual(run("fourphase", {**FOUR, "status": "none"}, queued), [1, 0, 0, 0])

    def test_pwm(self):
        self.assertEqual(run("pwm", PWM, [2] * 6), [1, 0, 0, 1, 1, 0])
        self.assertEqual(run("pwm", {**PWM, "align": "right"}, [1] * 4), [0, 0, 1, 0])
        self.assertEqual(run("pwm", {**PWM, "active_low": True}, [2] * 4), [0, 1, 1, 0])
        self.assertEqual(run("pwm", {**PWM, "period": 3}, [3] * 3), [1, 1, 1])
        # Input {duty, en}: en = 0 holds the counter and the output.
        self.assertEqual(run("pwm", {**PWM, "enable": True}, [2 << 1 | 1, 2 << 1, 2 << 1 | 1]), [1, 1, 0])
        self.assertEqual(run("pwm", {**PWM, "show_count": True}, [2, 2]), [1 << 1 | 1, 2 << 1])


class Families(unittest.TestCase):
    def test_each_new_family_has_its_own_train_operation(self):
        for name, op in NEW.items():
            with self.subTest(family=name):
                self.assertEqual(OPERATION[name], op)
                self.assertEqual(SPLIT[name], "train")
                self.assertNotIn(op, HELD_OPERATIONS)
                self.assertFalse(FAMILIES[name].HELDOUT)

    def test_regions_are_disjoint_and_every_draw_is_admissible_or_refused_by_rule(self):
        for name in NEW:
            with self.subTest(family=name):
                fam = FAMILIES[name]
                train = {identity(name, json.loads(s)) for s in _support(name, "train")}
                held = {identity(name, json.loads(s)) for s in _support(name, "eval")}
                self.assertFalse(train & held)
                kept = [json.loads(s) for s in _support(name, "train") if is_admissible(fam, json.loads(s))]
                self.assertGreater(len(kept), 30)
                for p in kept:
                    fsm = fam.machine(p)
                    na = len(fsm["next"][0])
                    self.assertLessEqual(len(fsm["keys"]) * na, ctrl.MAX_EDGES)

    def test_widened_families_keep_their_eval_region_and_old_train_identities(self):
        """satarith, shifter and vending widened their TRAIN region on 6 Dec: each eval region must be exactly the
        committed one (cdc46def), disjoint from the new train region, and every old train identity still drawable."""
        import importlib.util
        import subprocess
        from vgen import families as fams

        def support(family, region):
            found, prefix = set(), []
            while True:
                path = fams._Path(prefix)
                found.add(fams._canonical(family.draw(path, region)))
                open_at = [j for j, (i, n) in enumerate(zip(path.taken, path.sizes, strict=True)) if i + 1 < n]
                if not open_at:
                    return frozenset(found)
                j = open_at[-1]
                prefix = path.taken[:j] + [path.taken[j] + 1]

        for name in ("satarith", "shifter", "vending"):
            with self.subTest(family=name):
                src = subprocess.run(["git", "show", f"cdc46def:competition/verilog/vgen/families/{name}.py"],
                                     cwd=ROOT, capture_output=True, text=True, check=True).stdout
                spec = importlib.util.spec_from_loader(f"old_{name}", loader=None)
                old = importlib.util.module_from_spec(spec)
                exec(compile(src, f"old_{name}.py", "exec"), old.__dict__)
                new = FAMILIES[name]
                self.assertEqual(support(new, "eval"), support(old, "eval"))
                self.assertFalse(support(new, "train") & support(new, "eval"))
                self.assertLessEqual(support(old, "train"), support(new, "train"))

    def test_specs_describe_behaviour_and_never_show_a_table(self):
        for name in NEW:
            rng = random.Random(name)
            for i in range(6):
                p = FAMILIES[name].draw(rng, "train")
                if not is_admissible(FAMILIES[name], p):
                    continue
                with self.subTest(family=name, params=p):
                    spec = build_item(FAMILIES[name], p, random.Random(i), random.Random(i)).spec
                    self.assertIn("Example: just after reset", spec)
                    for word in ("S0", "S1", "state table", "next state", "| "):
                        self.assertNotIn(word, spec)


class Minimal(unittest.TestCase):
    def test_equivalent_states_merge_and_behaviour_is_kept(self):
        # States 1 and 2 are equivalent (same output, same successors); state 0 stays first.
        fsm = {"keys": ["a", "b", "c", "d"], "next": [[1, 2], [3, 0], [3, 0], [3, 3]], "out": [0, 1, 1, 0]}
        m = ctrl.minimal(fsm)
        self.assertEqual(m["keys"], ["a", "b", "d"])
        self.assertEqual(m["next"], [[1, 1], [2, 0], [2, 2]])
        self.assertEqual(m["out"], [0, 1, 0])
        rng = random.Random(3)
        for _ in range(20):
            words = [rng.randrange(2) for _ in range(12)]
            s, t, a, b = 0, 0, [], []
            for w in words:
                s, t = fsm["next"][s][w], m["next"][t][w]
                a.append(fsm["out"][s])
                b.append(m["out"][t])
            self.assertEqual(a, b)

    def test_a_minimal_machine_is_unchanged(self):
        fsm = {"keys": [0, 1], "next": [[1, 0], [0, 1]], "out": [0, 1]}
        self.assertEqual(ctrl.minimal(fsm), fsm)


class Checked(unittest.TestCase):
    def test_one_item_per_family_passes_every_check(self):
        for k, name in enumerate(NEW):
            fam = FAMILIES[name]
            rng = random.Random(k)
            p = fam.draw(rng, "train")
            while not is_admissible(fam, p):
                p = fam.draw(rng, "train")
            with self.subTest(family=name, params=p):
                item = build_item(fam, p, item_rng("ctrl-test", 1, k, "surface"), item_rng("ctrl-test", 1, k, "stim"))
                self.assertTrue(check_item(item), item.report.get("rejected"))
                self.assertGreaterEqual(len(item.report["mutants_killed"]), 5)


if __name__ == "__main__":
    unittest.main()
