#!/usr/bin/env python3
"""FIXTURE ONLY. Writes fixtures/fixture_completions.jsonl: hand-written stand-ins for model completions.

These are NOT model outputs and NOT training data. They exist to drive the pipeline end to end (scorer -> builder ->
Halo row checks) before any GPU time is bought. Every row carries source "fixture:hand-written". Each "right" answer
was written independently of tasks/*/ref.v and differs from it; build_offline_grpo.py refuses any completion whose
design matches a reference, so a copied reference cannot slip in.

Per task there are four answers: right, partial (right on part of the behaviour), broken (does not compile) and
wrong (compiles, behaviour wrong).
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tasksets import load_taskset  # noqa: E402


def fence(code, before="Here is the module.", after=""):
    return f"{before}\n\n```verilog\n{code.strip()}\n```\n{after}".strip() + "\n"


F = {}

F["priority_encoder8"] = {
    "right": fence("""
module priority_encoder8(input [7:0] req, output [2:0] idx, output valid);
  assign valid = req != 8'd0;
  assign idx = req[7] ? 3'd7 : req[6] ? 3'd6 : req[5] ? 3'd5 : req[4] ? 3'd4 :
               req[3] ? 3'd3 : req[2] ? 3'd2 : req[1] ? 3'd1 : 3'd0;
endmodule"""),
    # Lowest index wins instead of highest: right only when at most one bit is set.
    "partial": fence("""
module priority_encoder8(input [7:0] req, output reg [2:0] idx, output valid);
  integer i;
  assign valid = |req;
  always @* begin
    idx = 3'd0;
    for (i = 7; i >= 0; i = i - 1) if (req[i]) idx = i;
  end
endmodule"""),
    "broken": fence("""
module priority_encoder8(input [7:0] req, output [2:0] idx, output valid)
  assign valid = |req;
  assign idx = req[7:5];
endmodule"""),
    "wrong": fence("""
module priority_encoder8(input [7:0] req, output [2:0] idx, output valid);
  assign valid = &req;
  assign idx = req[2:0];
endmodule"""),
}

F["sat_counter4"] = {
    "right": fence("""
module sat_counter4(input clk, input rst, input en, input up,
                    output reg [3:0] count, output at_max, output at_min);
  always @(posedge clk)
    if (rst) count <= 0;
    else if (en & up & ~&count) count <= count + 1;
    else if (en & ~up & |count) count <= count - 1;
  assign at_max = &count;
  assign at_min = ~|count;
endmodule"""),
    # Wraps instead of saturating: right until the count reaches an end.
    "partial": fence("""
module sat_counter4(input clk, input rst, input en, input up,
                    output reg [3:0] count, output at_max, output at_min);
  always @(posedge clk)
    if (rst) count <= 0;
    else if (en) count <= up ? count + 1 : count - 1;
  assign at_max = count == 15;
  assign at_min = count == 0;
endmodule"""),
    "broken": fence("""
module sat_counter4(input clk, input rst, input en, input up,
                    output reg [3:0] count, output at_max, output at_min);
  always @(posedge clk) begin
    if (rst) count <= 0
  end
endmodule"""),
    "wrong": fence("""
module sat_counter4(input clk, input rst, input en, input up,
                    output reg [3:0] count, output at_max, output at_min);
  always @(posedge clk) count <= 4'd15;
  assign at_max = 1'b0;
  assign at_min = 1'b1;
endmodule"""),
}

F["popcount8"] = {
    "right": fence("""
module popcount8(input [7:0] x, output reg [3:0] n);
  integer i;
  always @* begin
    n = 0;
    for (i = 0; i < 8; i = i + 1) n = n + x[i];
  end
endmodule"""),
    # Counts only the low seven bits.
    "partial": fence("""
module popcount8(input [7:0] x, output reg [3:0] n);
  integer i;
  always @* begin
    n = 0;
    for (i = 0; i < 7; i = i + 1) n = n + x[i];
  end
endmodule"""),
    "broken": fence("""
module popcount8(input [7:0] x, output [3:0] n);
  assign n = x[0] + x[1] + x[2] + x[3] + x[4] + x[5] + x[6] + x[7] +;
endmodule"""),
    "wrong": fence("""
module popcount8(input [7:0] x, output [3:0] n);
  assign n = x[3:0];
endmodule"""),
}

F["sat_add_u8"] = {
    "right": fence("""
module sat_add_u8(input [7:0] a, input [7:0] b, output [7:0] s, output ovf);
  wire [7:0] raw = a + b;
  assign ovf = raw < a;
  assign s = ovf ? 8'd255 : raw;
endmodule"""),
    # Wraps instead of saturating and never raises ovf: right only on vectors without overflow.
    "partial": fence("""
