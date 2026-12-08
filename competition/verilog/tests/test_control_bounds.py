"""Control-family machines stay small: the vending family with kept credit and a coin worth more than the price once
described an unbounded machine, and three generator workers grew to about 21 GB each enumerating it. Anything that
could run away if a guard broke runs in a child process with a deadline and a resident-memory limit.
Run: python3 -m unittest discover -s tests -v"""

import json
import random
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vgen import ctrl  # noqa: E402
from vgen.families import handshake, is_admissible, randfsm, vending  # noqa: E402

# The child's resident memory and wall time; the runaway grew by gigabytes in seconds.
CHILD_RSS_BYTES = 400 * 1024 * 1024
CHILD_SECONDS = 120
MAX_BLIND_READINGS = 20  # consecutive failed memory readings (2 s) before the child is stopped
# Reachable states per control family and region (generate.py region names), over every admissible draw.
STATES = {
    "traffic": {"train": (5, 13), "eval-params": (13, 19)},
    "vending": {"train": (6, 20), "eval-params": (11, 15)},
    "handshake": {"train": (3, 8), "eval-params": (9, 9)},
    "rrarb": {"train": (3, 8), "eval-params": (6, 10)},
    "lockarb": {"train": (3, 4), "eval-params": (5, 5)},
    "syncfifo": {"train": (3, 13), "eval-params": (14, 17)},
    "lifo": {"train": (5, 16), "eval-params": (9, 9)},
    "fourphase": {"train": (3, 20), "eval-params": (16, 20)},
    "pwm": {"train": (6, 15), "eval-params": (14, 14)},
}
CONTROL = tuple(STATES)

PLANNED = f"""
import json, sys
import generate
from vgen.families import FAMILIES, is_admissible
out = {{}}
for split in ("train", "eval-params"):
    for seed in range(1, 6):
        for _, name, params in generate.plan(split, seed, 600, generate.eligible(split)):
            if name in {CONTROL!r}:
                assert is_admissible(FAMILIES[name], params), (split, name, params)
                fsm = FAMILIES[name].machine(params)
                out.setdefault(f"{{name}}/{{split}}", []).append([len(fsm["keys"]), len(fsm["next"][0])])
print(json.dumps(out))
"""
LARGEST_BENCH = f"""
import json
from vgen import ctrl
from vgen.families import FAMILIES, _support, build_item, is_admissible
from vgen.items import item_rng
out = {{}}
for name in {CONTROL!r}:
    for region in ("train", "eval"):
        draws = [json.loads(s) for s in _support(name, region)]
        draws = [p for p in draws if is_admissible(FAMILIES[name], p)]
        p = max(draws, key=lambda p: (len(FAMILIES[name].machine(p)["keys"]), json.dumps(p, sort_keys=True)))
        item = build_item(FAMILIES[name], p, item_rng("bounds", 1, 0, "surface"), item_rng("bounds", 1, 0, "stim"))
        out[f"{{name}}/{{region}}"] = [len(item.vectors), len(item.big_vectors)]
# Every handshake identity of both regions, with the stimulus of several plan indices.
for region in ("train", "eval"):
    for s in _support("handshake", region):
        for i in range(3):
            p = json.loads(s)
            item = build_item(FAMILIES["handshake"], p, item_rng("bounds", 2, i, "surface"),
                              item_rng("bounds", 2, i, "stim"))
            out[f"handshake/{{region}}/{{s}}/{{i}}"] = [len(item.vectors), len(item.big_vectors)]
print(json.dumps(out))
"""
UNBOUNDED_VENDING = """
from vgen.families import vending
vending.machine({"price": 3, "coins": "125", "excess": "keep", "reset_low": False})
"""


