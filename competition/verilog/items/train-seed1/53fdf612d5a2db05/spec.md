Write a synthesizable Verilog module named `stage_b04141`.

Ports:
- input  [5:0]  lhs
- input  [5:0]  rhs
- output [5:0]  out

Compute `lhs` + `rhs` on 6-bit two's-complement signed numbers with saturation: a result above 31 is clamped to 31 and a result below -32 is clamped to -32; otherwise it is exact. No clock. For example, lhs = 30 and rhs = 5 produce out = 31.
