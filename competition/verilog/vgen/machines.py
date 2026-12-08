"""Canonical signatures of Moore machines, and the machines of the hand-written training tasks.

canonical_signature(nin, next_table, outputs) is equal for two Moore machines exactly when they compute the same
function from reset under some order of their input bits and of their output bits: the minimal reachable machine over
the output bits that vary, each taken in the polarity that is 0 in the reset state (so an inverted output gives the
same signature), those bits taken as one packed word (so a machine split over two ports equals one that packs them
into a single port), without the input bits it never reads (they change no next state of the minimal machine),
states numbered breadth-first from reset, minimised over input-bit orders. The reset input is
not one of the ``nin`` bits and its polarity is not part of the machine. funcdedupe's machine layer and randfsm's
refusal both use these signatures.

hand_train_machines() gives the machine of every sequential hand-written training task, explored breadth-first from reset through a step model of the task. Each step model is checked
against its task's golden model (tasks/<id>/golden.py) on every cycle of the task's bench before it is used, so a
model that drifts from the golden stops the run instead of hiding a match.
"""

import functools
import hashlib
import itertools
import json
import math
from pathlib import Path

import gen_bench

ROOT = Path(__file__).resolve().parent.parent
MAX_INPUT_ORDERS = 720  # input-bit orders tried per signature (every order up to 6 input bits)
MAX_INPUT_BITS = 2  # randfsm draws 1 or 2 input bits, so a machine reading more never equals one
MAX_STATES = 8192  # exploration bound; a machine with more reachable states raises instead of being cut short


def moore_blocks(nxt, label) -> list[int]:
    """The equivalence class of every state (Moore partition refinement from the output labels)."""
    ids = {}
    cls = [ids.setdefault(x, len(ids)) for x in label]
    while True:
        ids = {}
        new = [ids.setdefault((cls[s], tuple(cls[t] for t in nxt[s])), len(ids)) for s in range(len(nxt))]
        if len(ids) == len(set(cls)):
            return new
        cls = new


def reachable(nxt) -> list[int]:
    """States reachable from state 0, in breadth-first order."""
    order, seen = [0], {0}
    for s in order:
        for t in nxt[s]:
            if t not in seen:
                seen.add(t)
                order.append(t)
    return order


def _reachable_part(next_table, outputs) -> tuple[list, list]:
    """(next table, outputs) of the states reachable from state 0, renumbered breadth-first."""
    keep = reachable(next_table)
    renum = {s: i for i, s in enumerate(keep)}
    return [[renum[t] for t in next_table[s]] for s in keep], [outputs[s] for s in keep]


def _columns(out) -> list[tuple]:
    """The output bits that vary, one column each, in the polarity that is 0 in state 0."""
    return [c for c in (tuple((o ^ out[0]) >> b & 1 for o in out) for b in range(max(out).bit_length()))
            if len(set(c)) > 1]


def _project_unused_inputs(nin: int, nxt, out) -> tuple[int, list, list]:
    """The machine without the input bits that never change the next state's class in the minimal machine (a
    declared input the machine ignores): (input bits left, next table over them, outputs), reachable part only."""
    columns = _columns(out)
    block = moore_blocks(nxt, [tuple(c[s] for c in columns) for s in range(len(nxt))])
    used = [i for i in range(nin) if any(block[row[a]] != block[row[a ^ 1 << i]] for row in nxt
                                         for a in range(1 << nin))]
    if len(used) == nin:
        return nin, nxt, out
    words = [sum((w >> j & 1) << bit for j, bit in enumerate(used)) for w in range(1 << len(used))]
    nxt, out = _reachable_part([[row[a] for a in words] for row in nxt], out)
    return len(used), nxt, out


def canonical_signature(nin: int, next_table, outputs) -> tuple:
    """See the module docstring. ``next_table[s][a]`` is the state after state ``s`` on input word ``a`` (``2**nin``
    words), state 0 is the reset state, ``outputs[s]`` is the packed output word of state ``s``."""
    words = range(1 << nin)
    if len(next_table) != len(outputs) or any(len(row) != len(words) for row in next_table):
        raise ValueError(f"next_table is not {len(outputs)} rows of {len(words)} states")
    nin, nxt, out = _project_unused_inputs(nin, *_reachable_part(next_table, outputs))
    words = range(1 << nin)
    columns = _columns(out)
    best = None
    for perm in itertools.islice(itertools.permutations(range(nin)), MAX_INPUT_ORDERS):
        remap = [sum((a >> i & 1) << perm[i] for i in range(nin)) for a in words]
        pn = [[0] * len(words) for _ in nxt]
        for s, row in enumerate(nxt):
            for a, t in enumerate(row):
                pn[s][remap[a]] = t
        block = moore_blocks(pn, [tuple(c[s] for c in columns) for s in range(len(nxt))])
        rep_of = {}
        for s, b in enumerate(block):
            rep_of.setdefault(b, s)
        number, order = {block[0]: 0}, [block[0]]
        for b in order:
            for a in words:
                nb = block[pn[rep_of[b]][a]]
                if nb not in number:
                    number[nb] = len(order)
                    order.append(nb)
        table = tuple(tuple(number[block[pn[rep_of[b]][a]]] for a in words) for b in order)
        cols = tuple(sorted(tuple(c[rep_of[b]] for b in order) for c in columns))
        key = (nin, len(order), table, cols)
        best = key if best is None or key < best else best
    return best


