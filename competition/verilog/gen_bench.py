#!/usr/bin/env python3
"""Generate each task's self-checking Icarus testbench and expected-vector file from its Python golden model.

Every task directory holds a hand-written ``golden.py`` (ports, kind, stimulus and the golden model), ``spec.md``
(the prompt) and ``ref.v`` (the reference, used only by the oracle and the planted controls). This script writes the
derived files beside them: ``tb.v``, ``vectors.hex`` and ``meta.json``. They are committed, and ``--check`` proves the
committed copies equal a fresh generation, so a published repo reproduces byte for byte.

Bench protocol (score.py depends on it):
  * every check is one stimulus vector (a combinational input, or one clock cycle); it passes only if every output
    matches exactly (``!==``, so X/Z on an output is a mismatch);
  * one line per check:  ``HALOCHK <nonce> <index> PASS|FAIL``
  * one final line:      ``HALOSUM <nonce> <passed> <total>``
  * the nonce arrives as the plusarg ``+nonce=<hex>`` chosen per run by score.py, so a candidate cannot print a
    believable summary line (candidates may not call system tasks at all; see score.py admission rules).
Combinational benches apply a vector, wait 1 ns and compare. Sequential benches run a 10 ns clock ``clk``; inputs
change on the falling edge, the DUT updates on the rising edge, and outputs are compared at the next falling edge.

Reset kind: a sequential golden may declare ``RESET = (port, active level, "sync")``. Its bench then also pulses that
reset wholly between two rising edges on every third cycle whose own reset input is inactive (the vector word carries
one extra top bit marking those cycles): 1 ns after the inputs change it records the outputs, asserts the reset for
2 ns, releases it 1 ns before the rising edge, and requires the outputs to hold their recorded value at both points.
A synchronous reset ignores such a pulse, so the golden values do not change; a design that resets asynchronously (or
gates its outputs with the reset) fails that cycle's check, and its state then usually diverges too. The pulse folds
into the cycle's existing check, so the number of checks and the constant ceiling do not change. Only synchronous
reset is supported: every spec in this repo states a synchronous reset. A sequential golden must declare RESET (None
when the design has no reset), so a forgotten declaration cannot silently drop that check.

Moore outputs: a golden with ``MOORE = True`` (its spec says the outputs depend on the state alone) also records the
outputs before each input change and requires them to hold through the change and the reset pulse until the next
rising edge.
"""

import argparse
import collections
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASKS = ROOT / "tasks"
TB_NAME = "__HALO_TB__"  # score.py replaces this with a random module name per run


