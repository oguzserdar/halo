"""Generated task items and the checks every item passes before it is kept.

A family turns canonical parameters into an ``Item``: the spec prompt, the golden vectors (one check each: a
combinational input, or one clock cycle), the reference RTL and planted-bug mutants. ``check_item`` renders the item
through the same bench writer as the 24 hand-written tasks (gen_bench.render) and scores designs with the same scorer
(score.score), then keeps the item only if:

  1. the reference passes every check, on the larger bench too;
  2. constant-0, constant-1 and undriven designs compile, run and score at most 0.05 (no functional credit), and the
     expected outputs are not all one word;
  3. at least MIN_KILLED mutants fail a check, and no mutant survives the item's bench while failing a larger one
     (a survivor of an exhaustive bench is equivalent to the reference; a survivor of the larger random bench too is
     recorded as unproven);
  4. the golden model and the reference agree on every vector (this is check 1: the bench's expected values come
     from the golden model);
  5. required planted bugs, each of which must fail the bench (no equivalence excuse; an item that lets one through is
     rejected): the reference with an asynchronous reset (every sequential item; gen_bench pulses the reset between
     clock edges), the reference with two equal-width output ports swapped (every such pair) or, for an item with one
     multi-bit output, with that output's bit halves swapped, and the family's own required mutants
     (``Item.required``: for the table FSM, every single-destination substitution that changes behaviour).
"""

import hashlib
import json
import random
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

import gen_bench
import score

MIN_KILLED = 5
MAX_CHECKS = 1100
# Said by every sequential spec (randfsm's phrasings say it in their own words); the bench then requires the outputs
# to hold between clock edges (Item.moore).
STATE_OUTPUTS = ("Every output depends only on the state after the latest rising edge of `clk`: it does not change "
                 "between edges, whatever the inputs do.")


class BuildRefused(ValueError):
    """Parameters whose item cannot be built within the budgets (machine size, bench length): a rejected candidate,
    unlike any other error while building, which is a generator bug."""


class InfraFailure(RuntimeError):
    """The scorer could not give a verdict (status unscored: a tool missing, timed out, or failing on the reference
    too): says nothing about the item, so the candidate is tried again rather than rejected."""


def _score(bench: str, design: str, label: str) -> dict:
    """score.score, raising InfraFailure on an unscored verdict."""
    v = score.score(bench, design)
    if v["status"] == "unscored":
        raise InfraFailure(f"{label}: unscored: {v['reason'][:300]}")
    return v


@dataclass
class Item:
    family: str
    params: dict
    kind: str  # "comb" or "seq"; seq items also have the bench's clock `clk`
    module: str
    inputs: list
    outputs: list
    vectors: list  # [(inputs dict, outputs dict)], one check each
    spec: str
    ref: str
    mutants: dict  # label -> RTL with one planted bug
    big_vectors: list | None = None  # a larger stimulus for screening survivors; None when `vectors` is exhaustive
    reset: tuple | None = None  # (port, active level, "sync") for a sequential item with a reset input
    required: dict = field(default_factory=dict)  # label -> RTL: planted bugs the bench must catch, no exception
    replay_survivors: list = field(default_factory=list)  # required bugs a family's exact replay found uncaught
    moore: bool = False  # outputs depend on the state alone: the bench requires them steady between clock edges
    report: dict = field(default_factory=dict)

    @property
    def item_id(self) -> str:
        return identity(self.family, self.params)


def identity(family: str, params: dict) -> str:
    canon = json.dumps({"family": family, "params": params}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode()).hexdigest()[:16]


def twin_key(family: str, params: dict) -> str:
    """The identity with the reset polarity left out: equal for two items that differ only in reset_low (reset
    twins), and the identity itself for a family without a reset polarity."""
    return identity(family, {k: v for k, v in params.items() if k != "reset_low"})


def item_rng(split: str, seed: int, index: int, purpose: str) -> random.Random:
    return random.Random(f"{split}:{seed}:{index}:{purpose}")


def mask(width: int) -> int:
    return (1 << width) - 1


def port_lines(kind: str, inputs, outputs, reg_outputs=False) -> str:
    """The port list of a module header, ANSI style; seq modules get `clk` first."""
    lines = ["    input clk"] if kind == "seq" else []
    for name, w in inputs:
        lines.append(f"    input {f'[{w - 1}:0] ' if w > 1 else ''}{name}")
    for name, w in outputs:
        lines.append(f"    output {'reg ' if reg_outputs else ''}{f'[{w - 1}:0] ' if w > 1 else ''}{name}")
    return ",\n".join(lines)