def orders_complete(nin: int) -> bool:
    """True when canonical_signature tries every input-bit order for ``nin`` input bits (not cut at
    MAX_INPUT_ORDERS)."""
    return math.factorial(nin) <= MAX_INPUT_ORDERS


def varying_bits(outputs) -> list[int]:
    return [b for b in range(max(outputs).bit_length()) if len({o >> b & 1 for o in outputs}) > 1]


def projected_inputs(nin: int, next_table, outputs) -> int:
    """The input bits a signature of this machine (over these outputs) keeps: the ones it reads. Cheap next to a
    signature, so a caller can skip signing a machine no other machine could equal (signatures over different
    projected input counts never match)."""
    return _project_unused_inputs(nin, *_reachable_part(next_table, outputs))[0]


def signature_inputs(nin: int, next_table, outputs) -> tuple[int, dict]:
    """(projected input count of the whole machine, {varying output bit: projected input count of that bit alone})."""
    return projected_inputs(nin, next_table, outputs), {
        b: projected_inputs(nin, next_table, [o >> b & 1 for o in outputs]) for b in varying_bits(outputs)}


def machine_signatures(nin: int, next_table, outputs, whole_inputs=None, bit_inputs=None,
                       skip_bits=()) -> tuple[tuple | None, frozenset]:
    """(signature of the whole machine, signatures of each varying output bit alone): the per-bit form compares one
    output of a machine with another machine's, a partial match. Each bit is taken in the polarity that is 0 in the
    reset state (state 0), so an inverted output has the same signature. Only signatures whose projected input count
    is in ``whole_inputs`` / ``bit_inputs`` are computed (None: all); the whole signature is None when skipped. Bits
    in ``skip_bits`` (the wire rule) get no per-bit signature."""
    whole_nin, bit_nin = signature_inputs(nin, next_table, outputs)
    whole = canonical_signature(nin, next_table, outputs) if whole_inputs is None or whole_nin in whole_inputs else None
    bits = frozenset(canonical_signature(nin, next_table, [o >> b & 1 for o in outputs]) for b, k in bit_nin.items()
                     if b not in skip_bits and (bit_inputs is None or k in bit_inputs))
    return whole, bits


def wire_bits(nin: int, next_table, outputs) -> set:
    """Output bits that are a registered copy of one input bit, or of its inverse: after every transition from every
    reachable state, the bit equals that input bit of the word just applied. Proved over the whole reachable table."""
    nxt, out = _reachable_part(next_table, outputs)
    found = set()
    for b in varying_bits(out):
        for i in range(nin):
            for flip in (0, 1):
                if all((out[t] >> b & 1) == (a >> i & 1) ^ flip for row in nxt for a, t in enumerate(row)):
                    found.add(b)
    return found


# Step models of the sequential hand-written training tasks: (reset state, step(state, inputs) -> state,
# output(state) -> {port: value}). Each is the golden model's per-cycle update, written as a function; check_model
# replays the golden's bench through it.
def _edge_step(s, ins):
    prev, d = s[0], ins["d"]
    return (d, int(d and not prev), int(prev and not d))


def _fifo_step(count, ins):
    return count + int(ins["push"] and count < 4) - int(ins["pop"] and count > 0)


def _tick_step(s, ins):
    phase, _ = s
    if not ins["en"]:
        return (phase, 0)
    return (0, 1) if phase == 4 else (phase + 1, 0)


def _sat_step(count, ins):
    if not ins["en"]:
        return count
    return min(count + 1, 15) if ins["up"] else max(count - 1, 0)


def _sipo_step(s, ins):
    q, cnt, _ = s
    if not ins["en"]:
        return (q, cnt, 0)
    return (((q << 1) | ins["din"]) & 0xFF, (cnt + 1) % 8, int(cnt == 7))


def _lfsr_step(q, ins):
    if ins["load"]:
        return ins["seed"]
    if ins["en"]:
        return ((q << 1) & 0xFF) | ((q >> 7 ^ q >> 5 ^ q >> 4 ^ q >> 3) & 1)
    return q