def run_guarded(code: str) -> subprocess.CompletedProcess:
    """Run ``code`` in a child Python (same process group, so an outer memory watchdog still sees it); kill it past
    CHILD_SECONDS or CHILD_RSS_BYTES and fail the calling test."""
    child = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True)
    deadline, peak, blind = time.monotonic() + CHILD_SECONDS, 0, 0
    while child.poll() is None:
        reading = subprocess.run(["ps", "-o", "rss=", "-p", str(child.pid)], capture_output=True, text=True)
        if reading.returncode == 0 and reading.stdout.strip().isdigit():
            peak, blind = max(peak, int(reading.stdout.strip()) * 1024), 0
        elif child.poll() is None:
            blind += 1  # no reading for a live child is unknown, never zero
        if blind >= MAX_BLIND_READINGS:
            child.kill()
            child.communicate()
            raise AssertionError(f"child killed: {blind} consecutive memory readings failed")
        if peak > CHILD_RSS_BYTES or time.monotonic() > deadline:
            child.kill()
            child.communicate()
            raise AssertionError(f"child killed: {peak / 1e6:.0f} MB resident, limit {CHILD_RSS_BYTES / 1e6:.0f} MB "
                                 f"and {CHILD_SECONDS} s")
        time.sleep(0.1)
    stdout, stderr = child.communicate()
    return subprocess.CompletedProcess(child.args, child.returncode, stdout, stderr)


class ControlBounds(unittest.TestCase):
    def test_an_empty_memory_reading_is_unknown_not_zero(self):
        empty = subprocess.CompletedProcess(["ps"], 0, "", "")
        start = time.monotonic()
        with patch.object(subprocess, "run", return_value=empty), self.assertRaisesRegex(AssertionError,
                                                                                          "readings failed"):
            run_guarded("import time; time.sleep(60)")
        self.assertLess(time.monotonic() - start, 30)

    def test_a_growing_machine_stops_at_the_edge_budget(self):
        # A finite sentinel past the cutoff: if the budget check broke, enumeration would still end.
        sentinel = 4 * ctrl.MAX_EDGES
        with self.assertRaisesRegex(ValueError, "no bench within"):
            ctrl.machine([0], lambda s, a: min(s + 1, sentinel), lambda s: 0, 1)
        fsm = ctrl.machine([0], lambda s, a: min(s + 1, 49), lambda s: 0, 1)
        self.assertEqual(len(fsm["keys"]), 50)

    def test_kept_credit_with_a_coin_above_the_price_is_refused(self):
        self.assertFalse(is_admissible(vending, {"price": 3, "coins": "125", "excess": "keep", "reset_low": False}))
        r = run_guarded(UNBOUNDED_VENDING)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no bench within", r.stderr)

    def test_every_planned_control_machine_is_within_its_region(self):
        r = run_guarded(PLANNED)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        sizes = json.loads(r.stdout)
        for name, regions in STATES.items():
            for split, (low, high) in regions.items():
                with self.subTest(family=name, split=split):
                    built = sizes.get(f"{name}/{split}", [])
                    self.assertGreater(len(built), 0, "no machine of this family was planned for this split")
                    for states, words in built:
                        self.assertTrue(low <= states <= high, (states, low, high))
                        self.assertLessEqual(states * words, ctrl.MAX_EDGES)
                        self.assertLessEqual(states * words * (states - 1), ctrl.MAX_SUBSTITUTIONS)

    def test_the_largest_machine_of_each_family_and_every_handshake_draw_fit(self):
        r = run_guarded(LARGEST_BENCH)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        benches = json.loads(r.stdout)
        # The largest per family and region, and every handshake draw.
        self.assertEqual(len(benches), 2 * len(CONTROL) + 3 * (12 + 2))
        for key, sizes in benches.items():
            with self.subTest(case=key):
                checks, big = sizes
                self.assertLessEqual(checks, ctrl.MAX_CHECKS)
                self.assertLessEqual(big, 3000 + ctrl.BIG_EXTRA)