def spec_ports(kind: str, inputs, outputs) -> str:
    rows = ["- input        clk"] if kind == "seq" else []
    rows += [f"- input  {f'[{w - 1}:0]':<6} {n}" for n, w in inputs]
    rows += [f"- output {f'[{w - 1}:0]':<6} {n}" for n, w in outputs]
    return "\n".join(rows).replace("[0:0]", "     ")


def render_files(item: Item, vectors: list) -> dict[str, str]:
    g = SimpleNamespace(
        NAME=item.module,
        FAMILY=item.family,
        KIND=item.kind,
        INPUTS=item.inputs,
        OUTPUTS=item.outputs,
        batches=lambda: [[v] for v in vectors],
        RESET=item.reset,
        MOORE=item.moore,
    )
    files = gen_bench.render(g, f"vgen family {item.family}", item.item_id, item.spec.encode())
    files["spec.md"] = item.spec
    files["ref.v"] = item.ref
    return files


def write_dir(path: Path, files: dict[str, str]) -> None:
    path.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (path / name).write_text(text)


def const_design(item: Item, ones: bool) -> str:
    body = "".join(f"  assign {n} = {{{w}{{1'b{1 if ones else 0}}}}};\n" for n, w in item.outputs)
    return f"module {item.module} (\n{port_lines(item.kind, item.inputs, item.outputs)}\n);\n{body}endmodule\n"


def undriven_design(item: Item) -> str:
    return f"module {item.module} (\n{port_lines(item.kind, item.inputs, item.outputs)}\n);\nendmodule\n"


def async_reset_design(item: Item) -> str:
    """The reference with every clocked block made sensitive to the reset's active edge too: the wrong reset kind."""
    port, active, _ = item.reset
    edge = "posedge" if active else "negedge"
    design, count = re.subn(r"always @\(posedge clk\)", f"always @(posedge clk or {edge} {port})", item.ref)
    if not count:
        raise ValueError(f"{item.family}: reference has no `always @(posedge clk)` block to rewrite")
    return design


def swapped_output_designs(item: Item) -> dict[str, str]:
    """The reference behind a wrapper that swaps two equal-width outputs (every pair), or the bit halves of the only
    output when there is one multi-bit output; empty when neither applies (a single 1-bit output)."""
    core = f"{item.module}_core"
    body = re.sub(rf"\bmodule\s+{item.module}\b", f"module {core}", item.ref, count=1)
    outs = item.outputs
    variants = {}
    if len(outs) == 1 and outs[0][1] >= 2:
        name, w = outs[0]
        h = w // 2
        mid = f"c_{name}[{w - h - 1}:{h}], " if w % 2 else ""
        variants["swap_halves"] = {name: f"{{c_{name}[{h - 1}:0], {mid}c_{name}[{w - 1}:{w - h}]}}"}
    for i, (a, wa) in enumerate(outs):
        for b, wb in outs[i + 1 :]:
            if wa == wb:
                variants[f"swap_{a}_{b}"] = {a: f"c_{b}", b: f"c_{a}"}
    designs = {}
    for label, drive in variants.items():
        wires = "".join(f"  wire {f'[{w - 1}:0] ' if w > 1 else ''}c_{n};\n" for n, w in outs)
        conns = ([".clk(clk)"] if item.kind == "seq" else []) + [f".{n}({n})" for n, _ in item.inputs]
        conns += [f".{n}(c_{n})" for n, _ in outs]
        assigns = "".join(f"  assign {n} = {drive.get(n, f'c_{n}')};\n" for n, _ in outs)
        designs[label] = (
            f"{body}\nmodule {item.module} (\n{port_lines(item.kind, item.inputs, item.outputs)}\n);\n{wires}"
            f"  {core} u_core ({', '.join(conns)});\n{assigns}endmodule\n"
        )
    return designs


def required_designs(item: Item) -> dict[str, str]:
    designs = dict(item.required)
    if item.kind == "seq":
        if item.reset is None:
            raise ValueError(f"{item.family}: sequential item without reset metadata, so no reset-kind check")
        if not item.moore:
            raise ValueError(f"{item.family}: sequential item without moore=True, so no output-stability check")
        designs["async_reset"] = async_reset_design(item)
    designs.update(swapped_output_designs(item))
    return designs