STEP_MODELS = {
    "edge_detector": ((0, 0, 0), _edge_step, lambda s: {"rise": s[1], "fall": s[2]}),
    "fifo4_flags": (0, _fifo_step, lambda c: {"count": c, "full": int(c == 4), "empty": int(c == 0)}),
    "tick_div5": ((0, 0), _tick_step, lambda s: {"phase": s[0], "tick": s[1]}),
    "sat_counter4": (0, _sat_step, lambda c: {"count": c, "at_max": int(c == 15), "at_min": int(c == 0)}),
    "sipo_shift8": ((0, 0, 0), _sipo_step, lambda s: {"q": s[0], "valid": s[2]}),
    "lfsr8_step": (0x01, _lfsr_step, lambda q: {"q": q}),
}


def hand_train_seq_tasks() -> list[str]:
    """The sequential tasks of hand-train (splits.json), in split order."""
    train = json.loads((ROOT / "splits.json").read_text())["train"]
    return [t for t in train if json.loads((ROOT / "tasks" / t / "meta.json").read_text())["kind"] == "seq"]


def hand_goldens_digest() -> str:
    """sha256 over the golden models (tasks/<id>/golden.py) of the sequential hand-train tasks, which randfsm's
    refusal is derived from, and the split that names them."""
    digest = hashlib.sha256((ROOT / "splits.json").read_bytes())
    for task in hand_train_seq_tasks():
        golden = (ROOT / "tasks" / task / "golden.py").read_bytes()
        digest.update(task.encode() + b"\0" + hashlib.sha256(golden).digest())
    return digest.hexdigest()


def check_model(task: str):
    """The task's golden module after its step model reproduced every cycle of the golden's bench; ValueError on the
    first cycle where they differ, or when the task has no step model."""
    if task not in STEP_MODELS:
        raise ValueError(f"{task}: sequential hand-train task without a step model in vgen/machines.py")
    golden = gen_bench.load_golden(ROOT / "tasks" / task)
    init, step, output = STEP_MODELS[task]
    port, active, _ = golden.RESET
    state = None
    for i, (ins, want) in enumerate(c for batch in golden.batches() for c in batch):
        if ins[port] == active:
            state = init
        elif state is None:
            raise ValueError(f"{task}: the golden bench does not start in reset (cycle {i})")
        else:
            state = step(state, ins)
        if output(state) != want:
            raise ValueError(f"{task}: step model gives {output(state)} at cycle {i}, the golden {want}")
    return golden


def explore(task: str) -> tuple[int, list, list]:
    """(nin, next_table, packed outputs) of a hand task's step model, breadth-first from reset over every non-reset
    input word; ValueError past MAX_STATES reachable states."""
    golden = check_model(task)
    init, step, output = STEP_MODELS[task]
    port = golden.RESET[0]
    ins = [(n, w) for n, w in golden.INPUTS if n != port]
    nin = sum(w for _, w in ins)
    words = []
    for a in range(1 << nin):
        values, rest = {port: 1 - golden.RESET[1]}, a
        for n, w in reversed(ins):
            values[n], rest = rest & ((1 << w) - 1), rest >> w
        words.append(values)
    states, index, nxt = [init], {init: 0}, []
    for s in states:
        row = []
        for values in words:
            t = step(s, values)
            if t not in index:
                if len(states) >= MAX_STATES:
                    raise ValueError(f"{task}: more than {MAX_STATES} reachable states")
                index[t] = len(states)
                states.append(t)
            row.append(index[t])
        nxt.append(row)
    return nin, nxt, [gen_bench.pack(golden.OUTPUTS, output(s)) for s in states]


@functools.cache
def hand_train_machines() -> dict:
    """{task id: (nin, next_table, outputs)} for every sequential hand-train task, whatever its declared inputs (each
    step model is checked against its golden)."""
    return {task: explore(task) for task in hand_train_seq_tasks()}


@functools.cache
def hand_train_signatures() -> dict:
    """{canonical signature: task id} of hand_train_machines(), compared by projected inputs: a hand machine whose
    projected input count exceeds MAX_INPUT_BITS can never equal a randfsm table, so it is not signed."""
    small = range(MAX_INPUT_BITS + 1)
    return {sig: task for task, m in hand_train_machines().items()
            if (sig := machine_signatures(*m, whole_inputs=small, bit_inputs=())[0]) is not None}


@functools.cache
def hand_train_bit_signatures() -> dict:
    """{signature of one varying output bit: task id} over hand_train_machines(), each bit compared by its projected
    inputs (only those over at most MAX_INPUT_BITS, the most a randfsm table reads)."""
    small = range(MAX_INPUT_BITS + 1)
    return {sig: task for task, m in hand_train_machines().items()
            for sig in machine_signatures(*m, whole_inputs=(), bit_inputs=small)[1]}


def shared_output_bit(nin: int, next_table, outputs) -> str | None:
    """The hand-train task one of whose output bits some output bit of this machine computes, itself or inverted, or
    None."""
    hand = hand_train_bit_signatures()
    return next((hand[sig] for sig in machine_signatures(nin, next_table, outputs)[1] if sig in hand), None)
