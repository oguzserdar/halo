"""Task families: each turns (parameters, surface rng, stimulus rng) into an Item.

A family's split comes from the operation it computes (operations.json): "train", "eval" (the official held-out
families) or "val" (validation: never trained on, never in the official eval). A family outside train declares
HELDOUT (never generated for training). A family draws its canonical parameters for a region: "train" for training
items, "eval" for the held-out parameter region of a training family. Held-out families draw from their whole space
in every eval region.
"""

import functools
import json
import random
from pathlib import Path

from vgen.families import (
    absdiff,
    bitcount,
    bitfield,
    compare,
    constdiv,
    counter,
    crcstep,
    debounce,
    fourphase,
    gray,
    hamming,
    handshake,
    lfsr,
    lifo,
    lockarb,
    oneshot,
    prienc,
    pwm,
    randfsm,
    rrarb,
    satarith,
    seqdetect,
    shifter,
    shiftreg,
    syncfifo,
    thermo,
    traffic,
    vending,
    zerocount,
)
from vgen.items import Item

FAMILIES = {
    mod.NAME: mod
    for mod in (
        absdiff,
        bitcount,
        bitfield,
        compare,
        constdiv,
        counter,
        crcstep,
        debounce,
    fourphase,
        gray,
        hamming,
        handshake,
        lfsr,
    lifo,
    lockarb,
        oneshot,
        prienc,
    pwm,
        randfsm,
    rrarb,
        satarith,
        seqdetect,
        shifter,
        shiftreg,
    syncfifo,
        thermo,
        traffic,
        vending,
        zerocount,
    )
}
OPERATIONS = json.loads((Path(__file__).resolve().parents[2] / "operations.json").read_text())["operations"]
OPERATION = {fam: op for op, row in OPERATIONS.items() for fam in row["families"]}  # family -> operation
SPLIT = {fam: OPERATIONS[op]["split"] for fam, op in OPERATION.items()}  # family -> train, eval or val
NEUTRAL_WORDS = ("unit", "core", "block", "stage", "logic", "engine", "cell", "path")
# Draw paths enumerated for a family without its own validate(); a larger space needs one.
MAX_SUPPORT = 100_000


def module_name(rng: random.Random, item_id: str) -> str:
    """A name that says nothing about the circuit, so a model cannot pattern-match the reference by name."""
    # Drawn from the surface rng alone: a prefix of the item id would let a reader match items across sets.
    return f"{rng.choice(NEUTRAL_WORDS)}_{rng.getrandbits(24):06x}"


def draw_params(family, rng: random.Random, region: str) -> dict:
    if family.HELDOUT and region == "train":
        raise ValueError(f"family {family.NAME} is held out and never generated for training")
    return family.draw(rng, region)


class Refused(ValueError):
    """Parameters that are a draw of the family's space but that the family refuses: its admissible() is False or its
    refusal() names a reason."""


def refusal(family, params: dict) -> str | None:
    """Why the family refuses ``params`` (its refusal(), else its admissible()), or None if it accepts them."""
    reason = getattr(family, "refusal", None) and family.refusal(params)
    if reason:
        return reason
    if getattr(family, "admissible", None) is not None and not family.admissible(params):
        return f"{family.NAME}: {params} is refused by the family's admissible()"
    return None


def is_admissible(family, params: dict) -> bool:
    """False for parameters a family refuses (see refusal()); a family without admissible() or refusal() accepts
    every draw."""
    return refusal(family, params) is None


class _Path:
    """Stands in for the rng of a draw(), taking the choices ``prefix`` gives and the first option after it, and
    recording how many options each call had."""

    def __init__(self, prefix):
        self.prefix, self.taken, self.sizes = prefix, [], []

    def _pick(self, n):
        if n <= 0:
            raise ValueError("a draw asked for a choice among no options")
        i = self.prefix[len(self.taken)] if len(self.taken) < len(self.prefix) else 0
        self.taken.append(i)
        self.sizes.append(n)
        return i

    def choice(self, seq):
        return seq[self._pick(len(seq))]

    def randrange(self, a, b=None):
        lo, hi = (0, a) if b is None else (a, b)
        return lo + self._pick(hi - lo)

    def randint(self, a, b):
        return a + self._pick(b - a + 1)

    def getrandbits(self, k):
        return self._pick(1 << k)

    def sample(self, population, k):
        pool = list(population)
        return [pool.pop(self._pick(len(pool))) for _ in range(k)]


def _canonical(params: dict) -> str:
    return json.dumps(params, sort_keys=True, separators=(",", ":"))


@functools.cache
def _support(name: str, region: str) -> frozenset:
    """Every parameter dict draw() can return for ``region``, canonical JSON, by visiting every path of its choices."""
    family, found, prefix = FAMILIES[name], set(), []
    for _ in range(MAX_SUPPORT):
        path = _Path(prefix)
        found.add(_canonical(family.draw(path, region)))
        open_at = [j for j, (i, n) in enumerate(zip(path.taken, path.sizes, strict=True)) if i + 1 < n]
        if not open_at:
            return frozenset(found)
        j = open_at[-1]
        prefix = path.taken[:j] + [path.taken[j] + 1]
    raise ValueError(f"{name}: more than {MAX_SUPPORT} draw paths; give the family a validate(params, region)")


def validate_params(family, params: dict, region: str) -> None:
    """Raise ValueError unless ``params`` is exactly what draw() returns for ``region`` (fields, types, values,
    canonical form), and Refused (a ValueError) when the family refuses them. Checked before anything is built from
    parameters read from a file."""
    if family.HELDOUT and region == "train":
        raise ValueError(f"family {family.NAME} is held out and never generated for training")
    if type(params) is not dict:
        raise ValueError(f"{family.NAME}: parameters {params!r} are not an object")
    try:
        if getattr(family, "validate", None) is not None:
            family.validate(params, region)
        elif _canonical(params) not in _support(family.NAME, region):
            raise ValueError(f"{family.NAME}: {params} is not a {region}-region draw")
    except (TypeError, KeyError, IndexError, AttributeError) as e:
        # A field of the wrong type (null taps, a string table) is malformed, not a generator bug.
        raise ValueError(f"{family.NAME}: malformed parameters {params}: {type(e).__name__}: {e}") from None
    reason = refusal(family, params)
    if reason:
        raise Refused(reason)


def build_item(family, params: dict, surface: random.Random, stimulus: random.Random) -> Item:
    return family.build(params, surface, stimulus, module_name)