def check_item(item: Item) -> bool:
    """Run checks 1-4; fill item.report; True if the item is kept. InfraFailure when the scorer gives no verdict."""
    rep = item.report
    rep.update(checks=len(item.vectors), exhaustive=item.big_vectors is None)
    if not 16 <= len(item.vectors) <= MAX_CHECKS:
        rep["rejected"] = f"{len(item.vectors)} checks outside 16..{MAX_CHECKS}"
        return False
    with tempfile.TemporaryDirectory(prefix="vgen-") as tmp:
        benches = {"bench": item.vectors} | ({"big": item.big_vectors} if item.big_vectors is not None else {})
        for name, vectors in benches.items():
            write_dir(Path(tmp) / name, render_files(item, vectors))
        bench, big = str(Path(tmp) / "bench"), str(Path(tmp) / "big")
        meta = json.loads((Path(bench) / "meta.json").read_text())
        rep["constant_ceiling"] = round(meta["constant_ceiling_checks"] / meta["checks"], 4)
        if meta["constant_ceiling_checks"] == meta["checks"]:
            rep["rejected"] = "every expected output word is the same, so a constant design passes"
            return False

        # The reference must pass every bench it is kept with, the larger one included.
        for name in benches:
            ref = _score(str(Path(tmp) / name), item.ref, f"reference on {name}")
            if ref["reward"] != 1.0:
                rep["rejected"] = (
                    f"reference on {name}: {ref['status']} {ref['passed']}/{ref['total']} {ref['reason'][:300]}"
                )
                return False
        for label, design in (
            ("const0", const_design(item, False)),
            ("const1", const_design(item, True)),
            ("undriven", undriven_design(item)),
        ):
            v = _score(bench, design, f"{label} control")
            # A control that fails to compile proves nothing about the bench, so it must run and earn nothing.
            if v["status"] != "ran" or v["reward"] > 0.05:
                rep["rejected"] = f"{label} control: {v['status']} reward {v['reward']} {v['reason'][:200]}"
                return False

        if item.replay_survivors:
            rep["rejected"] = f"required bug fsm_edge not caught (replay): {item.replay_survivors[:5]}"
            return False
        required = required_designs(item)
        for label, design in required.items():
            v = _score(bench, design, f"required bug {label}")
            if v["status"] != "ran" or v["passed"] == v["total"]:
                kind = label.split(":")[0] if ":" in label else ("swap" if label.startswith("swap") else label)
                rep["rejected"] = f"required bug {kind} not caught ({label}): {v['status']} {v['passed']}/{v['total']}"
                return False
        rep["required_caught"] = sorted(required)

        killed, survivors, broken = [], [], []
        for label, design in item.mutants.items():
            v = _score(bench, design, f"mutant {label}")
            if v["status"] != "ran":
                broken.append(f"{label}: {v['status']} {v['reason'][:200]}")
            elif v["passed"] < v["total"]:
                killed.append(label)
            else:
                survivors.append(label)
        if broken:
            # A mutant that does not compile is a generator bug, never a kill.
            rep["rejected"] = "mutant did not run: " + "; ".join(broken)
            return False
        # A survivor of an exhaustive bench is equivalent; one that also survives the larger random bench is only
        # unproven, since finite stimulus proves nothing more.
        unproven = []
        for label in survivors if item.big_vectors is not None else []:
            v = _score(big, item.mutants[label], f"mutant {label} on the larger bench")
            if v["status"] != "ran":
                rep["rejected"] = f"mutant {label} did not run on the larger bench: {v['status']}"
                return False
            if v["passed"] < v["total"]:
                rep["rejected"] = f"bench too weak: mutant {label} passes it but fails a larger bench"
                return False
            unproven.append(label)
        rep.update(
            mutants_killed=sorted(killed),
            mutants_equivalent=sorted(survivors) if item.big_vectors is None else [],
            mutants_unproven=sorted(unproven),
        )
        if len(killed) < MIN_KILLED:
            rep["rejected"] = f"only {len(killed)} mutants killed (need {MIN_KILLED})"
            return False
    return True


def item_files(item: Item) -> dict[str, str]:
    files = render_files(item, item.vectors)
    files["item.json"] = (
        json.dumps(
            {
                "id": item.item_id,
                "family": item.family,
                "params": item.params,
                "module": item.module,
                "checks": item.report,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    return files