def load_golden(task_dir: Path):
    spec = importlib.util.spec_from_file_location(f"golden_{task_dir.name}", task_dir / "golden.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for attr in ("NAME", "FAMILY", "KIND", "INPUTS", "OUTPUTS", "batches"):
        if not hasattr(mod, attr):
            raise SystemExit(f"{task_dir}/golden.py lacks {attr}")
    if mod.KIND not in ("comb", "seq"):
        raise SystemExit(f"{task_dir}: KIND must be comb or seq")
    if mod.KIND == "seq" and not hasattr(mod, "RESET"):
        # A missing declaration would silently drop the reset-kind check; a design without a reset says None.
        raise SystemExit(f"{task_dir}/golden.py lacks RESET (a sequential golden declares it, None for no reset)")
    return mod


def width_sum(ports):
    return sum(w for _, w in ports)


def pack(ports, values):
    """Concatenate port values MSB-first in declaration order, as Verilog {a, b, c} would."""
    word = 0
    for name, width in ports:
        v = values[name]
        if not (0 <= v < (1 << width)):
            raise ValueError(f"value {v} does not fit {name}[{width}]")
        word = (word << width) | v
    return word


def slices(ports):
    """(name, msb, lsb) of each port inside its packed bus."""
    out, hi = [], width_sum(ports) - 1
    for name, width in ports:
        out.append((name, hi, hi - width + 1))
        hi -= width
    return out


def build(task_dir: Path):
    g = load_golden(task_dir)
    return render(g, f"tasks/{task_dir.name}/golden.py", task_dir.name, (task_dir / "spec.md").read_bytes())


def render(g, source: str, task_id: str, spec: bytes) -> dict[str, str]:
    """tb.v, vectors.hex and meta.json for golden ``g`` (NAME, FAMILY, KIND, INPUTS, OUTPUTS, batches(), and RESET
    for a sequential design with a reset: (port, active level, "sync"), or None).

    ``source`` names where ``g`` came from in the bench header; the task generator calls this with its own items."""
    # Every vector is its own check (one HALOCHK line each). golden.batches() still groups vectors so the stimulus
    # order is stable; the grouping no longer changes scoring.
    batches = [[v] for b in g.batches() for v in b]
    bs = 1
    iw, ow = width_sum(g.INPUTS), width_sum(g.OUTPUTS)
    reset = g.RESET if g.KIND == "seq" else getattr(g, "RESET", None)
    moore = getattr(g, "MOORE", False)
    if moore and reset is None:
        raise ValueError(f"{g.NAME}: the MOORE stability probe needs a RESET declaration")
    if reset is not None:
        port, active, kind = reset
        widths = dict(g.INPUTS)
        if g.KIND != "seq" or kind != "sync" or widths.get(port) != 1 or active not in (0, 1):
            raise ValueError(f"{g.NAME}: RESET {reset} must name a 1-bit input of a sequential design, kind sync")
        rbit = next(lo for n, _, lo in slices(g.INPUTS) if n == port)
    pw = 1 if reset is not None else 0  # the pulse-marker bit on top of each vector word
    digits = (pw + iw + ow + 3) // 4
    lines = []
    index = 0
    for batch in batches:
        for ins, outs in batch:
            word = (pack(g.INPUTS, ins) << ow) | pack(g.OUTPUTS, outs)
            if reset is not None and index % 3 == 1 and ins[port] != active:
                word |= 1 << (iw + ow)
            lines.append(f"{word:0{digits}x}")
            index += 1
    vectors = "\n".join(lines) + "\n"
    nb, nv = len(batches), len(lines)
    # constant_ceiling: the largest fraction of checks ANY constant-output design passes, i.e. the frequency of the
    # most common expected output word. score.py treats accuracy at or below it as no functional credit.
    words = collections.Counter(pack(g.OUTPUTS, outs) for b in batches for _, outs in b)
    ceiling_checks = max(words.values())

    conns = []
    if g.KIND == "seq":
        conns.append(".clk(clk)")
    conns += [f".{n}(in_bus[{h}:{l}])" for n, h, l in slices(g.INPUTS)]
    conns += [f".{n}(out_bus[{h}:{l}])" for n, h, l in slices(g.OUTPUTS)]
    conn_text = ",\n    ".join(conns)

    head = f"""// GENERATED by gen_bench.py from {source} -- do not edit by hand.
`timescale 1ns/1ps
module {TB_NAME};
  localparam IW = {iw}, OW = {ow}, NB = {nb}, BS = {bs}, NV = {nv};
  reg  [IW-1:0] in_bus;
  wire [OW-1:0] out_bus;
  reg  [OW-1:0] expect_v;
  reg  [IW+OW-1:0] mem [0:NV-1];
  reg  [8*40-1:0] nonce;
  integer b, i, ok, passed;
"""
    if reset is not None:
        head = head.replace("reg  [IW+OW-1:0] mem", "reg  [IW+OW:0] mem").replace(
            "integer b, i, ok, passed;", "integer b, i, ok, passed, pre_ok;\n  reg pulse;\n  reg [OW-1:0] held;"
        )
    dut = f"""  {g.NAME} dut (
    {conn_text}
  );
"""
    prolog = """  initial begin
    if (!$value$plusargs("nonce=%s", nonce)) begin
      $display("HALOERR no_nonce");
      $finish;
    end
    $readmemh("vectors.hex", mem);
    passed = 0;
"""
    if g.KIND == "comb":
        body = """    in_bus = {IW{1'b0}};
    for (b = 0; b < NB; b = b + 1) begin
      ok = 1;
      for (i = 0; i < BS; i = i + 1) begin
        {in_bus, expect_v} = mem[b*BS + i];
        #1;
        if (out_bus !== expect_v) ok = 0;
      end
      $display("HALOCHK %0s %0d %0s", nonce, b, ok ? "PASS" : "FAIL");
      passed = passed + ok;
    end
"""
        clock = ""
    else:
        body = """    in_bus = {IW{1'b0}};
    @(negedge clk);
    {in_bus, expect_v} = mem[0];
    for (b = 0; b < NB; b = b + 1) begin
      ok = 1;
      for (i = 0; i < BS; i = i + 1) begin
        @(negedge clk);
        if (out_bus !== expect_v) ok = 0;
        if (b*BS + i + 1 < NV) {in_bus, expect_v} = mem[b*BS + i + 1];
      end
      $display("HALOCHK %0s %0d %0s", nonce, b, ok ? "PASS" : "FAIL");
      passed = passed + ok;
    end
"""
        clock = "  reg clk = 1'b0;\n  always #5 clk = ~clk;\n"
        if reset is not None:
            # Load each vector with its pulse marker, and pulse the reset between edges on marked cycles; a change
            # of the outputs during the pulse fails the check of the cycle the pulse belongs to.
            inactive = f"1'b{1 - active}"
            pulse = (
                f"{{pulse, in_bus, expect_v}} = mem[b*BS + i + 1];\n"
                f"          if (pulse) begin\n"
                f"            #1 held = out_bus;\n"
                f"            in_bus[{rbit}] = 1'b{active};\n"
                f"            #2 if (out_bus !== held) pre_ok = 0;\n"
                f"            in_bus[{rbit}] = {inactive};\n"
                f"            #1 if (out_bus !== held) pre_ok = 0;\n"
                f"          end\n"
            )
            if moore:
                # A Moore output depends on the state alone: record it before the inputs change, and require it to
                # stay through the input change and any reset pulse until the next rising edge.
                pulse = (
                    f"held = out_bus;\n"
                    f"          {{pulse, in_bus, expect_v}} = mem[b*BS + i + 1];\n"
                    f"          #1 if (out_bus !== held) pre_ok = 0;\n"
                    f"          if (pulse) begin\n"
                    f"            in_bus[{rbit}] = 1'b{active};\n"
                    f"            #2 if (out_bus !== held) pre_ok = 0;\n"
                    f"            in_bus[{rbit}] = {inactive};\n"
                    f"            #1 if (out_bus !== held) pre_ok = 0;\n"
                    f"          end\n"
                )
            body = (
                body.replace("{in_bus, expect_v} = mem[0];", "{pulse, in_bus, expect_v} = mem[0];\n    pre_ok = 1;")
                .replace("      ok = 1;\n", "      ok = pre_ok;\n      pre_ok = 1;\n")
                .replace(
                    "if (b*BS + i + 1 < NV) {in_bus, expect_v} = mem[b*BS + i + 1];\n",
                    "if (b*BS + i + 1 < NV) begin\n          " + pulse + "        end\n",
                )
            )
    epilog = f"""    $display("HALOSUM %0s %0d %0d", nonce, passed, NB);
    $finish;
  end
  initial begin
    #{(nv + 4) * 20 + 1000};
    $display("HALOERR watchdog");
    $finish;
  end
endmodule
"""
    tb = head + clock + dut + prolog + body + epilog
    meta = {
        "id": task_id,
        "module": g.NAME,
        "family": g.FAMILY,
        "kind": g.KIND,
        "inputs": [{"name": n, "width": w} for n, w in g.INPUTS],
        "outputs": [{"name": n, "width": w} for n, w in g.OUTPUTS],
        "clock": "clk" if g.KIND == "seq" else None,
        "checks": nb,
        "vectors_per_check": bs,
        **({"reset": {"port": reset[0], "active": reset[1], "kind": reset[2]}} if reset is not None else {}),
        "constant_ceiling_checks": ceiling_checks,
        "sha256": {
            "tb.v": hashlib.sha256(tb.encode()).hexdigest(),
            "vectors.hex": hashlib.sha256(vectors.encode()).hexdigest(),
            "spec.md": hashlib.sha256(spec).hexdigest(),
        },
    }
    return {"tb.v": tb, "vectors.hex": vectors, "meta.json": json.dumps(meta, indent=2) + "\n"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if any committed derived file differs")
    ap.add_argument("tasks", nargs="*", help="task ids (default: all)")
    args = ap.parse_args()
    dirs = [TASKS / t for t in args.tasks] if args.tasks else sorted(p for p in TASKS.iterdir() if p.is_dir())
    bad = 0
    for d in dirs:
        files = build(d)
        for name, text in files.items():
            path = d / name
            if args.check:
                if not path.exists() or path.read_text() != text:
                    print(f"STALE {path.relative_to(ROOT)}")
                    bad += 1
            else:
                path.write_text(text)
        if not args.check:
            print(f"wrote {d.name}")
    if args.check:
        print(f"{len(dirs)} tasks checked, {bad} stale file(s)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