class HandshakeSize(unittest.TestCase):
    # (depth, width, empty data) -> reachable states, counted by hand: an empty buffer (one state per last word in
    # hold mode, else one), and one state per sequence of held words (the last word is dead while words are held).
    STATES = {
        (1, 1, "zero"): 1 + 2, (1, 1, "hold"): 2 + 2,
        (1, 2, "zero"): 1 + 4, (1, 2, "hold"): 4 + 4,
        (2, 1, "zero"): 1 + 2 + 4, (2, 1, "hold"): 2 + 2 + 4,
        (1, 3, "zero"): 1 + 8, (1, 3, "hold"): 8 + 8,
        (2, 2, "zero"): 1 + 4 + 16, (2, 2, "hold"): 4 + 4 + 16,
    }

    def test_hold_mode_keeps_no_dead_last_word(self):
        for (depth, w, empty), states in self.STATES.items():
            with self.subTest(depth=depth, w=w, empty=empty):
                fsm = handshake.machine({"depth": depth, "w": w, "empty_data": empty, "reset_low": False})
                self.assertEqual(len(fsm["keys"]), states)
                self.assertTrue(randfsm._minimal(fsm["next"], fsm["out"]))

    def test_budgets_refuse_before_enumerating(self):
        calls = []

        def step(s, a):
            calls.append(s)
            return s

        with self.assertRaisesRegex(ValueError, "input bits"):
            ctrl.machine([0], step, lambda s: 0, ctrl.MAX_INPUT_BITS + 1)
        self.assertEqual(calls, [])
        # 40 states x 8 words = 320 edges fit, but 40 * 8 * 39 = 12,480 substitutions do not.
        with self.assertRaisesRegex(ValueError, "substitutions"):
            ctrl.machine([0], lambda s, a: (s + a) % 40, lambda s: s & 1, 3)

    def test_early_exit_replay_matches_a_full_replay(self):
        rng = random.Random(5)
        for _ in range(40):
            p = randfsm.draw(rng, "eval")
            plan = [(int(rng.random() < 0.05), rng.randrange(1 << p["nin"])) for _ in range(60)]
            want = randfsm.golden_run(p, plan)
            for q, a, t in randfsm.substitutions(p):
                full = randfsm.golden_run(randfsm.substituted(p, q, a, t), plan) == want
                self.assertEqual(randfsm.survives(p, plan, want, q, a, t), full)

    def test_witness_construction_stops_at_its_limit(self):
        p = {"depth": 2, "w": 2, "empty_data": "hold", "reset_low": False}
        f = handshake.machine(p)
        fsm = {"states": len(f["keys"]), "nin": 4, "nout": 4, "next": f["next"], "out": f["out"]}
        with self.assertRaises(randfsm.BenchTooLong):
            randfsm._plan(fsm, random.Random(1), 240, 1, limit=ctrl.MAX_CHECKS)


def stub_vecs(lengths: dict):
    """vecs(walk, limit) for ctrl.fitting_bench: a bench of lengths[walk] checks, BenchTooLong past the limit."""
    asked = []

    def vecs(n, limit):
        asked.append(n)
        if lengths[n] > limit:
            raise randfsm.BenchTooLong(n)
        return [0] * lengths[n]

    return vecs, asked


class BenchChoice(unittest.TestCase):
    def test_a_first_bench_within_max_checks_is_kept(self):
        # Seed-1 draw 508 once had a 1,088-check first bench, discarded by a 1,000 retry threshold for a 1,217 one.
        vecs, asked = stub_vecs({240: 1088, 120: 900, 480: 700})
        self.assertEqual(len(ctrl.fitting_bench(vecs, 240)), 1088)
        self.assertEqual(asked, [240])

    def test_the_shortest_bench_that_fits_wins(self):
        vecs, asked = stub_vecs({240: 1147, 120: 1050, 480: 990})
        self.assertEqual(len(ctrl.fitting_bench(vecs, 240)), 990)
        self.assertEqual(asked, [240, 120, 480])
        vecs, _ = stub_vecs({240: 1302, 120: 800, 480: 1200})
        self.assertEqual(len(ctrl.fitting_bench(vecs, 240)), 800)

    def test_no_fitting_bench_is_refused(self):
        vecs, _ = stub_vecs({240: 1147, 120: 1302, 480: 1101})
        with self.assertRaises(randfsm.BenchTooLong):
            ctrl.fitting_bench(vecs, 240)


if __name__ == "__main__":
    unittest.main()
