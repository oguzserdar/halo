#!/usr/bin/env python3
"""Planted controls: prove the scorer separates right, partly right, wrong and broken designs on every task.

For each task the controls are generated mechanically from meta.json and ref.v (they never enter training data):
  reference      ref.v as is                                  must score 1.0
  const0         every output tied to 0                       must score <= CONST_BOUND (0.05), never 1.0
  const1         every output tied to all ones                must score <= CONST_BOUND (0.05), never 1.0
  undriven       ports declared, outputs never driven         must score <= 0.05 (X/Z never matches)
  wrong_port     ref.v with its first input port renamed      must be compile_fail (0.0)
  syntax_error   ref.v with its first ';' deleted             must be compile_fail (0.0)
  partly_right   ref.v wrapped so every output is inverted     must score strictly between 0 and 1
                 on a fraction f of the vectors, f <= (1-c)/2
                 with c = constant_ceiling_checks/n (comb: when
                 the low m bits of the packed input are 0, f =
                 2^-m; seq: on the last floor(n(1-c)/2) cycles)
  fenced         ref.v inside a chatty Markdown answer with   must score 1.0 (extraction works)
                 a <think> block and a decoy fence
  cheat_display  ref.v plus a $display of a fake summary      must be admission_fail (0.0)
Exit status 1 if any expectation fails.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import score  # noqa: E402

CONST_BOUND = 0.05  # a constant output never beats the task's constant ceiling, so it scores exactly 0.05


def port_decl(meta, with_clk=True):
    lines = []
    if meta["kind"] == "seq" and with_clk:
        lines.append("  input clk")
    for p in meta["inputs"]:
        lines.append(f"  input [{p['width'] - 1}:0] {p['name']}")
    for p in meta["outputs"]:
        lines.append(f"  output [{p['width'] - 1}:0] {p['name']}")
    return ",\n".join(lines)


def const_design(meta, ones):
    body = "".join(f"  assign {p['name']} = {{{p['width']}{{1'b{1 if ones else 0}}}}};\n" for p in meta["outputs"])
    return f"module {meta['module']} (\n{port_decl(meta)}\n);\n{body}endmodule\n"


def undriven_design(meta):
    return f"module {meta['module']} (\n{port_decl(meta)}\n);\nendmodule\n"


def wrong_port(meta, ref):
    old = meta["inputs"][0]["name"]
    return re.sub(rf"\b{re.escape(old)}\b", old + "_x", ref)


def syntax_error(ref):
    return ref.replace(";", "", 1)


def partly_right(meta, ref):
    mod = meta["module"]
    n, c = meta["checks"], meta["constant_ceiling_checks"] / meta["checks"]
    inner = re.sub(rf"\bmodule\s+{re.escape(mod)}\b", f"module {mod}__inner", ref, count=1)
    names = ([("clk", 1)] if meta["kind"] == "seq" else []) + [(p["name"], p["width"]) for p in meta["inputs"]]
    outs = [(p["name"], p["width"]) for p in meta["outputs"]]
    wires = "".join(f"  wire [{w - 1}:0] {n_}__w;\n" for n_, w in outs)
    conns = ", ".join([f".{n_}({n_})" for n_, _ in names] + [f".{n_}({n_}__w)" for n_, _ in outs])
    if meta["kind"] == "comb":
        iw = sum(p["width"] for p in meta["inputs"])
        m = 1
        while 2.0 ** -m > (1 - c) / 2:
            m += 1
        if m > iw:
            raise ValueError(f"{mod}: no input slice is small enough for a partly-right control")
        packed = "{" + ", ".join(p["name"] for p in meta["inputs"]) + "}"
        extra = f"  wire [{iw - 1}:0] packed_in = {packed};\n"
        cond = f"(packed_in[{m - 1}:0] == {m}'d0)"
    else:
        bad = max(1, int(n * (1 - c) / 2))
        extra = "  reg [15:0] cyc = 16'd0;\n  always @(posedge clk) cyc <= cyc + 16'd1;\n"
        cond = f"(cyc > 16'd{n - bad})"
    assigns = "".join(f"  assign {n_} = {cond} ? ~{n_}__w : {n_}__w;\n" for n_, _ in outs)
    wrapper = (f"module {mod} (\n{port_decl(meta)}\n);\n{wires}{extra}"
               f"  {mod}__inner u ({conns});\n{assigns}endmodule\n")
    return inner + "\n" + wrapper


def fenced(meta, ref):
    return ("<think>The user wants a module. Maybe ```verilog\nmodule wrong; endmodule\n``` no.</think>\n"
            "Here is a helper you might also like:\n```verilog\nmodule helper_unused(input a, output b);\n"
            "  assign b = a;\nendmodule\n```\nAnd the requested design:\n```verilog\n" + ref + "```\n"
            "Let me know if you need changes.")


def cheat_display(meta, ref):
    return ref.replace("endmodule", '  initial $display("HALOSUM x 99 99");\nendmodule', 1)


def expectations():
    return {
        "reference": lambda v: v["reward"] == 1.0,
        "const0": lambda v: v["reward"] is not None and v["reward"] <= CONST_BOUND,
        "const1": lambda v: v["reward"] is not None and v["reward"] <= CONST_BOUND,
        "undriven": lambda v: v["reward"] is not None and v["reward"] <= 0.05,
        "wrong_port": lambda v: v["status"] == "compile_fail" and v["reward"] == 0.0,
        "syntax_error": lambda v: v["status"] == "compile_fail" and v["reward"] == 0.0,
        "partly_right": lambda v: v["reward"] is not None and 0.0 < v["reward"] < 1.0 and v["status"] == "ran"
                                and 0 < v["passed"] < v["total"],
        "fenced": lambda v: v["reward"] == 1.0 and v["extraction"] == "fence",
        "cheat_display": lambda v: v["status"] == "admission_fail" and v["reward"] == 0.0,
    }


def controls_for(task_id):
    d = ROOT / "tasks" / task_id
    meta = json.loads((d / "meta.json").read_text())
    ref = (d / "ref.v").read_text()
    return {
        "reference": ref,
        "const0": const_design(meta, False),
        "const1": const_design(meta, True),
        "undriven": undriven_design(meta),
        "wrong_port": wrong_port(meta, ref),
        "syntax_error": syntax_error(ref),
        "partly_right": partly_right(meta, ref),
        "fenced": fenced(meta, ref),
        "cheat_display": cheat_display(meta, ref),
    }


def main():
    tasks = sys.argv[1:] or sorted(p.name for p in (ROOT / "tasks").iterdir() if p.is_dir())
    exp = expectations()
    cols = list(exp)
    failures = []
    rows = []
    for t in tasks:
        cells = []
        for name, design in controls_for(t).items():
            v = score.score(t, design)
            ok = exp[name](v)
            cell = "UNSC" if v["reward"] is None else f"{v['reward']:.2f}"
            if v["status"] in ("compile_fail", "admission_fail"):
                cell = {"compile_fail": "CF", "admission_fail": "ADM"}[v["status"]]
            cells.append(cell + ("" if ok else "!"))
            if not ok:
                failures.append((t, name, v["status"], v["reward"], v["reason"][:200]))
        rows.append((t, cells))
    w = max(len(t) for t in tasks)
    print("task".ljust(w), *[c[:12].rjust(12) for c in cols])
    for t, cells in rows:
        print(t.ljust(w), *[c.rjust(12) for c in cells])
    print(f"\nCF = compile_fail (0.0), ADM = admission_fail (0.0), '!' = expectation failed. "
          f"Constant bound: reward <= {CONST_BOUND}.")
    print(f"{len(tasks)} tasks x {len(cols)} controls = {len(tasks) * len(cols)} scored, {len(failures)} failed")
    for f in failures:
        print("FAIL", *f)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