module sat_add_u8(input [7:0] a, input [7:0] b, output [7:0] s, output ovf);
  assign s = a + b;
  assign ovf = 1'b0;
endmodule"""),
    "broken": fence("""
module sat_add_u8(input [7:0] a, input [7:0] b, output [7:0] s, output ovf);
  assign {ovf, s} = a + b
endmodule"""),
    "wrong": fence("""
module sat_add_u8(input [7:0] a, input [7:0] b, output [7:0] s, output ovf);
  assign s = a - b;
  assign ovf = a < b;
endmodule"""),
}

F["signed_cmp8"] = {
    "right": fence("""
module signed_cmp8(input [7:0] a, input [7:0] b, output lt, output eq, output gt);
  wire [7:0] fa = a ^ 8'h80;
  wire [7:0] fb = b ^ 8'h80;
  assign eq = fa == fb;
  assign lt = fa < fb;
  assign gt = fa > fb;
endmodule"""),
    # Unsigned comparison: right whenever a and b have the same sign.
    "partial": fence("""
module signed_cmp8(input [7:0] a, input [7:0] b, output lt, output eq, output gt);
  assign lt = a < b;
  assign eq = a == b;
  assign gt = a > b;
endmodule"""),
    "broken": fence("""
module signed_cmp8(input [7:0] a, input [7:0] b, output lt, output eq, output gt);
  always @* begin
    lt = $signed(a) < $signed(b);
  end
endmodule"""),
    "wrong": fence("""
module signed_cmp8(input [7:0] a, input [7:0] b, output lt, output eq, output gt);
  assign lt = 1'b0;
  assign eq = 1'b1;
  assign gt = 1'b0;
endmodule"""),
}

F["edge_detector"] = {
    "right": fence("""
module edge_detector(input clk, input rst, input d, output reg rise, output reg fall);
  reg last;
  always @(posedge clk) begin
    {rise, fall} <= rst ? 2'b00 : {d & !last, !d & last};
    last <= rst ? 1'b0 : d;
  end
endmodule"""),
    # Combinational pulses instead of registered ones.
    "partial": fence("""
module edge_detector(input clk, input rst, input d, output rise, output fall);
  reg last;
  always @(posedge clk) last <= rst ? 1'b0 : d;
  assign rise = d & ~last;
  assign fall = ~d & last;
endmodule"""),
    "broken": fence("""
module edge_detector(input clk, input rst, input d, output reg rise, output reg fall);
  reg last;
  always @(posedge clk) begin
    rise <= d && !last;
    fall <= !d && last;
    last <= d;
  endd
endmodule"""),
    "wrong": fence("""
module edge_detector(input clk, input rst, input d, output reg rise, output reg fall);
  always @(posedge clk) begin
    rise <= d;
    fall <= ~d;
  end
endmodule"""),
}

F["tick_div5"] = {
    "right": fence("""
module tick_div5(input clk, input rst, input en, output reg [2:0] phase, output reg tick);
  wire last = phase == 3'd4;
  always @(posedge clk) begin
    tick <= !rst && en && last;
    if (rst || (en && last)) phase <= 3'd0;
    else if (en) phase <= phase + 3'd1;
  end
endmodule"""),
    # Divides by 4 instead of 5.
    "partial": fence("""
module tick_div5(input clk, input rst, input en, output reg [2:0] phase, output reg tick);
  always @(posedge clk) begin
    if (rst) begin phase <= 0; tick <= 0; end
    else if (en) begin tick <= phase == 3; phase <= (phase == 3) ? 0 : phase + 1; end
    else tick <= 0;
  end
endmodule"""),
    "broken": fence("""
module tick_div5(input clk, input rst, input en, output reg [2:0] phase, output reg tick);
  always @(posedge clk) begin
    phase <= phase + ;
  end
endmodule"""),
    "wrong": fence("""
module tick_div5(input clk, input rst, input en, output reg [2:0] phase, output reg tick);
  always @(posedge clk) begin
    phase <= 3'd7;
    tick <= 1'b1;
  end
endmodule"""),
}


def main():
    out = HERE / "fixture_completions.jsonl"
    train = load_taskset("hand-train")
    with out.open("w") as f:
        for task, answers in F.items():
            for kind, text in answers.items():
                f.write(json.dumps({
                    "task": task,
                    "task_dir": train.get(task).rel_dir,
                    "spec_sha256": train.get(task).spec_sha256,
                    "completion_id": f"{task}/fixture-{kind}",
                    "source": "fixture:hand-written",
                    "fixture_kind": kind,
                    "message": {"role": "assistant", "content": text},
                    "finish_reason": "stop",
                }) + "\n")
    print(f"wrote {out} ({sum(len(a) for a in F.values())} fixture completions, {len(F)} tasks)")


if __name__ == "__main__":
    main()
